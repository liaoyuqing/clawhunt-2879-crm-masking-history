"""Print what database the suite is pointed at, without echoing credentials.

Usage: set TEST_DATABASE_URL, then run scripts/pg_env_probe.py.
"""

from __future__ import annotations

import os
import sys

from sqlalchemy import create_engine, text


def main() -> int:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        print("TEST_DATABASE_URL is not set")
        return 2
    engine = create_engine(url)
    with engine.connect() as connection:
        version = connection.execute(text("select version()")).scalar()
        extensions = connection.execute(
            text("select extname, extversion from pg_extension order by extname")
        ).all()
        tables = connection.execute(
            text(
                "select table_name from information_schema.tables "
                "where table_schema = 'public' order by table_name"
            )
        ).all()
    print("dialect: " + engine.dialect.name + " " + str(engine.dialect.server_version_info))
    print("version: " + str(version))
    for name, version_text in extensions:
        print("extension: " + name + " " + version_text)
    print("public tables: " + ", ".join(row[0] for row in tables))
    engine.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(main())
