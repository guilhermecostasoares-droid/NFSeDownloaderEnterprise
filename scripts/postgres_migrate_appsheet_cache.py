"""Migra o cache AppSheet do SQLite local para PostgreSQL.

O script e idempotente: recria/upserta linhas pela chave primaria
(table_name, row_key), sem apagar o SQLite.
"""

from __future__ import annotations

import argparse
import sqlite3
from pathlib import Path
from typing import Any

import psycopg

from postgres_common import PROJECT_ROOT, postgres_dsn


SQLITE_PATH = PROJECT_ROOT / "database" / "nfse_enterprise.db"
BATCH_SIZE = 1000


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Copia appsheet_cache_meta/appsheet_cache_rows para PostgreSQL."
    )
    parser.add_argument(
        "--sqlite-path",
        type=Path,
        default=SQLITE_PATH,
        help="Caminho do SQLite local.",
    )
    parser.add_argument(
        "--truncate",
        action="store_true",
        help="Limpa as tabelas PostgreSQL antes de copiar.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not args.sqlite_path.exists():
        raise SystemExit(f"SQLite nao encontrado: {args.sqlite_path}")

    sqlite_conn = sqlite3.connect(args.sqlite_path)
    sqlite_conn.row_factory = sqlite3.Row
    try:
        with psycopg.connect(postgres_dsn(), connect_timeout=20) as pg_conn:
            create_schema(pg_conn)
            if args.truncate:
                truncate_schema(pg_conn)
            meta_count = migrate_meta(sqlite_conn, pg_conn)
            row_count = migrate_rows(sqlite_conn, pg_conn)
            pg_conn.commit()
    finally:
        sqlite_conn.close()

    print(f"Metadados migrados: {meta_count}")
    print(f"Linhas migradas: {row_count}")
    return 0


def create_schema(conn: psycopg.Connection[Any]) -> None:
    with conn.cursor() as cursor:
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS appsheet_cache_meta(
                table_name text PRIMARY KEY,
                synced_at text,
                row_count integer DEFAULT 0,
                status text DEFAULT 'ok',
                message text DEFAULT ''
            )
            """
        )
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS appsheet_cache_rows(
                table_name text NOT NULL,
                row_key text NOT NULL,
                payload jsonb NOT NULL,
                PRIMARY KEY (table_name, row_key)
            )
            """
        )
        cursor.execute(
            """
            CREATE INDEX IF NOT EXISTS idx_appsheet_cache_rows_table
            ON appsheet_cache_rows(table_name)
            """
        )


def truncate_schema(conn: psycopg.Connection[Any]) -> None:
    with conn.cursor() as cursor:
        cursor.execute("TRUNCATE appsheet_cache_rows, appsheet_cache_meta")


def migrate_meta(
    sqlite_conn: sqlite3.Connection,
    pg_conn: psycopg.Connection[Any],
) -> int:
    rows = sqlite_conn.execute(
        """
        SELECT table_name, synced_at, row_count, status, message
        FROM appsheet_cache_meta
        ORDER BY table_name
        """
    ).fetchall()
    if not rows:
        return 0

    with pg_conn.cursor() as cursor:
        cursor.executemany(
            """
            INSERT INTO appsheet_cache_meta(
                table_name, synced_at, row_count, status, message
            )
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT(table_name) DO UPDATE SET
                synced_at = excluded.synced_at,
                row_count = excluded.row_count,
                status = excluded.status,
                message = excluded.message
            """,
            [
                (
                    row["table_name"],
                    row["synced_at"],
                    row["row_count"],
                    row["status"],
                    row["message"],
                )
                for row in rows
            ],
        )
    return len(rows)


def migrate_rows(
    sqlite_conn: sqlite3.Connection,
    pg_conn: psycopg.Connection[Any],
) -> int:
    offset = 0
    total = 0
    while True:
        rows = sqlite_conn.execute(
            """
            SELECT table_name, row_key, payload
            FROM appsheet_cache_rows
            ORDER BY table_name, row_key
            LIMIT ? OFFSET ?
            """,
            (BATCH_SIZE, offset),
        ).fetchall()
        if not rows:
            return total

        with pg_conn.cursor() as cursor:
            cursor.executemany(
                """
                INSERT INTO appsheet_cache_rows(table_name, row_key, payload)
                VALUES (%s, %s, %s::jsonb)
                ON CONFLICT(table_name, row_key) DO UPDATE SET
                    payload = excluded.payload
                """,
                [(row["table_name"], row["row_key"], row["payload"]) for row in rows],
            )
        pg_conn.commit()
        total += len(rows)
        offset += len(rows)
        print(f"Linhas copiadas: {total}")


if __name__ == "__main__":
    raise SystemExit(main())
