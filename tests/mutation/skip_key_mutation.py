"""Negative control: pretend a digest key is always configured.

Run it with:

    python -m pytest tests/test_ac3_startup.py -q -p tests.mutation.skip_key_mutation

The two startup assertions that require MissingHistoryKeyError must fail,
which proves AC3 is a real gate and not a tautology.
"""

from __future__ import annotations

import os

DEFAULT_KEY = "mutation-default-key-material-32-bytes"


def pytest_configure(config):
    from app import config

    original_load_settings = config.load_settings

    def lenient_load_settings(environ=None):
        source = os.environ if environ is None else environ
        patched = dict(source)
        patched.setdefault(config.ENV_HISTORY_HMAC_KEY, DEFAULT_KEY)
        return original_load_settings(patched)

    config.load_settings = lenient_load_settings
    print("MUTATION ACTIVE: load_settings invents a default key")
