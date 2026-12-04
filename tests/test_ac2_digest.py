"""AC2: the digest is deterministic per number and separates different numbers."""

from __future__ import annotations

import hashlib
import hmac

import pytest

from app import config, masking
from app.service import update_mobile
from tests.helpers import history_rows
from tests.support import (
    ACTOR_ID,
    MOBILE_NEW,
    MOBILE_OLD,
    TEST_HMAC_KEY,
    TEST_HMAC_KEY_ALT,
)

pytestmark = pytest.mark.ac2

KEY = TEST_HMAC_KEY.encode("utf-8")


def new_mobile_digest(session, contact):
    rows = history_rows(session, contact.id)
    update_row = [row for row in rows if row.action == "update"][0]
    entry = [item for item in update_row.changes if item["field"] == "mobile"][0]
    return entry["new"]["digest"]


def test_same_number_written_twice_gets_the_same_digest(session, make_contact):
    first = make_contact(name="Li Ming")
    second = make_contact(name="Wang Fang")
    update_mobile(session, first, MOBILE_NEW, actor=ACTOR_ID)
    update_mobile(session, second, MOBILE_NEW, actor=ACTOR_ID)
    session.commit()

    first_digest = new_mobile_digest(session, first)
    second_digest = new_mobile_digest(session, second)
    assert first_digest == second_digest
    assert len(first_digest) == 64


def test_different_numbers_get_different_digests(session, make_contact):
    first = make_contact(name="Li Ming")
    second = make_contact(name="Wang Fang")
    update_mobile(session, first, MOBILE_NEW, actor=ACTOR_ID)
    update_mobile(session, second, "13700137000", actor=ACTOR_ID)
    session.commit()
    assert new_mobile_digest(session, first) != new_mobile_digest(session, second)


def test_digest_matches_an_independent_hmac_computation(session, make_contact):
    contact = make_contact()
    update_mobile(session, contact, MOBILE_NEW, actor=ACTOR_ID)
    session.commit()
    expected = hmac.new(KEY, MOBILE_NEW.encode("utf-8"), hashlib.sha256).hexdigest()
    assert new_mobile_digest(session, contact) == expected


def test_separators_and_country_code_do_not_change_the_digest():
    base = masking.digest_value("mobile", MOBILE_NEW, KEY)
    assert masking.digest_value("mobile", "+86 139-0013-9000", KEY) == base
    assert masking.digest_value("mobile", "139 0013 9000", KEY) == base


def test_a_different_key_yields_a_different_digest():
    base = masking.digest_value("mobile", MOBILE_NEW, KEY)
    other = masking.digest_value(
        "mobile", MOBILE_NEW, TEST_HMAC_KEY_ALT.encode("utf-8")
    )
    assert base != other


def test_rotating_the_process_key_changes_new_records_only(
    session, make_contact
):
    contact = make_contact()
    update_mobile(session, contact, MOBILE_NEW, actor=ACTOR_ID)
    session.commit()
    before_digest = new_mobile_digest(session, contact)

    config.set_history_key(TEST_HMAC_KEY_ALT)
    try:
        second = make_contact(name="Wang Fang")
        update_mobile(session, second, MOBILE_NEW, actor=ACTOR_ID)
        session.commit()
        after_digest = new_mobile_digest(session, second)
    finally:
        config.set_history_key(TEST_HMAC_KEY)

    assert before_digest != after_digest
    assert history_rows(session, contact.id)[0].changes[0]["new"]["digest"] == (
        before_digest
    )
