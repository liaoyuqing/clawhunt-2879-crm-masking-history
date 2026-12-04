"""GET /api/crm/contacts/{id}/history: permission, paging, fail-closed output."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest
from sqlalchemy import update

from app import history
from app.models import CrmChangeLog
from tests.support import ACTOR_ID, MOBILE_OLD

pytestmark = pytest.mark.api

HISTORY_URL = "/api/crm/contacts/{}/history"


def seed_updates(session, contact, count: int):
    for index in range(count):
        history.record_change(
            session,
            "crm_contact",
            contact.id,
            "update",
            {"name": "Li Ming"},
            {"name": "Li Ming " + str(index)},
            ACTOR_ID,
        )
    session.commit()


def test_default_page_is_twenty(client, session, make_contact, auth_headers):
    contact = make_contact()
    seed_updates(session, contact, 25)
    response = client.get(HISTORY_URL.format(contact.id), headers=auth_headers)
    assert response.status_code == 200
    payload = response.json()
    assert len(payload["items"]) == 20
    assert payload["has_more"] is True
    assert payload["next_cursor"]


def test_limit_above_one_hundred_is_rejected(client, session, make_contact, auth_headers):
    contact = make_contact()
    seed_updates(session, contact, 105)
    too_big = client.get(
        HISTORY_URL.format(contact.id) + "?limit=500", headers=auth_headers
    )
    assert too_big.status_code == 422
    at_the_ceiling = client.get(
        HISTORY_URL.format(contact.id) + "?limit=100", headers=auth_headers
    )
    assert at_the_ceiling.status_code == 200
    assert len(at_the_ceiling.json()["items"]) == 100
    assert at_the_ceiling.json()["has_more"] is True


def test_limit_below_one_is_rejected(client, make_contact, auth_headers):
    contact = make_contact()
    response = client.get(
        HISTORY_URL.format(contact.id) + "?limit=0", headers=auth_headers
    )
    assert response.status_code == 422


def test_cursor_walk_covers_every_row_once(client, session, make_contact, auth_headers):
    contact = make_contact()
    seed_updates(session, contact, 25)
    seen = []
    cursor = None
    pages = 0
    while True:
        url = HISTORY_URL.format(contact.id) + "?limit=7"
        if cursor:
            url += "&cursor=" + cursor
        response = client.get(url, headers=auth_headers)
        assert response.status_code == 200
        payload = response.json()
        seen.extend(item["id"] for item in payload["items"])
        pages += 1
        cursor = payload["next_cursor"]
        if not cursor:
            break
        assert pages < 10
    assert pages == 4
    assert len(seen) == 25
    assert len(set(seen)) == 25


def test_same_timestamp_rows_page_without_gaps(client, session, make_contact, auth_headers):
    contact = make_contact()
    seed_updates(session, contact, 3)
    frozen = datetime(2026, 3, 4, 5, 6, 7, 891000, tzinfo=timezone.utc)
    session.execute(update(CrmChangeLog).values(created_at=frozen))
    session.commit()

    seen = []
    cursor = None
    for _ in range(3):
        url = HISTORY_URL.format(contact.id) + "?limit=1"
        if cursor:
            url += "&cursor=" + cursor
        payload = client.get(url, headers=auth_headers).json()
        seen.extend(item["id"] for item in payload["items"])
        cursor = payload["next_cursor"]
    assert len(seen) == 3
    assert len(set(seen)) == 3
    assert cursor is None


def test_items_are_newest_first(client, session, make_contact, auth_headers):
    contact = make_contact()
    seed_updates(session, contact, 6)
    payload = client.get(HISTORY_URL.format(contact.id), headers=auth_headers).json()
    stamps = [item["created_at"] for item in payload["items"]]
    assert stamps == sorted(stamps, reverse=True)


def test_missing_permission_is_forbidden(client, make_contact):
    contact = make_contact()
    response = client.get(
        HISTORY_URL.format(contact.id), headers={"X-Actor-Id": "actor-002"}
    )
    assert response.status_code == 403
    assert "crm.contact.read" in response.text


def test_missing_actor_is_unauthenticated(client, make_contact):
    contact = make_contact()
    response = client.get(HISTORY_URL.format(contact.id))
    assert response.status_code == 401


def test_unknown_contact_is_not_found(client, auth_headers):
    response = client.get(HISTORY_URL.format(uuid.uuid4()), headers=auth_headers)
    assert response.status_code == 404


def test_malformed_cursor_is_a_bad_request(client, make_contact, auth_headers):
    contact = make_contact()
    response = client.get(
        HISTORY_URL.format(contact.id) + "?cursor=not-a-cursor",
        headers=auth_headers,
    )
    assert response.status_code == 400


def test_row_with_plaintext_fails_closed(client, session, make_contact, auth_headers):
    contact = make_contact()
    session.add(
        CrmChangeLog(
            id=uuid.uuid4(),
            object_type="crm_contact",
            object_id=contact.id,
            action="update",
            actor=ACTOR_ID,
            actor_type="user",
            before={"mobile": MOBILE_OLD},
            after={"mobile": MOBILE_OLD},
            changes=[{"field": "mobile", "old": {"masked": "x"}, "new": MOBILE_OLD}],
            created_at=datetime.now(timezone.utc),
        )
    )
    session.commit()

    response = client.get(HISTORY_URL.format(contact.id), headers=auth_headers)
    assert response.status_code == 500
    assert "masking invariant" in response.text
    assert MOBILE_OLD not in response.text


def test_empty_history_returns_an_empty_page(client, make_contact, auth_headers):
    contact = make_contact()
    payload = client.get(HISTORY_URL.format(contact.id), headers=auth_headers).json()
    assert payload["items"] == []
    assert payload["next_cursor"] is None
    assert payload["has_more"] is False
