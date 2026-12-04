"""Inspection helpers: dump the whole history table as text and look for leaks."""

from __future__ import annotations

from sqlalchemy import inspect as sa_inspect, select, text

from app.models import CrmChangeLog


def history_rows(session, object_id=None) -> list:
    stmt = select(CrmChangeLog).order_by(
        CrmChangeLog.created_at.asc(), CrmChangeLog.id.asc()
    )
    if object_id is not None:
        stmt = stmt.where(CrmChangeLog.object_id == object_id)
    return list(session.execute(stmt).scalars().all())


def dump_history_text(session) -> str:
    """Serialize every column of every crm_change_log row into one string."""
    chunks = []
    for row in history_rows(session):
        mapper = sa_inspect(CrmChangeLog)
        chunks.append("row " + str(row.id))
        for column in mapper.columns:
            chunks.append(column.key + "=" + repr(getattr(row, column.key)))
    return "\n".join(chunks)


def dump_history_text_native(session) -> str:
    """Ask the database to render the whole table as text (PostgreSQL only)."""
    if session.bind.dialect.name != "postgresql":
        raise RuntimeError("native dump is only implemented for PostgreSQL")
    statement = text(
        "SELECT coalesce(string_agg(entry::text, chr(10)), '') "
        "FROM crm_change_log entry"
    )
    return session.execute(statement).scalar() or ""


def find_needles(blob: str, needles) -> list:
    return [needle for needle in needles if needle in blob]


def table_count(session) -> int:
    return len(history_rows(session))
