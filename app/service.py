"""Contact writes that must leave a change-history trace."""

from __future__ import annotations

import uuid

from app import history
from app.models import Contact, utcnow
from app.tracking import (
    OBJECT_TYPE_CONTACT,
    TRACKED_FIELDS,
)


class ContactInputError(ValueError):
    """Raised when a contact patch names an untracked or missing field."""


def snapshot_contact(contact: Contact) -> dict:
    """The tracked view of a contact, ready for record_change."""
    snapshot = {"org_id": contact.org_id}
    for field in TRACKED_FIELDS:
        snapshot[field] = getattr(contact, field)
    return snapshot


def apply_patch(contact: Contact, patch: dict) -> None:
    if not isinstance(patch, dict):
        raise ContactInputError("patch must be a mapping")
    unknown = [key for key in patch if key not in TRACKED_FIELDS]
    if unknown:
        raise ContactInputError(
            "field is not registered for tracking: " + ", ".join(sorted(unknown))
        )
    for field, value in patch.items():
        setattr(contact, field, value)


def create_contact(
    session,
    values: dict,
    actor,
    operation_id=None,
    commit: bool = False,
) -> Contact:
    contact = Contact(
        id=uuid.uuid4(),
        org_id=values.get("org_id"),
        site_id=values.get("site_id"),
        member_identity=values.get("member_identity"),
        wechat_bind_status=values.get("wechat_bind_status"),
        is_primary=bool(values.get("is_primary", False)),
    )
    apply_patch(contact, {k: v for k, v in values.items() if k in TRACKED_FIELDS})
    contact.created_by = history.normalize_actor(actor)[0]
    session.add(contact)
    session.flush()
    history.record_change(
        session,
        OBJECT_TYPE_CONTACT,
        contact.id,
        "create",
        None,
        snapshot_contact(contact),
        actor,
        operation_id=operation_id,
    )
    if commit:
        session.commit()
    return contact


def update_contact(
    session,
    contact: Contact,
    patch: dict,
    actor,
    reason=None,
    operation_id=None,
    commit: bool = False,
):
    """Apply a patch and write exactly one update record when something moved."""
    if contact.deleted_at is not None:
        raise ContactInputError("contact is deleted")
    unknown = [key for key in patch if key not in TRACKED_FIELDS]
    if unknown:
        raise ContactInputError(
            "field is not registered for tracking: " + ", ".join(sorted(unknown))
        )
    before = snapshot_contact(contact)
    apply_patch(contact, patch)
    contact.updated_at = utcnow()
    session.flush()
    after = snapshot_contact(contact)
    if before == after:
        if commit:
            session.commit()
        return None
    row = history.record_change(
        session,
        OBJECT_TYPE_CONTACT,
        contact.id,
        "update",
        before,
        after,
        actor,
        reason=reason,
        operation_id=operation_id,
    )
    if commit:
        session.commit()
    return row


def update_mobile(
    session,
    contact: Contact,
    mobile: str,
    actor,
    operation_id=None,
    commit: bool = False,
):
    return update_contact(
        session,
        contact,
        {"mobile": mobile},
        actor,
        operation_id=operation_id,
        commit=commit,
    )


def soft_delete_contact(
    session,
    contact: Contact,
    actor,
    reason=None,
    operation_id=None,
    commit: bool = False,
):
    """Soft delete a contact and write the matching delete record."""
    if contact.deleted_at is not None:
        raise ContactInputError("contact is already deleted")
    before = snapshot_contact(contact)
    contact.deleted_at = utcnow()
    contact.updated_at = utcnow()
    session.flush()
    row = history.record_change(
        session,
        OBJECT_TYPE_CONTACT,
        contact.id,
        "delete",
        before,
        None,
        actor,
        reason=reason,
        operation_id=operation_id,
    )
    if commit:
        session.commit()
    return row


def restore_contact(
    session,
    contact: Contact,
    actor,
    reason=None,
    operation_id=None,
    commit: bool = False,
):
    """Clear deleted_at and write the matching restore record."""
    if contact.deleted_at is None:
        raise ContactInputError("contact is not deleted")
    contact.deleted_at = None
    contact.updated_at = utcnow()
    session.flush()
    row = history.record_change(
        session,
        OBJECT_TYPE_CONTACT,
        contact.id,
        "restore",
        None,
        snapshot_contact(contact),
        actor,
        reason=reason,
        operation_id=operation_id,
    )
    if commit:
        session.commit()
    return row
