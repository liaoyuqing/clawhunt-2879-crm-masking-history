"""Negative control: store raw values instead of masked envelopes.

Run it with:

    python -m pytest tests/test_ac1_plaintext.py -q -p tests.mutation.leak_masking_mutation

Every AC1 leak assertion must then fail, which proves the checks are not
vacuous. This plugin is never imported by the normal suite.
"""

from __future__ import annotations


def pytest_configure(config):
    from app import masking

    def leaky_snapshot(snapshot, key):
        if snapshot is None:
            return None
        if not isinstance(snapshot, dict):
            raise TypeError("history snapshot must be a mapping or None")
        return dict(snapshot)

    masking.sanitize_snapshot = leaky_snapshot
    print("MUTATION ACTIVE: sanitize_snapshot now stores raw values")
