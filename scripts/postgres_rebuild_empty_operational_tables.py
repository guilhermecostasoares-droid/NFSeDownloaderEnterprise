"""Recria materializacoes terminal_* operacionais vazias com schema completo."""

from __future__ import annotations

import sys
from pathlib import Path

import psycopg
from psycopg import sql

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from migrate_all_data_to_neon import (  # noqa: E402
    EMPTY_OPERATIONAL_TABLES,
    OPERATIONAL_TABLE_COLUMNS,
    slug,
)
from postgres_common import postgres_dsn  # noqa: E402


def main() -> int:
    with psycopg.connect(postgres_dsn(), connect_timeout=20) as conn:
        with conn.cursor() as cursor:
            ensure_catalog(cursor)
            for source_table in EMPTY_OPERATIONAL_TABLES:
                target_table = f"terminal_{slug(source_table)}"
                rebuild_table(cursor, source_table, target_table)
        conn.commit()
    print("Tabelas operacionais vazias recriadas com schema completo.")
    return 0


def ensure_catalog(cursor) -> None:
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS terminal_table_catalog(
            source_table text PRIMARY KEY,
            target_table text NOT NULL,
            classification text NOT NULL,
            source_row_count integer NOT NULL,
            materialized_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS terminal_column_catalog(
            source_table text NOT NULL,
            target_table text NOT NULL,
            source_column text NOT NULL,
            target_column text NOT NULL,
            PRIMARY KEY(source_table, source_column)
        )
        """
    )


def rebuild_table(cursor, source_table: str, target_table: str) -> None:
    columns = OPERATIONAL_TABLE_COLUMNS[source_table]
    cursor.execute(sql.SQL("DROP TABLE IF EXISTS {} CASCADE").format(sql.Identifier(target_table)))
    column_defs = [
        sql.SQL("{} text").format(sql.Identifier(slug(column)))
        for column in columns
    ]
    reserved_defs = [
        sql.SQL("source_table text NOT NULL"),
        sql.SQL("source_row_key text PRIMARY KEY"),
        sql.SQL("raw_payload jsonb NOT NULL"),
        sql.SQL("materialized_at timestamptz NOT NULL DEFAULT now()"),
    ]
    cursor.execute(
        sql.SQL("CREATE TABLE {} ({})").format(
            sql.Identifier(target_table),
            sql.SQL(", ").join([*reserved_defs, *column_defs]),
        )
    )
    cursor.execute(
        """
        INSERT INTO appsheet_cache_meta(table_name, synced_at, row_count, status, message)
        VALUES (%s, '', 0, 'ok', '')
        ON CONFLICT(table_name) DO UPDATE SET
            row_count = 0,
            status = 'ok',
            message = ''
        """
        ,
        (source_table,),
    )
    cursor.execute("DELETE FROM appsheet_cache_rows WHERE table_name = %s", (source_table,))
    cursor.execute(
        """
        INSERT INTO terminal_table_catalog(
            source_table, target_table, classification, source_row_count, materialized_at
        )
        VALUES (%s, %s, 'operacional_vazia', 0, now())
        ON CONFLICT(source_table) DO UPDATE SET
            target_table = excluded.target_table,
            classification = excluded.classification,
            source_row_count = 0,
            materialized_at = now()
        """
        ,
        (source_table, target_table),
    )
    cursor.execute("DELETE FROM terminal_column_catalog WHERE source_table = %s", (source_table,))
    cursor.executemany(
        """
        INSERT INTO terminal_column_catalog(
            source_table, target_table, source_column, target_column
        )
        VALUES (%s, %s, %s, %s)
        """
        ,
        [(source_table, target_table, column, slug(column)) for column in columns],
    )


if __name__ == "__main__":
    raise SystemExit(main())
