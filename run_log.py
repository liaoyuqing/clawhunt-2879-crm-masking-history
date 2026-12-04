"""Run pytest with its console output redirected to a UTF-8 log file.

Usage: python run_log.py <log path> [pytest args...]
"""

from __future__ import annotations

import os
import subprocess
import sys


def main() -> int:
    log_path, *args = sys.argv[1:]
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUNBUFFERED"] = "1"
    with open(log_path, "wb") as handle:
        completed = subprocess.run(
            [sys.executable, "-m", "pytest", *args],
            stdout=handle,
            stderr=subprocess.STDOUT,
            env=env,
        )
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())