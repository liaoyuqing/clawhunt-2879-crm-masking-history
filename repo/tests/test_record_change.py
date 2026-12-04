"""The record_change contract and its guard rails."""

from __future__ import annotations

import uuid

import pytest

from app import config, history
from tests.helpers import history_rows
from tests.support import (
    ACTOR_ID,
    COMPANY_ID,
    MOBILE_NEW,
    MOBILE_OLD,
    ORG_ID,
    TEST_HMAC_KEY,
)


def test_positional_signature_matches_the_enterprise_contract(session, make_contact):
    contact = make_contact()
    before = {"mobile": MOBILE_OLD, "name": "Li Ming"}
    after = {"mobile": MOBILE_NEW, "name": "Li Ming"}
    row = history.record_change(
        session,
        "crm_contact",
        contact.id,
        "update",
        before,
        after,
        ACTOR_ID,
    )
    session.commit()
    assert row.actor == ACTOR_ID
    assert row.actor_type == "user"
    assert row.reason is None
    assert row.operation_id is None
    assert row.object_id == contact.id
    assert row.before["mobile"]["masked"] == "138****8000"
    assert row.after["mobile"]["masked"] == "139****9000"


def test_reason_and_operation_id_are_persisted(session, make_contact):
    contact = make_contact()
    operation = uuid.uuid4()
    row = history.record_change(
        session,
        "crm_contact",
        contact.id,
        "event",
        {"name": "Li Ming"},
        {"name": "Li Ming"},
        {"id": "svc-1", "type": "service"},
        reason="wechat_bind",
        operation_id=operation,
    )
    session.commit()
    assert row.reason == "wechat_bind"
    assert row.operation_id == operation
    assert row.actor_type == "service"


def test_untracked_field_is_not_stored(session, make_contact):
    contact = make_contact()
    row = history.record_change(
        session,
        "crm_contact",
        contact.id,
        "update",
        {"name": "Li Ming", "salary": 12000, "internal_note": "keep out"},
        {"name": "Li Ming", "salary": 13000, "internal_note": "changed"},
        ACTOR_ID,
    )
    session.commit()
    assert "salary" not in row.before
    assert "internal_note" not in row.before
    assert "salary" not in row.after
    assert row.changes == []


def test_unsupported_object_type_is_rejected(session, make_contact):
    contact = make_contact()
    with pytest.raises(history.HistoryError):
        history.record_change(
            session, "crm_invoice", contact.id, "update", {}, {}, ACTOR_ID
        )


def test_unsupported_action_is_rejected(session, make_contact):
    contact = make_contact()
    with pytest.raises(history.HistoryError):
        history.record_change(
            session, "crm_contact", contact.id, "archive", {}, {}, ACTOR_ID
        )


def test_blank_actor_is_rejected(session, make_contact):
    contact = make_contact()
    with pytest.raises(history.HistoryError):
        history.record_change(
            session, "crm_contact", contact.id, "update", {}, {}, "  "
        )


def test_phone_number_is_rejected_as_actor(session, make_contact):
    contact = make_contact()
    for actor_id in ("13800138000", "+86 138-0013-8000"):
        with pytest.raises(history.HistoryError) as caught:
            history.record_change(
                session, "crm_contact", contact.id, "update", {}, {}, actor_id
            )
        assert "must not be a contact value" in str(caught.value)
    assert history_rows(session) == []


def test_email_address_is_rejected_as_actor(session, make_contact):
    contact = make_contact()
    with pytest.raises(history.HistoryError) as caught:
        history.record_change(
            session,
            "crm_contact",
            contact.id,
            "update",
            {},
            {},
            "li.ming@example.com",
        )
    assert "must not be a contact value" in str(caught.value)
    assert history_rows(session) == []


def test_org_id_is_taken_from_the_snapshot(session, make_contact):
    contact = make_contact()
    row = history.record_change(
        session,
        "crm_contact",
        contact.id,
        "create",
        None,
        {"org_id": ORG_ID, "company_id": COMPANY_ID, "name": "Li Ming"},
        ACTOR_ID,
    )
    session.commit()
    assert row.org_id == ORG_ID


def test_create_and_delete_diffs_are_asymmetric(session, make_contact):
    contact = make_contact()
    created = history.record_change(
        session,
        "crm_contact",
        contact.id,
        "create",
        None,
        {"name": "Li Ming", "mobile": MOBILE_OLD},
        ACTOR_ID,
    )
    removed = history.record_change(
        session,
        "crm_contact",
        contact.id,
        "delete",
        {"name": "Li Ming", "mobile": MOBILE_OLD},
        None,
        ACTOR_ID,
    )
    session.commit()
    assert created.before is None
    assert [entry["old"] for entry in created.changes] == [None, None]
    assert removed.after is None
    assert [entry["new"] for entry in removed.changes] == [None, None]


def test_writing_without_configured_key_fails(session, make_contact):
    contact = make_contact()
    config.clear_history_key()
    with pytest.raises(config.MissingHistoryKeyError):
        history.record_change(
            session, "crm_contact", contact.id, "update", {}, {}, ACTOR_ID
        )
    config.set_history_key(TEST_HMAC_KEY)
    assert history_rows(session) == []


def test_cursor_round_trip_and_malformed_cursor(session):
    with pytest.raises(history.HistoryError):
        history.decode_cursor("not-base64-$$$")
    with pytest.raises(history.HistoryError):
        history.decode_cursor("")
    encoded = history.encode_cursor(
        type("Row", (), {"created_at": __import__("datetime").datetime.now(
            __import__("datetime").timezone.utc
        ), "id": uuid.uuid4()})()
    )
    moment, row_id = history.decode_cursor(encoded)
    assert moment.tzinfo is not None
    assert isinstance(row_id, uuid.UUID)


def test_limit_clamping_rules():
    assert history.clamp_limit(None) == 20
    assert history.clamp_limit(5) == 5
    assert history.clamp_limit(500) == 100
    with pytest.raises(history.HistoryError):
        history.clamp_limit(0)
