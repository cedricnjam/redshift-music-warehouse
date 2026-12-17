"""Stage raw JSON from S3 into Redshift, then transform into the star schema."""

from __future__ import annotations

import logging

import psycopg2

from .config import Settings
from .sql_queries import copy_table_queries, insert_table_queries

log = logging.getLogger(__name__)

ROW_COUNT_TABLES = ["songplays", "users", "songs", "artists", "time"]


def execute_all(conn, queries: list[str]) -> None:
    with conn.cursor() as cur:
        for query in queries:
            cur.execute(query)
            conn.commit()


def validate(conn, tables: list[str] = ROW_COUNT_TABLES) -> dict[str, int]:
    """Fail the run if any target table is empty."""
    counts = {}
    with conn.cursor() as cur:
        for table in tables:
            cur.execute(f"SELECT COUNT(*) FROM {table}")  # table names are constants above
            counts[table] = cur.fetchone()[0]
    empty = [t for t, n in counts.items() if n == 0]
    if empty:
        raise RuntimeError(f"Empty tables after load: {empty}")
    return counts


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    settings = Settings.load()
    conn = psycopg2.connect(**settings.connect_kwargs())
    try:
        execute_all(conn, copy_table_queries(settings))
        execute_all(conn, insert_table_queries)
        log.info("Row counts: %s", validate(conn))
    finally:
        conn.close()


if __name__ == "__main__":
    main()
