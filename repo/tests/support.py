"""Shared constants for the test suite (fictional data only)."""

from __future__ import annotations

import uuid

TEST_HMAC_KEY = "ticket-2879-test-only-digest-key"
TEST_HMAC_KEY_ALT = "ticket-2879-second-digest-key-2026"

ORG_ID = uuid.UUID("11111111-1111-1111-1111-111111111111")
COMPANY_ID = uuid.UUID("22222222-2222-2222-2222-222222222222")
OTHER_COMPANY_ID = uuid.UUID("33333333-3333-3333-3333-333333333333")

MOBILE_OLD = "13800138000"
MOBILE_NEW = "13900139000"
EMAIL_OLD = "zhang.wei@example.com"
EMAIL_NEW = "li.ming@example.com"
UNIONID = "wx-unionid-0f9a2c7d4b6e"

READ_PERMISSION = "crm.contact.read"

ACTOR_ID = "actor-001"

DEFAULT_CONTACT = {
    "org_id": ORG_ID,
    "company_id": COMPANY_ID,
    "name": "Li Ming",
    "title": "Purchasing manager",
    "mobile": MOBILE_OLD,
    "email": EMAIL_OLD,
    "member_identity": "member",
    "wechat_bind_status": "unbound",
    "wechat_unionid": None,
}
