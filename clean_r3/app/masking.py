"""Masking and keyed-digest helpers for the three sensitive contact fields.

Stored shapes:
  mobile, email          -> {"masked": <text>, "digest": <64 hex chars>}
  wechat_unionid         -> {"digest": <64 hex chars>}

Nothing in this module returns the raw value, and no raw value is ever written
into the change log.
"""

from __future__ import annotations

import hashlib
import hmac
import uuid
from datetime import date, datetime

from app.tracking import DIGEST_ONLY_FIELDS, SENSITIVE_FIELDS, TRACKED_FIELDS

MOBILE_PREFIX_KEEP = 3
MOBILE_SUFFIX_KEEP = 4
MOBILE_MIN_DIGITS = 7
MOBILE_LONG_LIMIT = 11
MASK_CHAR = "*"
EMAIL_MASK = "***"
DIGEST_ALGORITHM = "hmac-sha256"
DIGEST_HEX_LENGTH = 64
UNMASKABLE = "****"


class UnsafeHistoryValue(ValueError):
    """Raised when a history payload does not carry a masked envelope."""


def _digits(text: str) -> str:
    return "".join(ch for ch in text if ch.isdigit())


def canonical_mobile(raw) -> str:
    """Canonical digit form: non-digits dropped, country code 86 collapsed."""
    if raw is None:
        return ""
    digits = _digits(str(raw))
    if digits == "":
        return str(raw).strip()
    if len(digits) > MOBILE_LONG_LIMIT:
        digits = digits[-MOBILE_LONG_LIMIT:]
    return digits


def canonical_email(raw) -> str:
    if raw is None:
        return ""
    return str(raw).strip().lower()


def canonical_unionid(raw) -> str:
    if raw is None:
        return ""
    return str(raw).strip()


def canonical_value(field: str, raw) -> str:
    if field == "mobile":
        return canonical_mobile(raw)
    if field == "email":
        return canonical_email(raw)
    if field == "wechat_unionid":
        return canonical_unionid(raw)
    return "" if raw is None else str(raw).strip()


def mask_mobile(raw) -> str:
    """Keep the first three and last four digits, mask the middle."""
    canonical = canonical_mobile(raw)
    if len(canonical) < MOBILE_MIN_DIGITS:
        return UNMASKABLE
    middle = len(canonical) - MOBILE_PREFIX_KEEP - MOBILE_SUFFIX_KEEP
    return (
        canonical[:MOBILE_PREFIX_KEEP]
        + MASK_CHAR * middle
        + canonical[-MOBILE_SUFFIX_KEEP:]
    )


def mask_email(raw) -> str:
    """Keep the first character of the local part and the whole domain."""
    canonical = canonical_email(raw)
    local, separator, domain = canonical.partition("@")
    if separator == "" or local == "" or domain == "":
        return MASK_CHAR * 3
    return local[0] + EMAIL_MASK + "@" + domain


def digest_value(field: str, raw, key: bytes) -> str:
    """HMAC-SHA256 over the canonical value, hex encoded."""
    message = canonical_value(field, raw).encode("utf-8")
    return hmac.new(key, message, hashlib.sha256).hexdigest()


def summarize_sensitive(field: str, raw, key: bytes):
    """Build the stored envelope for one sensitive field."""
    if field not in SENSITIVE_FIELDS:
        raise ValueError("field is not registered as sensitive: " + str(field))
    if raw is None or str(raw).strip() == "":
        return None
    digest = digest_value(field, raw, key)
    if field in DIGEST_ONLY_FIELDS:
        return {"digest": digest}
    masked = mask_mobile(raw) if field == "mobile" else mask_email(raw)
    return {"masked": masked, "digest": digest}


def json_scalar(value):
    """Coerce a contact value into something the JSON column can hold."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value)


def sanitize_snapshot(snapshot, key: bytes):
    """Project a raw contact snapshot onto the tracked fields and mask it."""
    if snapshot is None:
        return None
    if not isinstance(snapshot, dict):
        raise TypeError("history snapshot must be a mapping or None")
    projected = {}
    for field in TRACKED_FIELDS:
        if field not in snapshot:
            continue
        value = snapshot[field]
        if field in SENSITIVE_FIELDS:
            projected[field] = summarize_sensitive(field, value, key)
        else:
            projected[field] = json_scalar(value)
    return projected


def diff_snapshots(before, after) -> list:
    """Field level diff of two already-sanitized snapshots."""
    changes = []
    for field in TRACKED_FIELDS:
        old_present = isinstance(before, dict) and field in before
        new_present = isinstance(after, dict) and field in after
        if not old_present and not new_present:
            continue
        old_value = before.get(field) if old_present else None
        new_value = after.get(field) if new_present else None
        if old_value == new_value:
            continue
        changes.append({"field": field, "old": old_value, "new": new_value})
    return changes


def validate_envelope(field: str, value) -> None:
    """Fail closed when a stored value is not a masked envelope."""
    if value is None:
        return
    if not isinstance(value, dict):
        raise UnsafeHistoryValue(
            "sensitive field " + str(field) + " is stored as a bare value"
        )
    digest = value.get("digest")
    if not isinstance(digest, str) or len(digest) != DIGEST_HEX_LENGTH:
        raise UnsafeHistoryValue(
            "sensitive field " + str(field) + " has no usable digest"
        )
    if field in DIGEST_ONLY_FIELDS:
        if "masked" in value and value.get("masked"):
            raise UnsafeHistoryValue(
                "digest-only field " + str(field) + " carries a display value"
            )
        return
    masked = value.get("masked")
    if not isinstance(masked, str) or MASK_CHAR not in masked:
        raise UnsafeHistoryValue(
            "sensitive field " + str(field) + " is not masked"
        )
