"""AC3: without CRM_HISTORY_HMAC_KEY the application must not start."""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys

import pytest

from app import config
from app.main import create_app

pytestmark = pytest.mark.ac3

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
ENV_NAME = "CRM_HISTORY_HMAC_KEY"


def _clean_environment(tmp_path) -> dict:
    environment = dict(os.environ)
    environment.pop(ENV_NAME, None)
    environment.pop("ALEMBIC_DATABASE_URL", None)
    environment["PYTHONPATH"] = str(REPO_ROOT)
    environment["DATABASE_URL"] = "sqlite+pysqlite:///" + (
        tmp_path / "startup.db"
    ).as_posix()
    return environment


def _import_asgi(tmp_path, key=None):
    environment = _clean_environment(tmp_path)
    if key is not None:
        environment[ENV_NAME] = key
    return subprocess.run(
        [sys.executable, "-c", "import app.asgi"],
        cwd=str(REPO_ROOT),
        env=environment,
        capture_output=True,
        text=True,
        timeout=180,
    )


def test_missing_key_is_rejected_by_load_settings():
    with pytest.raises(config.MissingHistoryKeyError) as caught:
        config.load_settings({})
    assert ENV_NAME in str(caught.value)


def test_blank_key_is_rejected():
    with pytest.raises(config.MissingHistoryKeyError):
        config.load_settings({ENV_NAME: "   "})


def test_short_key_is_rejected():
    with pytest.raises(config.MissingHistoryKeyError):
        config.load_settings({ENV_NAME: "too-short"})


def test_settings_without_key_is_rejected():
    with pytest.raises(config.MissingHistoryKeyError):
        config.Settings(history_key=b"")


def test_create_app_without_key_in_environment_fails(monkeypatch):
    monkeypatch.delenv(ENV_NAME, raising=False)
    with pytest.raises(config.MissingHistoryKeyError) as caught:
        create_app()
    assert ENV_NAME in str(caught.value)


def test_process_exits_non_zero_when_the_key_is_absent(tmp_path):
    completed = _import_asgi(tmp_path)
    assert completed.returncode != 0
    assert ENV_NAME in completed.stderr
    assert "MissingHistoryKeyError" in completed.stderr


def test_process_starts_when_the_key_is_present(tmp_path):
    completed = _import_asgi(tmp_path, key="ticket-2879-process-key-material")
    assert completed.returncode == 0, completed.stderr
    assert completed.stderr.strip() == ""


def test_healthz_reports_the_key_is_configured(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "history_key_configured": True}
