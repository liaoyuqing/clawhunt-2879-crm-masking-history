"""AC1: a mobile change keeps only masked values plus digests, and no plaintext
value of any sensitive field survives anywhere in the history table."""

from __future__ import annotations

import json

import pytest

from app import history
from app.service import create_contact, update_contact, update_mobile
from app.tracking import TRACKED_FIELDS
from tests.helpers import (
    dump_history_text,
    dump_history_text_native,
    find_needles,
    history_rows,
    table_count,
)
from tests.support import (
    ACTOR_ID,
    COMPANY_ID,
    EMAIL_NEW,
    EMAIL_OLD,
    MOBILE_NEW,
    MOBILE_OLD,
    ORG_ID,
    UNIONID,
)

pytestmark = pytest.mark.ac1

PLAINTEXT_NEEDLES = (
    MOBILE_OLD,
    MOBILE_NEW,
    "138 0013 8000",
    "138-0013-8000",
    "+8613800138000",
    EMAIL_OLD,
    EMAIL_NEW,
    "zhang.wei",
    "li.ming",
    UNIONID,
    "0f9a2c7d4b6e",
)

MASKED_MARKERS = ("138****8000", "139****9000", "z***@example.com")


def seed_contact_with_history(session):
    contact = create_contact(
        session,
        {
            "org_id": ORG_ID,
            "company_id": COMPANY_ID,
            "name": "Li Ming",
            "title": "Purchasing manager",
            "mobile": MOBILE_OLD,
            "email": EMAIL_OLD,
            "member_identity": "member",
            "wechat_bind_status": "bound",
            "wechat_unionid": UNIONID,
        },
        actor=ACTOR_ID,
    )
    update_contact(
        session,
        contact,
        {"mobile": MOBILE_NEW, "email": EMAIL_NEW},
        actor=ACTOR_ID,
    )
    session.commit()
    return contact


def test_mobile_change_stores_masked_old_and_new_with_digests(session):
    contact = seed_contact_with_history(session)
    rows = history_rows(session, contact.id)
    update_row = [row for row in rows if row.action == "update"][0]
    mobile_change = [entry for entry in update_row.changes if entry["field"] == "mobile"][0]

    assert mobile_change["old"]["masked"] == "138****8000"
    assert mobile_change["new"]["masked"] == "139****9000"
    assert len(mobile_change["old"]["digest"]) == 64
    assert len(mobile_change["new"]["digest"]) == 64
    assert mobile_change["old"]["digest"] != mobile_change["new"]["digest"]
    assert update_row.before["mobile"]["masked"] == "138****8000"
    assert update_row.after["mobile"]["masked"] == "139****9000"

    email_change = [entry for entry in update_row.changes if entry["field"] == "email"][0]
    assert email_change["old"]["masked"] == "z***@example.com"
    assert email_change["new"]["masked"] == "l***@example.com"
    assert email_change["old"]["digest"] != email_change["new"]["digest"]


def test_full_table_scan_finds_no_plaintext(session):
    contact = seed_contact_with_history(session)
    assert table_count(session) >= 2
    blob = dump_history_text(session)

    assert find_needles(blob, PLAINTEXT_NEEDLES) == []
    hits = [marker for marker in MASKED_MARKERS if marker in blob]
    assert hits == list(MASKED_MARKERS), "scan must see the masked values"
    assert str(contact.id) in blob


def test_native_table_text_scan_on_postgresql(session):
    if session.bind.dialect.name != "postgresql":
        pytest.skip("native row-to-text dump is PostgreSQL specific")
    seed_contact_with_history(session)
    native_blob = dump_history_text_native(session)
    assert len(native_blob) > 100
    assert find_needles(native_blob, PLAINTEXT_NEEDLES) == []
    assert "138****8000" in native_blob


def test_update_mobile_alone_leaves_no_trace_of_the_number(session):
    contact = create_contact(
        session,
        {
            "org_id": ORG_ID,
            "company_id": COMPANY_ID,
            "name": "Wang Fang",
            "mobile": MOBILE_OLD,
        },
        actor=ACTOR_ID,
    )
    update_mobile(session, contact, MOBILE_NEW, actor=ACTOR_ID)
    session.commit()
    blob = dump_history_text(session)
    assert MOBILE_OLD not in blob
    assert MOBILE_NEW not in blob
    assert "138****8000" in blob


def test_every_stored_snapshot_only_names_registered_fields(session):
    contact = seed_contact_with_history(session)
    for row in history_rows(session, contact.id):
        for side in (row.before, row.after):
            if not side:
                continue
            assert set(side.keys()).issubset(set(TRACKED_FIELDS))


def test_unionid_is_digest_only_in_history(session):
    contact = seed_contact_with_history(session)
    rows = history_rows(session, contact.id)
    assert len(rows) >= 2
    envelopes = [
        row.before["wechat_unionid"]
        for row in rows
        if row.before and "wechat_unionid" in row.before
    ]
    assert envelopes, "the create record should carry the unionid envelope"
    for envelope in envelopes:
        assert list(envelope.keys()) == ["digest"]
        assert len(envelope["digest"]) == 64


def test_api_response_carries_no_plaintext(client, session, auth_headers):
    contact = seed_contact_with_history(session)
    response = client.get(
        "/api/crm/contacts/" + str(contact.id) + "/history", headers=auth_headers
    )
    assert response.status_code == 200
    body = json.dumps(response.json(), ensure_ascii=False)
    assert find_needles(body, PLAINTEXT_NEEDLES) == []
    assert "138****8000" in body
    assert "139****9000" in body
    assert len(response.json()["items"]) == 2
