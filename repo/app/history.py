"""The shared change-history writer plus the cursor based read side.

record_change keeps the signature supplied by the enterprise change-history
ticket, so this module can be swapped for the real implementation later:

    record_change(session, object_type, object_id, action, before, after,
                  actor, reason=None, operation_id=None)
"""

from __future__ import annotations

import base64
import uuid
from datetime import datetime, timezone

from sqlalchemy import and_, or_, select

from app import config, masking
from app.models import CrmChangeLog, as_utc, utcnow
from app.tracking import (
    ACTOR_TYPE_SERVICE,
    ACTOR_TYPE_USER,
    SUPPORTED_ACTIONS,
    SUPPORTED_ACTOR_TYPES,
    SUPPORTED_OBJECT_TYPES,
    SENSITIVE_FIELDS,
)

DEFAULT_LIMIT = 20
MAX_LIMIT = 100
CURSOR_SEPARATOR = "|"


class HistoryError(ValueError):
    """Raised for invalid history writes or invalid cursors."""


class LeakyHistoryPayload(RuntimeError):
    """Raised when a stored row does not satisfy the masking invariant."""


def normalize_object_id(value) -> uuid.UUID:
    if isinstance(value, uuid.UUID):
        return value
    try:
        return uuid.UUID(str(value))
    except (TypeError, ValueError) as exc:
        raise HistoryError("object_id must be a UUID") from exc


def _looks_like_contact_value(actor_id: str) -> bool:
    """True when an actor id carries a phone number or an e-mail address."""
    text = actor_id.strip()
    if "@" in text:
        return True
    body = text
    for separator in ("+", "-", " ", "(", ")"):
        body = body.replace(separator, "")
    if not body.isdigit():
        return False
    if len(body) == 13 and body.startswith("86"):
        body = body[2:]
    return 7 <= len(body) <= 11


def normalize_actor(actor) -> tuple:
    """Return (actor id, actor type) from a string or a mapping."""
    if isinstance(actor, dict):
        actor_id = actor.get("id") or actor.get("actor_id")
        actor_type = actor.get("type") or actor.get("actor_type") or ACTOR_TYPE_USER
    else:
        actor_id = actor
        actor_type = ACTOR_TYPE_USER
    if not actor_id or str(actor_id).strip() == "":
        raise HistoryError("actor is required")
    if actor_type not in SUPPORTED_ACTOR_TYPES:
        raise HistoryError("unsupported actor type: " + str(actor_type))
    if _looks_like_contact_value(str(actor_id)):
        raise HistoryError("actor id must not be a contact value")
    return str(actor_id), str(actor_type)


def _org_id_from(before, after, session) -> uuid.UUID | None:
    for snapshot in (after, before):
        if isinstance(snapshot, dict):
            raw = snapshot.get("org_id")
            if raw is not None:
                return normalize_object_id(raw) if not isinstance(
                    raw, uuid.UUID
                ) else raw
    return session.info.get("current_org_id")


def record_change(
    session,
    object_type,
    object_id,
    action,
    before,
    after,
    actor,
    reason=None,
    operation_id=None,
):
    """Write one change-history row and return it (caller commits)."""
    if object_type not in SUPPORTED_OBJECT_TYPES:
        raise HistoryError("unsupported object type: " + str(object_type))
    if action not in SUPPORTED_ACTIONS:
        raise HistoryError("unsupported action: " + str(action))
    key = config.get_history_key()
    actor_id, actor_type = normalize_actor(actor)
    org_id = _org_id_from(before, after, session)
    before_snapshot = masking.sanitize_snapshot(before, key)
    after_snapshot = masking.sanitize_snapshot(after, key)
    row = CrmChangeLog(
        id=uuid.uuid4(),
        org_id=org_id,
        site_id=None,
        object_type=object_type,
        object_id=normalize_object_id(object_id),
        action=action,
        actor=actor_id,
        actor_type=actor_type,
        reason=reason,
        operation_id=None if operation_id is None else normalize_object_id(operation_id),
        before=before_snapshot,
        after=after_snapshot,
        changes=masking.diff_snapshots(before_snapshot, after_snapshot),
        created_at=utcnow(),
        created_by=actor_id,
    )
    session.add(row)
    session.flush()
    return row


