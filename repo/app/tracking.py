"""Registration of the contact fields that the change history tracks."""

from __future__ import annotations

TRACKED_FIELDS = (
    "company_id",
    "name",
    "title",
    "mobile",
    "email",
    "member_identity",
    "wechat_bind_status",
    "wechat_unionid",
)

SENSITIVE_FIELDS = ("mobile", "email", "wechat_unionid")

DIGEST_ONLY_FIELDS = ("wechat_unionid",)

OBJECT_TYPE_CONTACT = "crm_contact"

SUPPORTED_OBJECT_TYPES = (OBJECT_TYPE_CONTACT,)

ACTION_CREATE = "create"
ACTION_UPDATE = "update"
ACTION_DELETE = "delete"
ACTION_RESTORE = "restore"
ACTION_EVENT = "event"
ACTION_MERGE = "merge"

SUPPORTED_ACTIONS = (
    ACTION_CREATE,
    ACTION_UPDATE,
    ACTION_DELETE,
    ACTION_RESTORE,
    ACTION_EVENT,
    ACTION_MERGE,
)

REASON_WECHAT_BIND = "wechat_bind"
REASON_WECHAT_UNBIND = "wechat_unbind"
REASON_PRIMARY_HANDOVER = "primary_handover"
REASON_CONTACT_MERGE = "contact_merge"

ACTOR_TYPE_USER = "user"
ACTOR_TYPE_SERVICE = "service"

SUPPORTED_ACTOR_TYPES = (ACTOR_TYPE_USER, ACTOR_TYPE_SERVICE)

MEMBER_IDENTITY_PRIMARY = "primary"
MEMBER_IDENTITY_MEMBER = "member"

WECHAT_STATUS_UNBOUND = "unbound"
WECHAT_STATUS_BOUND = "bound"
WECHAT_STATUS_MERGED = "merged"

PERMISSION_CRM_CONTACT_READ = "crm.contact.read"

HISTORY_ROUTE = "/api/crm/contacts/{contact_id}/history"
