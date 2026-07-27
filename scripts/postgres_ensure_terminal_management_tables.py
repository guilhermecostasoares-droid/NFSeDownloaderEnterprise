"""Garante no Neon as bases de governanca do terminal.

Cria as tabelas relacionais `terminal_*`, registra o catalogo e prepara o cache
AppSheet compatível usado pelo Expedire. As bases podem nascer vazias.
"""

from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from pathlib import Path

import psycopg
from psycopg import sql

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(PROJECT_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from app.services.equipment_governance_service import EQUIPMENT_TABLE_HEADERS  # noqa: E402

from postgres_common import postgres_dsn  # noqa: E402

CLASSIFICATION = "governanca_terminal"
LEGACY_MANAGEMENT_TABLES = ("Operadores",)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Cria/atualiza tabelas de gestao do terminal no Neon."
    )
    parser.add_argument(
        "--drop",
        action="store_true",
        help="Remove e recria as tabelas terminal_* de governanca.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    with psycopg.connect(postgres_dsn(), connect_timeout=20) as conn:
        with conn.cursor() as cursor:
            ensure_base_tables(cursor)
            drop_legacy_management_tables(cursor)
            for source_table, columns in EQUIPMENT_TABLE_HEADERS.items():
                target_table = f"terminal_{slugify(source_table)}"
                ensure_management_table(
                    cursor,
                    source_table,
                    target_table,
                    tuple(columns),
                    drop=args.drop,
                )
        conn.commit()
    print(f"Bases de gestao do terminal garantidas no Neon: {len(EQUIPMENT_TABLE_HEADERS)}")
    return 0


def drop_legacy_management_tables(cursor) -> None:
    for source_table in LEGACY_MANAGEMENT_TABLES:
        target_table = f"terminal_{slugify(source_table)}"
        cursor.execute(sql.SQL("DROP TABLE IF EXISTS {} CASCADE").format(sql.Identifier(target_table)))
        cursor.execute("DELETE FROM terminal_column_catalog WHERE source_table = %s", (source_table,))
        cursor.execute("DELETE FROM terminal_table_catalog WHERE source_table = %s", (source_table,))
        cursor.execute("DELETE FROM appsheet_cache_rows WHERE table_name = %s", (source_table,))
        cursor.execute("DELETE FROM appsheet_cache_meta WHERE table_name = %s", (source_table,))


def ensure_base_tables(cursor) -> None:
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
            PRIMARY KEY(table_name, row_key)
        )
        """
    )
    cursor.execute(
        "CREATE INDEX IF NOT EXISTS idx_appsheet_cache_rows_table ON appsheet_cache_rows(table_name)"
    )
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


def ensure_management_table(
    cursor,
    source_table: str,
    target_table: str,
    columns: tuple[str, ...],
    *,
    drop: bool,
) -> None:
    if drop:
        cursor.execute(sql.SQL("DROP TABLE IF EXISTS {} CASCADE").format(sql.Identifier(target_table)))

    reserved_defs = [
        sql.SQL("source_table text NOT NULL"),
        sql.SQL("source_row_key text PRIMARY KEY"),
        sql.SQL("raw_payload jsonb NOT NULL"),
        sql.SQL("materialized_at timestamptz NOT NULL DEFAULT now()"),
    ]
    column_defs = [sql.SQL("{} text").format(sql.Identifier(slugify(column))) for column in columns]
    cursor.execute(
        sql.SQL("CREATE TABLE IF NOT EXISTS {} ({})").format(
            sql.Identifier(target_table),
            sql.SQL(", ").join([*reserved_defs, *column_defs]),
        )
    )
    for column in columns:
        cursor.execute(
            sql.SQL("ALTER TABLE {} ADD COLUMN IF NOT EXISTS {} text").format(
                sql.Identifier(target_table),
                sql.Identifier(slugify(column)),
            )
        )
    cursor.execute(
        sql.SQL("CREATE INDEX IF NOT EXISTS {} ON {} USING gin(raw_payload)").format(
            sql.Identifier(f"idx_{target_table}_raw_payload"),
            sql.Identifier(target_table),
        )
    )
    for column in columns:
        normalized = slugify(column)
        if normalized.endswith("id") or normalized in {"codigo", "cpf", "status", "tipo"}:
            cursor.execute(
                sql.SQL("CREATE INDEX IF NOT EXISTS {} ON {} ({})").format(
                    sql.Identifier(f"idx_{target_table}_{normalized}"),
                    sql.Identifier(target_table),
                    sql.Identifier(normalized),
                )
            )
    cursor.execute(
        """
        INSERT INTO appsheet_cache_meta(table_name, synced_at, row_count, status, message)
        SELECT %s, '', COUNT(*), 'ok', ''
        FROM appsheet_cache_rows
        WHERE table_name = %s
        ON CONFLICT(table_name) DO UPDATE SET
            row_count = excluded.row_count,
            status = 'ok',
            message = ''
        """,
        (source_table, source_table),
    )
    cursor.execute(
        """
        INSERT INTO terminal_table_catalog(
            source_table, target_table, classification, source_row_count, materialized_at
        )
        SELECT %s, %s, %s, COUNT(*), now()
        FROM appsheet_cache_rows
        WHERE table_name = %s
        ON CONFLICT(source_table) DO UPDATE SET
            target_table = excluded.target_table,
            classification = excluded.classification,
            source_row_count = excluded.source_row_count,
            materialized_at = now()
        """,
        (source_table, target_table, CLASSIFICATION, source_table),
    )
    cursor.execute("DELETE FROM terminal_column_catalog WHERE source_table = %s", (source_table,))
    cursor.executemany(
        """
        INSERT INTO terminal_column_catalog(
            source_table, target_table, source_column, target_column
        )
        VALUES (%s, %s, %s, %s)
        """,
        [(source_table, target_table, column, slugify(column)) for column in columns],
    )
    materialize_cache_rows(cursor, source_table, target_table, columns)


def materialize_cache_rows(
    cursor,
    source_table: str,
    target_table: str,
    columns: tuple[str, ...],
) -> None:
    target_columns = [
        sql.Identifier("source_table"),
        sql.Identifier("source_row_key"),
        sql.Identifier("raw_payload"),
        *[sql.Identifier(slugify(column)) for column in columns],
    ]
    select_values = [
        sql.Literal(source_table),
        sql.Identifier("row_key"),
        sql.Identifier("payload"),
        *[sql.SQL("payload ->> {}").format(sql.Literal(column)) for column in columns],
    ]
    assignments = [
        sql.SQL("{} = EXCLUDED.{}").format(
            sql.Identifier("raw_payload"),
            sql.Identifier("raw_payload"),
        ),
        sql.SQL("{} = now()").format(sql.Identifier("materialized_at")),
        *[
            sql.SQL("{} = EXCLUDED.{}").format(
                sql.Identifier(slugify(column)),
                sql.Identifier(slugify(column)),
            )
            for column in columns
        ],
    ]
    cursor.execute(
        sql.SQL(
            "INSERT INTO {} ({}) SELECT {} FROM appsheet_cache_rows "
            "WHERE table_name = {} ON CONFLICT(source_row_key) DO UPDATE SET {}"
        ).format(
            sql.Identifier(target_table),
            sql.SQL(", ").join(target_columns),
            sql.SQL(", ").join(select_values),
            sql.Literal(source_table),
            sql.SQL(", ").join(assignments),
        )
    )


def slugify(value: str) -> str:
    normalized = unicodedata.normalize("NFKD", str(value))
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-zA-Z0-9]+", "_", ascii_text).strip("_").lower()
    if not text:
        text = "campo"
    if text[0].isdigit():
        text = f"c_{text}"
    return text[:55]


if __name__ == "__main__":
    raise SystemExit(main())
