"""Alembic environment; the database URL comes from the environment only."""

from __future__ import annotations

import os
import sys
from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.models import Base  # noqa: E402

config = context.config

if config.config_file_name is not None and config.get_section("loggers"):
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata

DEFAULT_URL = "sqlite+pysqlite:///./var/crm.db"


def ensure_sqlite_directory(url: str) -> None:
    """A fresh clone has no var/ directory; create it before connecting."""
    if not url.startswith("sqlite"):
        return
    _, _, tail = url.partition(":///")
    if not tail or tail == ":memory:":
        return
    parent = os.path.dirname(os.path.abspath(tail))
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)


def version_table_name() -> str:
    """Keep this project's revision pointer out of a shared alembic_version."""
    return os.environ.get("ALEMBIC_VERSION_TABLE", "alembic_version")


def database_url() -> str:
    for name in ("ALEMBIC_DATABASE_URL", "DATABASE_URL"):
        value = os.environ.get(name)
        if value:
            return value
    return DEFAULT_URL


def run_migrations_offline() -> None:
    ensure_sqlite_directory(database_url())
    context.configure(
        url=database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        version_table=version_table_name(),
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    ensure_sqlite_directory(database_url())
    connectable = create_engine(database_url(), future=True, poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            version_table=version_table_name(),
        )
        with context.begin_transaction():
            context.run_migrations()
    connectable.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
