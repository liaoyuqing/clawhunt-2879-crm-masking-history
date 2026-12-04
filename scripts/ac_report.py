"""Turn the JUnit XML evidence into docs/checks/ac-states.log.

Fixed fields per line: AC, status, tests, failures, errors, skipped, log, junit.
Every number is read from the XML produced by the run that is being recorded.
"""

from __future__ import annotations

import pathlib
import sys
import xml.etree.ElementTree as ElementTree

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECK_DIR = REPO_ROOT / "docs" / "checks"
JUNIT_DIR = CHECK_DIR / "junit"

FILES = (
    ("AC1", "ac1.xml", "docs/checks/pytest-ac1.log"),
    ("AC2", "ac2.xml", "docs/checks/pytest-ac2.log"),
    ("AC3", "ac3.xml", "docs/checks/pytest-ac3.log"),
    ("AC4", "ac4.xml", "docs/checks/pytest-ac4.log"),
    ("SUITE-SQLITE", "suite-sqlite.xml", "docs/checks/pytest-full-sqlite.log"),
    ("SUITE-PG16", "suite-pg16.xml", "docs/checks/pytest-full-pg16.log"),
)


def summarize(path: pathlib.Path) -> dict:
    root = ElementTree.parse(path).getroot()
    cases = root.findall(".//testcase")
    failures = sum(1 for case in cases if case.find("failure") is not None)
    errors = sum(1 for case in cases if case.find("error") is not None)
    skipped = sum(1 for case in cases if case.find("skipped") is not None)
    status = "PASS" if failures == 0 and errors == 0 else "FAIL"
    return {
        "status": status,
        "tests": len(cases),
        "failures": failures,
        "errors": errors,
        "skipped": skipped,
    }


def main() -> int:
    lines = []
    missing = 0
    for name, filename, log in FILES:
        path = JUNIT_DIR / filename
        if not path.exists():
            missing += 1
            lines.append(
                "AC=" + name + " status=MISSING tests=0 failures=0 errors=0 "
                "skipped=0 log=" + log + " junit=" + str(path.relative_to(REPO_ROOT))
            )
            continue
        stats = summarize(path)
        lines.append(
            "AC=" + name
            + " status=" + stats["status"]
            + " tests=" + str(stats["tests"])
            + " failures=" + str(stats["failures"])
            + " errors=" + str(stats["errors"])
            + " skipped=" + str(stats["skipped"])
            + " log=" + log
            + " junit=" + str(path.relative_to(REPO_ROOT)).replace("\\", "/")
        )
    CHECK_DIR.mkdir(parents=True, exist_ok=True)
    target = CHECK_DIR / "ac-states.log"
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0 if missing == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
