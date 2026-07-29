"""Garante no Neon shells para tabelas ativas reais ausentes do catalogo.

Nao recria tabelas virtuais (derivadas em runtime). Usa colunas do manifesto.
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

from app.services.appsheet.appsheet_manifest import get_manifest  # noqa: E402
from app.services.appsheet.data_policy import (  # noqa: E402
    CADASTRO_TABLES,
    is_active_terminal_table,
)
from app.services.appsheet.terminal_service import VIRTUAL_TABLES  # noqa: E402

from postgres_common import postgres_dsn  # noqa: E402

# Galeria / placeholders sem persistencia propria.
SKIP_TABLES = frozenset({"Cadastros"}) | frozenset(VIRTUAL_TABLES)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Garante tabelas ativas reais no Neon a partir do manifesto."
    )
    parser.add_argument(
        "--only-missing",
        action="store_true",
        default=True,
        help="So cria o que ainda nao esta no terminal_table_catalog (padrao).",
    )
    parser.add_argument(
        "--all-active",
        action="store_true",
        help="Atualiza catalogo/meta de todas as tabelas ativas reais.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    get_manifest.cache_clear()
    manifest = get_manifest()

    with psycopg.connect(postgres_dsn(), connect_timeout=20) as conn:
        with conn.cursor() as cursor:
            ensure_base_tables(cursor)
            existing = load_catalog_sources(cursor)
            created = []
            refreshed = []
            for table_name, table in sorted(manifest.tables.items()):
                if table_name in SKIP_TABLES:
                    continue
                if not is_active_terminal_table(table_name):
                    continue
                columns = tuple(column.name for column in table.columns)
                if not columns:
                    continue
                missing = table_name not in existing
                if missing or args.all_active:
                    ensure_table(
                        cursor,
                        table_name,
                        f"terminal_{slugify(table_name)}",
                        columns,
                        "cadastro" if table_name in CADASTRO_TABLES else "operacional_neon",
                    )
                    if missing:
                        created.append(table_name)
                    else:
                        refreshed.append(table_name)
        conn.commit()

    print(f"Criadas: {len(created)}")
    for name in created:
        print(f"  + {name}")
    if args.all_active:
        print(f"Atualizadas: {len(refreshed)}")
        for name in refreshed:
            print(f"  ~ {name}")
    return 0


def load_catalog_sources(cursor) -> set[str]:
    cursor.execute("SELECT source_table FROM terminal_table_catalog")
    return {row[0] for row in cursor.fetchall()}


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
        "CREATE INDEX IF NOT EXISTS idx_appsheet_cache_rows_table "
        "ON appsheet_cache_rows(table_name)"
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


def ensure_table(
    cursor,
    source_table: str,
    target_table: str,
    columns: tuple[str, ...],
    classification: str,
) -> None:
    # Dedup slug columns (Descrição/Descricao etc.)
    seen: set[str] = set()
    unique_columns: list[str] = []
    for column in columns:
        slug = slugify(column)
        if slug in seen:
            continue
        seen.add(slug)
        unique_columns.append(column)
    columns = tuple(unique_columns)

    reserved_defs = [
        sql.SQL("source_table text NOT NULL"),
        sql.SQL("source_row_key text PRIMARY KEY"),
        sql.SQL("raw_payload jsonb NOT NULL"),
        sql.SQL("materialized_at timestamptz NOT NULL DEFAULT now()"),
    ]
    column_defs = [
        sql.SQL("{} text").format(sql.Identifier(slugify(column))) for column in columns
    ]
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
        (source_table, target_table, classification, source_table),
    )
    cursor.execute(
        "DELETE FROM terminal_column_catalog WHERE source_table = %s",
        (source_table,),
    )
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
