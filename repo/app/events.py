"""The four service-side history write points.

Every call in this module stamps actor_type=service and reuses one
operation_id for all rows produced by that business operation.
"""

from __future__ import annotations

import uuid

from app import history
from app.models import utcnow
from app.service import snapshot_contact
from app.tracking import (
    ACTION_EVENT,
    ACTION_MERGE,
    MEMBER_IDENTITY_MEMBER,
    MEMBER_IDENTITY_PRIMARY,
    OBJECT_TYPE_CONTACT,
    REASON_CONTACT_MERGE,
    REASON_PRIMARY_HANDOVER,
    REASON_WECHAT_BIND,
    REASON_WECHAT_UNBIND,
    WECHAT_STATUS_BOUND,
    WECHAT_STATUS_MERGED,
    WECHAT_STATUS_UNBOUND,
)


class ContactEventError(ValueError):
    """Raised when an event violates a contact invariant."""


def _operation(operation_id):
    return uuid.UUID(str(operation_id)) if operation_id else uuid.uuid4()


def record_wechat_bind(
    session, contact, actor_id, unionid, operation_id=None, commit: bool = False
):
    if not unionid:
        raise ContactEventError("unionid is required to bind wechat")
    operation = _operation(operation_id)
    before = snapshot_contact(contact)
    contact.wechat_bind_status = WECHAT_STATUS_BOUND
    contact.wechat_unionid = unionid
    contact.updated_at = utcnow()
    session.flush()
    row = history.record_change(
        session,
        OBJECT_TYPE_CONTACT,
        contact.id,
        ACTION_EVENT,
        before,
        snapshot_contact(contact),
        history.service_actor(actor_id),
        reason=REASON_WECHAT_BIND,
        operation_id=operation,
    )
    if commit:
        session.commit()
    return row


def record_wechat_unbind(
    session, contact, actor_id, operation_id=None, commit: bool = False
):
    operation = _operation(operation_id)
    before = snapshot_contact(contact)
    contact.wechat_bind_status = WECHAT_STATUS_UNBOUND
    contact.wechat_unionid = None
    contact.updated_at = utcnow()
    session.flush()
    row = history.record_change(
        session,
        OBJECT_TYPE_CONTACT,
        contact.id,
        ACTION_EVENT,
        before,
        snapshot_contact(contact),
        history.service_actor(actor_id),
        reason=REASON_WECHAT_UNBIND,
        operation_id=operation,
    )
    if commit:
        session.commit()
    return row


def handover_primary(
    session,
    current_primary,
    new_primary,
    actor_id,
    operation_id=None,
    commit: bool = False,
):
    """Demote the outgoing primary and stamp one record on each contact."""
    if current_primary.id == new_primary.id:
        raise ContactEventError("a contact cannot hand over to itself")
    if current_primary.company_id != new_primary.company_id:
        raise ContactEventError("primary handover must stay inside one company")
    if current_primary.member_identity != MEMBER_IDENTITY_PRIMARY:
        raise ContactEventError("the outgoing contact is not the primary contact")

    operation = _operation(operation_id)
    outgoing_before = snapshot_contact(current_primary)
    incoming_before = snapshot_contact(new_primary)
    current_primary.member_identity = MEMBER_IDENTITY_MEMBER
    current_primary.is_primary = False
    current_primary.updated_at = utcnow()
    new_primary.member_identity = MEMBER_IDENTITY_PRIMARY
    new_primary.is_primary = True
    new_primary.updated_at = utcnow()
    session.flush()
    actor = history.service_actor(actor_id)
    rows = [
        history.record_change(
            session,
            OBJECT_TYPE_CONTACT,
            current_primary.id,
            ACTION_EVENT,
            outgoing_before,
            snapshot_contact(current_primary),
            actor,
            reason=REASON_PRIMARY_HANDOVER,
            operation_id=operation,
        ),
        history.record_change(
            session,
            OBJECT_TYPE_CONTACT,
            new_primary.id,
            ACTION_EVENT,
            incoming_before,
            snapshot_contact(new_primary),
            actor,
            reason=REASON_PRIMARY_HANDOVER,
            operation_id=operation,
        ),
    ]
    if commit:
        session.commit()
    return rows


def merge_contacts(
    session, survivor, merged, actor_id, operation_id=None, commit: bool = False
):
    """Merge one contact into another; both sides get a record, one operation."""
    if survivor.id == merged.id:
        raise ContactEventError("a contact cannot be merged into itself")
    if merged.deleted_at is not None:
        raise ContactEventError("the merged contact is already deleted")

    operation = _operation(operation_id)
    survivor_before = snapshot_contact(survivor)
    merged_before = snapshot_contact(merged)

    if survivor.company_id is None:
        survivor.company_id = merged.company_id
    if survivor.title is None:
        survivor.title = merged.title
    if not survivor.wechat_unionid and merged.wechat_unionid:
        survivor.wechat_unionid = merged.wechat_unionid
        survivor.wechat_bind_status = WECHAT_STATUS_BOUND
    survivor.updated_at = utcnow()

    merged.deleted_at = utcnow()
    merged.wechat_bind_status = WECHAT_STATUS_MERGED
    merged.member_identity = MEMBER_IDENTITY_MEMBER
    merged.is_primary = False
    merged.updated_at = utcnow()
    session.flush()

    actor = history.service_actor(actor_id)
    rows = [
        history.record_change(
            session,
            OBJECT_TYPE_CONTACT,
            survivor.id,
            ACTION_MERGE,
            survivor_before,
            snapshot_contact(survivor),
            actor,
            reason=REASON_CONTACT_MERGE,
            operation_id=operation,
        ),
        history.record_change(
            session,
            OBJECT_TYPE_CONTACT,
            merged.id,
            ACTION_MERGE,
            merged_before,
            snapshot_contact(merged),
            actor,
            reason=REASON_CONTACT_MERGE,
            operation_id=operation,
        ),
    ]
    if commit:
        session.commit()
    return rows
