"""create crm_contact and the shared crm_change_log table

Revision ID: 0001_crm_change_log
Revises:
Create Date: 2026-12-04
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001_crm_change_log"
down_revision = None
branch_labels = None
depends_on = None

JSON_TYPE = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def _audit_columns() -> list:
    return [
        sa.Column("org_id", sa.Uuid(), nullable=True),
        sa.Column("site_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(length=128), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    ]


def upgrade() -> None:
    op.create_table(
        "crm_contact",
        sa.Column("id", sa.Uuid(), primary_key=True),
        *_audit_columns(),
        sa.Column("company_id", sa.Uuid(), nullable=True),
        sa.Column("name", sa.String(length=128), nullable=True),
        sa.Column("title", sa.String(length=128), nullable=True),
        sa.Column("mobile", sa.String(length=32), nullable=True),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("member_identity", sa.String(length=32), nullable=True),
        sa.Column("wechat_bind_status", sa.String(length=32), nullable=True),
        sa.Column("wechat_unionid", sa.String(length=128), nullable=True),
        sa.Column("is_primary", sa.Boolean(), nullable=False),
    )
    op.create_index("ix_crm_contact_org_id", "crm_contact", ["org_id"])
    op.create_index("ix_crm_contact_company_id", "crm_contact", ["company_id"])
    op.create_index("ix_crm_contact_deleted_at", "crm_contact", ["deleted_at"])

    op.create_table(
        "crm_change_log",
        sa.Column("id", sa.Uuid(), primary_key=True),
        *_audit_columns(),
        sa.Column("object_type", sa.String(length=64), nullable=False),
        sa.Column("object_id", sa.Uuid(), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("actor", sa.String(length=128), nullable=False),
        sa.Column("actor_type", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.String(length=64), nullable=True),
        sa.Column("operation_id", sa.Uuid(), nullable=True),
        sa.Column("before", JSON_TYPE, nullable=True),
        sa.Column("after", JSON_TYPE, nullable=True),
        sa.Column("changes", JSON_TYPE, nullable=True),
    )
    op.create_index("ix_crm_change_log_org_id", "crm_change_log", ["org_id"])
    op.create_index("ix_crm_change_log_deleted_at", "crm_change_log", ["deleted_at"])
    op.create_index(
        "ix_crm_change_log_operation_id", "crm_change_log", ["operation_id"]
    )
    op.create_index(
        "ix_crm_change_log_object_cursor",
        "crm_change_log",
        ["object_type", "object_id", "created_at", "id"],
    )


def downgrade() -> None:
    op.drop_index("ix_crm_change_log_object_cursor", table_name="crm_change_log")
    op.drop_index("ix_crm_change_log_operation_id", table_name="crm_change_log")
    op.drop_index("ix_crm_change_log_deleted_at", table_name="crm_change_log")
    op.drop_index("ix_crm_change_log_org_id", table_name="crm_change_log")
    op.drop_table("crm_change_log")
    op.drop_index("ix_crm_contact_deleted_at", table_name="crm_contact")
    op.drop_index("ix_crm_contact_company_id", table_name="crm_contact")
    op.drop_index("ix_crm_contact_org_id", table_name="crm_contact")
    op.drop_table("crm_contact")
