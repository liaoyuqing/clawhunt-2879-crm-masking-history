from __future__ import annotations

import os

import psycopg

url = os.environ["TEST_DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://")
with psycopg.connect(url, autocommit=True) as conn:
    rows = conn.execute(
        "select pid, state, application_name, now() - query_start as dur, left(query, 60) "
        "from pg_stat_activity where datname = 'dazi_test16' order by query_start"
    ).fetchall()
    for row in rows:
        print(row)
    tables = conn.execute(
        "select table_name from information_schema.tables where table_schema = 'public' order by 1"
    ).fetchall()
    print("TABLES", [t[0] for t in tables])