def service_actor(actor_id) -> dict:
    return {"id": actor_id, "type": ACTOR_TYPE_SERVICE}


def encode_cursor(row) -> str:
    stamp = as_utc(row.created_at).isoformat()
    raw = stamp + CURSOR_SEPARATOR + str(row.id)
    return base64.urlsafe_b64encode(raw.encode("utf-8")).decode("ascii").rstrip("=")


def decode_cursor(text: str) -> tuple:
    if not text:
        raise HistoryError("cursor is empty")
    padded = text + "=" * (-len(text) % 4)
    try:
        raw = base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
    except (ValueError, UnicodeDecodeError) as exc:
        raise HistoryError("cursor is not valid base64url text") from exc
    stamp, separator, ident = raw.partition(CURSOR_SEPARATOR)
    if separator == "" or stamp == "" or ident == "":
        raise HistoryError("cursor does not contain a timestamp and an id")
    try:
        moment = datetime.fromisoformat(stamp)
        row_id = uuid.UUID(ident)
    except ValueError as exc:
        raise HistoryError("cursor payload is malformed") from exc
    return as_utc(moment), row_id


def clamp_limit(limit, default: int = DEFAULT_LIMIT, maximum: int = MAX_LIMIT) -> int:
    if limit is None:
        return default
    value = int(limit)
    if value < 1:
        raise HistoryError("limit must be >= 1")
    return min(value, maximum)


def guard_history_payload(payload) -> None:
    """Fail closed unless every sensitive value is a masked envelope."""
    try:
        for side in ("before", "after"):
            snapshot = payload.get(side)
            if isinstance(snapshot, dict):
                for field in SENSITIVE_FIELDS:
                    if field in snapshot:
                        masking.validate_envelope(field, snapshot[field])
        for change in payload.get("changes") or []:
            if not isinstance(change, dict):
                raise LeakyHistoryPayload("change entries must be mappings")
            field = change.get("field")
            if field in SENSITIVE_FIELDS:
                masking.validate_envelope(field, change.get("old"))
                masking.validate_envelope(field, change.get("new"))
    except masking.UnsafeHistoryValue as exc:
        raise LeakyHistoryPayload(str(exc)) from exc


def serialize_row(row) -> dict:
    payload = {
        "id": str(row.id),
        "object_type": row.object_type,
        "object_id": str(row.object_id),
        "action": row.action,
        "actor": row.actor,
        "actor_type": row.actor_type,
        "reason": row.reason,
        "operation_id": None if row.operation_id is None else str(row.operation_id),
        "created_at": as_utc(row.created_at).isoformat(),
        "before": row.before,
        "after": row.after,
        "changes": row.changes or [],
    }
    guard_history_payload(payload)
    return payload


def list_object_history(
    session,
    object_type: str,
    object_id,
    limit=None,
    cursor: str | None = None,
) -> dict:
    """Newest first cursor pagination over crm_change_log."""
    if object_type not in SUPPORTED_OBJECT_TYPES:
        raise HistoryError("unsupported object type: " + str(object_type))
    page_size = clamp_limit(limit)
    stmt = select(CrmChangeLog).where(
        CrmChangeLog.object_type == object_type,
        CrmChangeLog.object_id == normalize_object_id(object_id),
        CrmChangeLog.deleted_at.is_(None),
    )
    if cursor:
        moment, row_id = decode_cursor(cursor)
        stmt = stmt.where(
            or_(
                CrmChangeLog.created_at < moment,
                and_(CrmChangeLog.created_at == moment, CrmChangeLog.id < row_id),
            )
        )
    stmt = stmt.order_by(
        CrmChangeLog.created_at.desc(), CrmChangeLog.id.desc()
    ).limit(page_size + 1)
    rows = list(session.execute(stmt).scalars().all())
    has_more = len(rows) > page_size
    page = rows[:page_size]
    next_cursor = encode_cursor(page[-1]) if has_more and page else None
    return {
        "items": [serialize_row(row) for row in page],
        "next_cursor": next_cursor,
        "has_more": has_more,
    }
