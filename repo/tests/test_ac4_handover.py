"""AC4: after a primary handover each contact carries exactly one record."""

from __future__ import annotations

import uuid

import pytest

from app.events import ContactEventError, handover_primary
from app.tracking import (
    MEMBER_IDENTITY_MEMBER,
    MEMBER_IDENTITY_PRIMARY,
    REASON_PRIMARY_HANDOVER,
)
from tests.helpers import history_rows
from tests.support import ACTOR_ID, COMPANY_ID, OTHER_COMPANY_ID

pytestmark = pytest.mark.ac4


def test_handover_writes_one_record_per_contact(session, make_contact):
    outgoing = make_contact(
        name="Li Ming",
        member_identity=MEMBER_IDENTITY_PRIMARY,
        is_primary=True,
    )
    incoming = make_contact(name="Wang Fang", member_identity=MEMBER_IDENTITY_MEMBER)

    rows = handover_primary(session, outgoing, incoming, actor_id=ACTOR_ID)
    session.commit()

    assert len(rows) == 2
    outgoing_rows = history_rows(session, outgoing.id)
    incoming_rows = history_rows(session, incoming.id)
    assert len(outgoing_rows) == 1
    assert len(incoming_rows) == 1

    demoted = outgoing_rows[0]
    assert demoted.action == "event"
    assert demoted.reason == REASON_PRIMARY_HANDOVER
    assert demoted.actor_type == "service"
    assert demoted.changes == [
        {"field": "member_identity", "old": "primary", "new": "member"}
    ]

    promoted = incoming_rows[0]
    assert promoted.reason == REASON_PRIMARY_HANDOVER
    assert promoted.actor_type == "service"
    assert promoted.changes == [
        {"field": "member_identity", "old": "member", "new": "primary"}
    ]
    assert promoted.object_id == incoming.id


def test_handover_records_share_one_operation_id(session, make_contact):
    outgoing = make_contact(member_identity=MEMBER_IDENTITY_PRIMARY, is_primary=True)
    incoming = make_contact(name="Wang Fang", member_identity=MEMBER_IDENTITY_MEMBER)
    session.commit()

    rows = handover_primary(session, outgoing, incoming, actor_id=ACTOR_ID)
    session.commit()
    operation_ids = {row.operation_id for row in rows}
    assert len(operation_ids) == 1
    assert None not in operation_ids
    assert isinstance(operation_ids.pop(), uuid.UUID)
    assert history_rows(session, outgoing.id)[0].operation_id == (
        history_rows(session, incoming.id)[0].operation_id
    )


def test_handover_keeps_the_masked_mobile_intact(session, make_contact):
    outgoing = make_contact(member_identity=MEMBER_IDENTITY_PRIMARY, is_primary=True)
    incoming = make_contact(name="Wang Fang", member_identity=MEMBER_IDENTITY_MEMBER)
    handover_primary(session, outgoing, incoming, actor_id=ACTOR_ID)
    session.commit()
    row = history_rows(session, outgoing.id)[0]
    assert row.changes == [
        {"field": "member_identity", "old": "primary", "new": "member"}
    ]
    assert row.before["mobile"]["masked"] == "138****8000"


def test_handover_rejects_a_self_handover(session, make_contact):
    contact = make_contact(member_identity=MEMBER_IDENTITY_PRIMARY, is_primary=True)
    with pytest.raises(ContactEventError):
        handover_primary(session, contact, contact, actor_id=ACTOR_ID)
    assert history_rows(session) == []


def test_handover_rejects_a_contact_from_another_company(session, make_contact):
    outgoing = make_contact(member_identity=MEMBER_IDENTITY_PRIMARY, is_primary=True)
    stranger = make_contact(
        name="Stranger",
        company_id=OTHER_COMPANY_ID,
        member_identity=MEMBER_IDENTITY_MEMBER,
    )
    with pytest.raises(ContactEventError):
        handover_primary(session, outgoing, stranger, actor_id=ACTOR_ID)
    assert history_rows(session) == []


def test_handover_rejects_an_outgoing_contact_that_is_not_primary(
    session, make_contact
):
    outgoing = make_contact(member_identity=MEMBER_IDENTITY_MEMBER)
    incoming = make_contact(name="Wang Fang", member_identity=MEMBER_IDENTITY_MEMBER)
    with pytest.raises(ContactEventError):
        handover_primary(session, outgoing, incoming, actor_id=ACTOR_ID)
    assert history_rows(session) == []


def test_handover_reuses_a_caller_supplied_operation_id(session, make_contact):
    outgoing = make_contact(member_identity=MEMBER_IDENTITY_PRIMARY, is_primary=True)
    incoming = make_contact(name="Wang Fang", member_identity=MEMBER_IDENTITY_MEMBER)
    operation = uuid.uuid4()
    rows = handover_primary(
        session, outgoing, incoming, actor_id=ACTOR_ID, operation_id=operation
    )
    session.commit()
    assert {row.operation_id for row in rows} == {operation}
    assert outgoing.member_identity == MEMBER_IDENTITY_MEMBER
    assert incoming.member_identity == MEMBER_IDENTITY_PRIMARY
