"""Process configuration.

Only the environment is allowed to supply secrets. The change-history digest
key is read from CRM_HISTORY_HMAC_KEY; when it is absent or unusable the
process must refuse to start instead of falling back to a default key.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Mapping

ENV_HISTORY_HMAC_KEY = "CRM_HISTORY_HMAC_KEY"
ENV_DATABASE_URL = "DATABASE_URL"

DEFAULT_DATABASE_URL = "sqlite+pysqlite:///./var/crm.db"

MIN_HMAC_KEY_BYTES = 32

MISSING_KEY_MESSAGE = (
    "CRM_HISTORY_HMAC_KEY is not configured: refusing to start, because change "
    "history digests cannot be produced or verified without it. Generate one "
    "with: python -c \"import secrets; print(secrets.token_hex(32))\""
)


class MissingHistoryKeyError(RuntimeError):
    """Raised when CRM_HISTORY_HMAC_KEY is absent, blank, or too short."""


_key_state = {"key": None}


def set_history_key(raw) -> bytes:
    """Validate and install the digest key for this process."""
    if raw is None:
        raise MissingHistoryKeyError(MISSING_KEY_MESSAGE)
    if isinstance(raw, bytes):
        material = raw
    else:
        material = str(raw).encode("utf-8")
    if material.strip() == b"":
        raise MissingHistoryKeyError(MISSING_KEY_MESSAGE)
    if len(material) < MIN_HMAC_KEY_BYTES:
        raise MissingHistoryKeyError(
            MISSING_KEY_MESSAGE
            + " (key material is shorter than "
            + str(MIN_HMAC_KEY_BYTES)
            + " bytes)"
        )
    _key_state["key"] = material
    return material


def get_history_key() -> bytes:
    key = _key_state["key"]
    if key is None:
        raise MissingHistoryKeyError(MISSING_KEY_MESSAGE)
    return key


def has_history_key() -> bool:
    return _key_state["key"] is not None


def clear_history_key() -> None:
    _key_state["key"] = None


@dataclass(frozen=True)
class Settings:
    """Resolved runtime settings."""

    history_key: bytes
    database_url: str = DEFAULT_DATABASE_URL
    page_default_limit: int = 20
    page_max_limit: int = 100

    def __post_init__(self) -> None:
        if not self.history_key:
            raise MissingHistoryKeyError(MISSING_KEY_MESSAGE)
        set_history_key(self.history_key)
        if self.page_default_limit < 1:
            raise ValueError("page_default_limit must be >= 1")
        if self.page_max_limit < self.page_default_limit:
            raise ValueError("page_max_limit must be >= page_default_limit")


def load_settings(environ: Mapping[str, str] | None = None) -> Settings:
    """Build settings from an environment mapping (os.environ by default)."""
    env = os.environ if environ is None else environ
    raw_key = env.get(ENV_HISTORY_HMAC_KEY)
    if raw_key is None or str(raw_key).strip() == "":
        raise MissingHistoryKeyError(MISSING_KEY_MESSAGE)
    database_url = env.get(ENV_DATABASE_URL) or DEFAULT_DATABASE_URL
    return Settings(history_key=set_history_key(raw_key), database_url=database_url)
