"""Drop and recreate all warehouse tables."""

from __future__ import annotations

import logging

import psycopg2

from .config import Settings
from .sql_queries import create_table_queries, drop_table_queries

log = logging.getLogger(__name__)


def run(conn, queries: list[str]) -> None:
    with conn.cursor() as cur:
        for query in queries:
            cur.execute(query)
    conn.commit()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    conn = psycopg2.connect(**Settings.load().connect_kwargs())
    try:
        run(conn, drop_table_queries)
        run(conn, create_table_queries)
        log.info("Tables created")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
