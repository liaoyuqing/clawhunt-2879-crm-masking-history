"""The service write points: bind, unbind, handover, merge, delete, restore."""

from __future__ import annotations

import uuid

import pytest

from app.events import (
    ContactEventError,
    handover_primary,
    merge_contacts,
    record_wechat_bind,
    record_wechat_unbind,
)
from app.service import (
    ContactInputError,
    restore_contact,
    soft_delete_contact,
    update_contact,
)
from app.tracking import (
    MEMBER_IDENTITY_MEMBER,
    MEMBER_IDENTITY_PRIMARY,
    REASON_CONTACT_MERGE,
    REASON_PRIMARY_HANDOVER,
    REASON_WECHAT_BIND,
    REASON_WECHAT_UNBIND,
)
from tests.helpers import dump_history_text, history_rows
from tests.support import ACTOR_ID, UNIONID

pytestmark = pytest.mark.events


def test_bind_records_an_event_with_service_actor_and_digest_only(session, make_contact):
    contact = make_contact()
    row = record_wechat_bind(session, contact, ACTOR_ID, UNIONID)
    session.commit()

    assert row.action == "event"
    assert row.reason == REASON_WECHAT_BIND
    assert row.actor_type == "service"
    assert row.actor == ACTOR_ID
    assert row.after["wechat_bind_status"] == "bound"
    assert list(row.after["wechat_unionid"].keys()) == ["digest"]
    assert contact.wechat_bind_status == "bound"
    assert contact.wechat_unionid == UNIONID
    assert UNIONID not in dump_history_text(session)


def test_bind_requires_a_unionid(session, make_contact):
    contact = make_contact()
    with pytest.raises(ContactEventError):
        record_wechat_bind(session, contact, ACTOR_ID, "")
    assert history_rows(session) == []


def test_unbind_records_an_event_and_removes_the_binding(session, make_contact):
    contact = make_contact(wechat_bind_status="bound", wechat_unionid=UNIONID)
    row = record_wechat_unbind(session, contact, ACTOR_ID)
    session.commit()

    assert row.action == "event"
    assert row.reason == REASON_WECHAT_UNBIND
    assert row.actor_type == "service"
    assert row.before["wechat_bind_status"] == "bound"
    assert row.after["wechat_bind_status"] == "unbound"
    assert row.after["wechat_unionid"] is None
    unionid_change = [
        entry for entry in row.changes if entry["field"] == "wechat_unionid"
    ][0]
    assert list(unionid_change["old"].keys()) == ["digest"]
    assert unionid_change["new"] is None
    assert contact.wechat_bind_status == "unbound"
    assert contact.wechat_unionid is None


def test_merge_writes_two_records_sharing_one_operation_id(session, make_contact):
    survivor = make_contact(name="Li Ming", wechat_bind_status="unbound")
    merged = make_contact(
        name="Li Ming (old card)",
        wechat_bind_status="bound",
        wechat_unionid=UNIONID,
        member_identity=MEMBER_IDENTITY_MEMBER,
    )
    rows = merge_contacts(session, survivor, merged, actor_id=ACTOR_ID)
    session.commit()

    assert len(rows) == 2
    assert {row.object_id for row in rows} == {survivor.id, merged.id}
    assert {row.operation_id for row in rows} == {rows[0].operation_id}
    assert rows[0].operation_id is not None
    assert {row.reason for row in rows} == {REASON_CONTACT_MERGE}
    assert {row.action for row in rows} == {"merge"}
    assert merged.deleted_at is not None
    assert merged.wechat_bind_status == "merged"
    assert survivor.wechat_unionid == UNIONID
    assert survivor.wechat_bind_status == "bound"
    assert len(history_rows(session, survivor.id)) == 1
    assert len(history_rows(session, merged.id)) == 1


def test_merge_rejects_self_merge(session, make_contact):
    contact = make_contact()
    with pytest.raises(ContactEventError):
        merge_contacts(session, contact, contact, actor_id=ACTOR_ID)


def test_all_four_write_points_share_one_operation_id(session, make_contact):
    operation = uuid.uuid4()
    outgoing = make_contact(
        member_identity=MEMBER_IDENTITY_PRIMARY, is_primary=True, name="Li Ming"
    )
    incoming = make_contact(name="Wang Fang", member_identity=MEMBER_IDENTITY_MEMBER)
    third = make_contact(name="Zhao Lei")
    fourth = make_contact(name="Sun Qi")

    record_wechat_bind(session, third, ACTOR_ID, UNIONID, operation_id=operation)
    record_wechat_unbind(session, third, ACTOR_ID, operation_id=operation)
    handover_primary(
        session, outgoing, incoming, actor_id=ACTOR_ID, operation_id=operation
    )
    merge_contacts(session, third, fourth, actor_id=ACTOR_ID, operation_id=operation)
    session.commit()

    stamped = [
        row
        for row in history_rows(session)
        if row.operation_id == operation
    ]
    assert len(stamped) == 6
    reasons = sorted(row.reason or "" for row in stamped)
    assert reasons.count(REASON_WECHAT_BIND) == 1
    assert reasons.count(REASON_WECHAT_UNBIND) == 1
    assert reasons.count(REASON_PRIMARY_HANDOVER) == 2
    assert reasons.count(REASON_CONTACT_MERGE) == 2


def test_update_with_identical_values_writes_nothing(session, make_contact):
    contact = make_contact()
    row = update_contact(
        session,
        contact,
        {"mobile": contact.mobile, "name": contact.name},
        actor=ACTOR_ID,
    )
    session.commit()
    assert row is None
    assert history_rows(session) == []


def test_soft_delete_writes_one_delete_record_with_masked_tail(session, make_contact):
    contact = make_contact()
    row = soft_delete_contact(session, contact, ACTOR_ID)
    session.commit()

    assert row.action == "delete"
    assert row.after is None
    assert all(entry["new"] is None for entry in row.changes)
    assert row.before["mobile"]["masked"] == "138****8000"
    assert "13800138000" not in dump_history_text(session)
    assert contact.deleted_at is not None
    assert len(history_rows(session, contact.id)) == 1


def test_soft_delete_twice_is_rejected_and_leaves_one_record(session, make_contact):
    contact = make_contact()
    soft_delete_contact(session, contact, ACTOR_ID)
    session.commit()
    with pytest.raises(ContactInputError):
        soft_delete_contact(session, contact, ACTOR_ID)
    assert len(history_rows(session, contact.id)) == 1


def test_restore_writes_a_restore_record(session, make_contact):
    contact = make_contact()
    soft_delete_contact(session, contact, ACTOR_ID)
    session.commit()
    row = restore_contact(session, contact, ACTOR_ID)
    session.commit()

    assert row.action == "restore"
    assert row.before is None
    assert row.after["name"] == "Li Ming"
    assert contact.deleted_at is None
    assert [entry.action for entry in history_rows(session, contact.id)] == [
        "delete",
        "restore",
    ]
