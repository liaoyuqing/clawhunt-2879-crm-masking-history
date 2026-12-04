"""Run a command and capture its console output as UTF-8 (no BOM).

Usage: python run_any.py <log path> <executable> [args...]
"""

from __future__ import annotations

import os
import subprocess
import sys


def main() -> int:
    log_path, *command = sys.argv[1:]
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUNBUFFERED"] = "1"
    with open(log_path, "wb") as handle:
        completed = subprocess.run(
            command,
            stdout=handle,
            stderr=subprocess.STDOUT,
            env=env,
        )
    return completed.returncode


if __name__ == "__main__":
    raise SystemExit(main())