"""Unit tests for the masking and digest primitives."""

from __future__ import annotations

import hashlib
import hmac

import pytest

from app import masking
from tests.support import (
    EMAIL_OLD,
    MOBILE_OLD,
    TEST_HMAC_KEY,
    TEST_HMAC_KEY_ALT,
    UNIONID,
)

KEY = TEST_HMAC_KEY.encode("utf-8")


def test_mask_mobile_keeps_three_and_four():
    assert masking.mask_mobile(MOBILE_OLD) == "138****8000"


def test_mask_mobile_collapses_country_code_and_separators():
    assert masking.mask_mobile("+86 138-0013-8000") == "138****8000"


def test_mask_mobile_of_short_input_reveals_nothing():
    assert masking.mask_mobile("12345") == "****"
    assert masking.mask_mobile(None) == "****"
    assert masking.mask_mobile("") == "****"


def test_mask_email_keeps_first_character_and_domain():
    assert masking.mask_email(EMAIL_OLD) == "z***@example.com"
    assert masking.mask_email("Alice@Example.COM") == "a***@example.com"
    assert masking.mask_email("a@b.cn") == "a***@b.cn"


def test_mask_email_of_garbage_reveals_nothing():
    assert masking.mask_email("not-an-email") == "***"
    assert masking.mask_email(None) == "***"


def test_digest_matches_independent_hmac_computation():
    expected = hmac.new(
        KEY, MOBILE_OLD.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    assert masking.digest_value("mobile", MOBILE_OLD, KEY) == expected
    assert len(expected) == 64


def test_digest_of_same_value_is_stable_and_keyed():
    first = masking.digest_value("mobile", MOBILE_OLD, KEY)
    second = masking.digest_value("mobile", MOBILE_OLD, KEY)
    other_key = masking.digest_value(
        "mobile", MOBILE_OLD, TEST_HMAC_KEY_ALT.encode("utf-8")
    )
    assert first == second
    assert first != other_key


def test_digest_of_different_values_differs():
    assert masking.digest_value(
        "mobile", MOBILE_OLD, KEY
    ) != masking.digest_value("mobile", "13900139000", KEY)


def test_email_digest_ignores_case_and_spacing():
    lower = masking.digest_value("email", EMAIL_OLD, KEY)
    upper = masking.digest_value("email", "  ZHANG.WEI@Example.com ", KEY)
    assert lower == upper


def test_summarize_mobile_carries_mask_and_digest():
    envelope = masking.summarize_sensitive("mobile", MOBILE_OLD, KEY)
    assert envelope["masked"] == "138****8000"
    assert len(envelope["digest"]) == 64
    assert MOBILE_OLD not in str(envelope)


def test_summarize_unionid_carries_digest_only():
    envelope = masking.summarize_sensitive("wechat_unionid", UNIONID, KEY)
    assert list(envelope.keys()) == ["digest"]
    assert UNIONID not in str(envelope)


def test_summarize_empty_values_become_null():
    assert masking.summarize_sensitive("mobile", None, KEY) is None
    assert masking.summarize_sensitive("email", "   ", KEY) is None


def test_summarize_rejects_non_sensitive_field():
    with pytest.raises(ValueError):
        masking.summarize_sensitive("name", "Li Ming", KEY)


def test_sanitize_snapshot_drops_untracked_and_masks_sensitive():
    snapshot = {
        "name": "Li Ming",
        "mobile": MOBILE_OLD,
        "email": EMAIL_OLD,
        "wechat_unionid": UNIONID,
        "salary": 12000,
        "org_id": "11111111-1111-1111-1111-111111111111",
    }
    sanitized = masking.sanitize_snapshot(snapshot, KEY)
    assert sanitized["name"] == "Li Ming"
    assert sanitized["mobile"]["masked"] == "138****8000"
    assert "salary" not in sanitized
    assert "org_id" not in sanitized
    assert list(sanitized["wechat_unionid"].keys()) == ["digest"]


def test_diff_snapshots_reports_only_changed_fields():
    before = masking.sanitize_snapshot({"name": "Li Ming", "mobile": MOBILE_OLD}, KEY)
    after = masking.sanitize_snapshot(
        {"name": "Li Ming", "mobile": "13900139000"}, KEY
    )
    changes = masking.diff_snapshots(before, after)
    assert [entry["field"] for entry in changes] == ["mobile"]


def test_validate_envelope_rejects_bare_value():
    with pytest.raises(masking.UnsafeHistoryValue):
        masking.validate_envelope("mobile", MOBILE_OLD)
    with pytest.raises(masking.UnsafeHistoryValue):
        masking.validate_envelope("mobile", {"masked": "138****8000"})
    masking.validate_envelope("mobile", {"masked": "138****8000", "digest": "a" * 64})
