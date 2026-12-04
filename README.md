# CRM contact masking and change history (ticket S2-CRM-042)

Contact writes go through a change-history writer that never stores a plaintext
mobile number, email address or WeChat unionid. Sensitive values are reduced to a
display mask plus an HMAC-SHA256 digest keyed from the environment, so the same
number can still be recognised later without the number itself being kept.

## What is here

| Area | Module |
| --- | --- |
| Env handling, digest key | app/config.py |
| Tracked field registry | app/tracking.py |
| Masks and keyed digests | app/masking.py |
| The shared writer | app/history.py |
| Contact writes | app/service.py |
| The four service events | app/events.py |
| Negative-control plugins | tests/mutation/ |
| Permission stub | app/iam.py |
| HTTP endpoint | app/api.py |
| Application factory | app/main.py |
| Schema | migrations/versions/0001_crm_change_log.py |

Registered tracking fields (app/tracking.py, TRACKED_FIELDS): company_id, name,
title, mobile, email, member_identity, wechat_bind_status, wechat_unionid.

Sensitive among them (SENSITIVE_FIELDS): mobile, email, wechat_unionid.
wechat_unionid is digest-only (DIGEST_ONLY_FIELDS).

## Write points

| Call | action | Notes |
| --- | --- | --- |
| create_contact | create | one record per new contact |
| update_contact / update_mobile | update | nothing is written when the patch changes no tracked field |
| soft_delete_contact | delete | after is null; before is the masked final state |
| restore_contact | restore | before is null; after is the masked restored state |
| record_wechat_bind | event | reason=wechat_bind, actor_type=service |
| record_wechat_unbind | event | reason=wechat_unbind, actor_type=service |
| handover_primary | event | one record per contact, reason=primary_handover, shared operation_id |
| merge_contacts | merge | one record on the survivor and one on the merged contact, shared operation_id |

## Stored shape

    mobile, email        {"masked": "138****8000", "digest": "<64 hex>"}
    wechat_unionid       {"digest": "<64 hex>"}

The digest is HMAC-SHA256 over a canonical value:

* mobile: digits only, a leading country code 86 is dropped (keep the last 11)
* email: trimmed and lowercased
* wechat_unionid: trimmed

So the digest can be recomputed by hand: HMAC(key, "13900139000") in hex.

## Tables

crm_change_log (created by migration 0001 when the enterprise ticket has not
landed yet): id, org_id, site_id, created_at, created_by, updated_at, deleted_at,
object_type, object_id, action, actor, actor_type, reason, operation_id, before,
after, changes. before/after/changes are JSON (JSONB on PostgreSQL).

crm_contact: id, org_id, site_id, created_at, created_by, updated_at, deleted_at,
company_id, name, title, mobile, email, member_identity, wechat_bind_status,
wechat_unionid, is_primary.

## Environment

| Variable | Required | Meaning |
| --- | --- | --- |
| CRM_HISTORY_HMAC_KEY | yes | digest key, at least 32 bytes; startup fails without it |
| DATABASE_URL | no | defaults to a local SQLite file |
| TEST_DATABASE_URL | no | point the suite at a real database |
| ALEMBIC_DATABASE_URL | no | target for migrations |
| ALEMBIC_VERSION_TABLE | no | name of the revision table, for a shared database |

Export the key for this shell only, for example:

    set CRM_HISTORY_HMAC_KEY=read-it-from-your-secret-store
    export CRM_HISTORY_HMAC_KEY="read-it-from-your-secret-store"

A missing, blank or shorter-than-32-bytes key raises MissingHistoryKeyError from
config.load_settings, which is called by create_app, so importing app.asgi
fails before the server binds a port.

## Install and run

    python -m pip install -r requirements.txt
    python -m alembic upgrade head
    python -m uvicorn app.asgi:app

## Tests

    python -m pytest -v

87 passed, 1 skipped on SQLite (the skipped one asks PostgreSQL to render a
whole row as text). Against PostgreSQL 16 the same suite reports 88 passed.
Exit code 0 in both cases.

## Negative controls

The leak checks are proved to fail on purpose, so they are not tautologies:

    python -m pytest tests/test_ac1_plaintext.py -q -p tests.mutation.leak_masking_mutation
    python -m pytest tests/test_ac3_startup.py -q -p tests.mutation.skip_key_mutation

The first run must report 6 failed (masking replaced by a passthrough), the
second must report 2 failed (a default digest key invented). Both exit 1.
Recorded output is in docs/checks/mutation-masking-disabled.log and
docs/checks/mutation-key-check-removed.log.

To run it against PostgreSQL 16:

    export TEST_DATABASE_URL="postgresql+psycopg://<user>:<password>@<host>:<port>/<database>"
    python -m pytest -v

The suite creates and drops crm_contact / crm_change_log in that database.

## HTTP endpoint

    GET /api/crm/contacts/{id}/history?limit=20&cursor=<opaque>

* permission code crm.contact.read, supplied by the S2-IAM stub through the
  X-Actor-Id / X-Actor-Permissions / X-Org-Id headers
* limit defaults to 20; values outside 1..100 are rejected with 422
* ordering is newest first by created_at then id; the cursor is opaque base64url
* response items carry masked envelopes only; a row that somehow holds a bare
  value makes the endpoint answer 500 instead of returning it

## Integration points

1. record_change(session, object_type, object_id, action, before, after, actor,
   reason=None, operation_id=None) keeps the signature from the enterprise
   change-history ticket; replace app/history.py::record_change with the real
   one and the rest of this module keeps working.
2. app/iam.py::get_principal is a stub: swap it for real token verification and
   data-scope filtering; the endpoint only needs an actor id and the permission
   set.
3. Event write points assume the caller already resolved the contacts and has
   committed the surrounding transaction.

## Evidence

docs/checks/ac-states.log lists each acceptance criterion with the number of
tests, failures and the log file. docs/checks/junit holds the JUnit XML,
docs/checks/screenshots holds rendered copies of the runs,
docs/checks/mutation-*.log holds the negative controls (masking disabled, key
check removed) where the suite is expected to fail.
