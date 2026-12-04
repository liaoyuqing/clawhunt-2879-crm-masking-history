"""Negative controls: prove the leak checks actually fail when masking is gone."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest

from app import config, history, masking
from app.models import CrmChangeLog
from app.service import update_contact
from tests.helpers import dump_history_text, find_needles, history_rows
from tests.support import (
    ACTOR_ID,
    EMAIL_OLD,
    MOBILE_OLD,
    TEST_HMAC_KEY,
    UNIONID,
)

pytestmark = pytest.mark.reverse


def _planted_row(session, object_id):
    row = CrmChangeLog(
        id=uuid.uuid4(),
        object_type="crm_contact",
        object_id=object_id,
        action="update",
        actor=ACTOR_ID,
        actor_type="user",
        before={"mobile": MOBILE_OLD, "email": EMAIL_OLD, "wechat_unionid": UNIONID},
        after={"mobile": MOBILE_OLD},
        changes=[{"field": "mobile", "old": MOBILE_OLD, "new": MOBILE_OLD}],
        created_at=datetime.now(timezone.utc),
    )
    session.add(row)
    session.commit()
    return row


def test_the_scan_does_detect_a_planted_plaintext_row(session, make_contact):
    contact = make_contact()
    _planted_row(session, contact.id)
    blob = dump_history_text(session)
    assert find_needles(blob, [MOBILE_OLD, EMAIL_OLD, UNIONID]) == [
        MOBILE_OLD,
        EMAIL_OLD,
        UNIONID,
    ]


def test_the_output_guard_rejects_a_planted_plaintext_row(session, make_contact):
    contact = make_contact()
    row = _planted_row(session, contact.id)
    with pytest.raises(history.LeakyHistoryPayload):
        history.serialize_row(row)


def test_masking_is_not_the_identity_function():
    assert masking.mask_mobile(MOBILE_OLD) != MOBILE_OLD
    assert masking.mask_email(EMAIL_OLD) != EMAIL_OLD
    envelope = masking.summarize_sensitive("wechat_unionid", UNIONID, b"k" * 24)
    assert UNIONID not in str(envelope)


def test_unionid_envelope_with_a_display_value_is_rejected():
    with pytest.raises(masking.UnsafeHistoryValue):
        masking.validate_envelope(
            "wechat_unionid", {"masked": "wx***", "digest": "b" * 64}
        )


def test_write_without_a_key_leaves_no_row_and_raises(session, make_contact):
    contact = make_contact()
    config.clear_history_key()
    with pytest.raises(config.MissingHistoryKeyError):
        update_contact(session, contact, {"mobile": "13700137000"}, actor=ACTOR_ID)
    session.rollback()
    config.set_history_key(TEST_HMAC_KEY)
    assert history_rows(session) == []


def test_a_bare_string_change_is_rejected_by_the_guard():
    payload = {
        "before": {"mobile": MOBILE_OLD},
        "after": {"mobile": "139****9000"},
        "changes": [],
    }
    with pytest.raises(history.LeakyHistoryPayload):
        history.guard_history_payload(payload)
