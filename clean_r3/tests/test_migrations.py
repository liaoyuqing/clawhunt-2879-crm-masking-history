"""Alembic migration must build and tear down the schema on a scratch database."""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys

import pytest
from sqlalchemy import create_engine, inspect

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]

EXPECTED_LOG_COLUMNS = {
    "id",
    "org_id",
    "site_id",
    "created_at",
    "created_by",
    "updated_at",
    "deleted_at",
    "object_type",
    "object_id",
    "action",
    "actor",
    "actor_type",
    "reason",
    "operation_id",
    "before",
    "after",
    "changes",
}


def run_alembic(arguments, database_url):
    environment = dict(os.environ)
    environment["ALEMBIC_DATABASE_URL"] = database_url
    environment["PYTHONPATH"] = str(REPO_ROOT)
    return subprocess.run(
        [sys.executable, "-m", "alembic"] + arguments,
        cwd=str(REPO_ROOT),
        env=environment,
        capture_output=True,
        text=True,
        timeout=240,
    )


@pytest.fixture()
def scratch_url(tmp_path):
    return "sqlite+pysqlite:///" + (tmp_path / "migrate.db").as_posix()


def test_upgrade_creates_the_change_log_schema(scratch_url):
    completed = run_alembic(["upgrade", "head"], scratch_url)
    assert completed.returncode == 0, completed.stderr

    engine = create_engine(scratch_url)
    inspector = inspect(engine)
    assert "crm_change_log" in inspector.get_table_names()
    assert "crm_contact" in inspector.get_table_names()
    columns = {column["name"] for column in inspector.get_columns("crm_change_log")}
    assert columns == EXPECTED_LOG_COLUMNS
    index_names = {
        index["name"] for index in inspector.get_indexes("crm_change_log")
    }
    assert "ix_crm_change_log_object_cursor" in index_names
    assert "ix_crm_change_log_operation_id" in index_names
    engine.dispose()


def test_upgrade_is_idempotent(scratch_url):
    first = run_alembic(["upgrade", "head"], scratch_url)
    second = run_alembic(["upgrade", "head"], scratch_url)
    assert first.returncode == 0, first.stderr
    assert second.returncode == 0, second.stderr


def test_downgrade_removes_both_tables(scratch_url):
    assert run_alembic(["upgrade", "head"], scratch_url).returncode == 0
    completed = run_alembic(["downgrade", "base"], scratch_url)
    assert completed.returncode == 0, completed.stderr
    engine = create_engine(scratch_url)
    tables = set(inspect(engine).get_table_names())
    assert "crm_change_log" not in tables
    assert "crm_contact" not in tables
    engine.dispose()
