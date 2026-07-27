"""Mantem no Neon somente as tabelas AppSheet marcadas como Cadastros.

Esta rotina e intencionalmente destrutiva: remove dados de cache, arquivos,
catalogos e tabelas materializadas que nao pertencem ao conjunto cadastral
definido na planilha appsheet_cache_meta.xlsx.
"""

from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import openpyxl
import psycopg
from psycopg import sql

from postgres_common import PROJECT_ROOT, postgres_dsn

DEFAULT_PLAN = Path.home() / "Downloads" / "appsheet_cache_meta.xlsx"
RESERVED_COLUMNS = {"source_table", "source_row_key", "raw_payload", "materialized_at"}


@dataclass(frozen=True)
class TablePlan:
    source_table: str
    target_table: str
    columns: tuple[tuple[str, str], ...]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Limpa o Neon e preserva somente tabelas com tag Cadastros."
    )
    parser.add_argument("--plan", type=Path, default=DEFAULT_PLAN)
    parser.add_argument("--apply", action="store_true", help="Executa alteracoes.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    keep_tables = read_cadastro_tables(args.plan)
    print(f"Tabelas cadastrais preservadas: {len(keep_tables)}")
    for table_name in keep_tables:
        print(f"- {table_name}")
    if not args.apply:
        print("Dry-run: nada foi alterado. Use --apply para executar.")
        return 0

    with psycopg.connect(postgres_dsn(), connect_timeout=20) as conn:
        ensure_base_schema(conn)
        before = inventory(conn)
        drop_materialized_tables(conn)
        truncate_non_source_tables(conn)
        delete_non_cadastro_cache(conn, keep_tables)
        plans = build_plans(conn, keep_tables)
        create_metadata_tables(conn)
        for plan in plans:
            materialize_table(conn, plan)
        refresh_catalog(conn, plans)
        after = inventory(conn)
        conn.commit()

    print("Antes:")
    print_inventory(before)
    print("Depois:")
    print_inventory(after)
    print(f"Tabelas materializadas cadastrais: {len(plans)}")
    for plan in plans:
        print(f"- {plan.source_table} -> {plan.target_table}")
    return 0


def read_cadastro_tables(path: Path) -> tuple[str, ...]:
    if not path.exists():
        raise SystemExit(f"Planilha nao encontrada: {path}")
    workbook = openpyxl.load_workbook(path, data_only=True)
    sheet = workbook.active
    headers = [str(cell.value or "").strip() for cell in sheet[1]]
    index = {name: pos for pos, name in enumerate(headers)}
    if "table_name" not in index or "Tag" not in index:
        raise SystemExit("A planilha deve conter as colunas table_name e Tag.")
    result: list[str] = []
    for row in sheet.iter_rows(min_row=2, values_only=True):
        table_name = str(row[index["table_name"]] or "").strip()
        tag = str(row[index["Tag"]] or "").strip()
        if table_name and tag.casefold() == "cadastros":
            result.append(table_name)
    return tuple(dict.fromkeys(result))


def ensure_base_schema(conn: psycopg.Connection[Any]) -> None:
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


def inventory(conn: psycopg.Connection[Any]) -> dict[str, int]:
    with conn.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) FROM appsheet_cache_meta")
        meta_tables = int(cursor.fetchone()[0])
        cursor.execute("SELECT COUNT(DISTINCT table_name), COUNT(*) FROM appsheet_cache_rows")
        row_tables, rows = cursor.fetchone()
        cursor.execute(
            """
            SELECT COUNT(*)
            FROM information_schema.tables
            WHERE table_schema = 'public'
              AND table_name LIKE 'terminal_%'
              AND table_name NOT IN ('terminal_table_catalog', 'terminal_column_catalog')
            """
        )
        materialized = int(cursor.fetchone()[0])
    return {
        "meta_tables": meta_tables,
        "row_tables": int(row_tables or 0),
        "rows": int(rows or 0),
        "materialized": materialized,
    }


def print_inventory(values: dict[str, int]) -> None:
    print(
        f"- meta={values['meta_tables']} row_tables={values['row_tables']} "
        f"rows={values['rows']} terminal_tables={values['materialized']}"
    )


def drop_materialized_tables(conn: psycopg.Connection[Any]) -> None:
    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public'
              AND table_name LIKE 'terminal_%'
              AND table_name NOT IN ('terminal_table_catalog', 'terminal_column_catalog')
            ORDER BY table_name
            """
        )
        for (table_name,) in cursor.fetchall():
            cursor.execute(sql.SQL("DROP TABLE IF EXISTS {}").format(sql.Identifier(table_name)))


def truncate_non_source_tables(conn: psycopg.Connection[Any]) -> None:
    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'public'
              AND table_name NOT IN (
                  'appsheet_cache_rows',
                  'appsheet_cache_meta',
                  'terminal_table_catalog',
                  'terminal_column_catalog'
              )
            ORDER BY table_name
            """
        )
        for (table_name,) in cursor.fetchall():
            cursor.execute(sql.SQL("DROP TABLE IF EXISTS {} CASCADE").format(sql.Identifier(table_name)))
        cursor.execute("DROP TABLE IF EXISTS terminal_table_catalog, terminal_column_catalog")


def delete_non_cadastro_cache(conn: psycopg.Connection[Any], keep_tables: tuple[str, ...]) -> None:
    with conn.cursor() as cursor:
        cursor.execute(
            "DELETE FROM appsheet_cache_rows WHERE NOT (table_name = ANY(%s))",
            (list(keep_tables),),
        )
        cursor.execute(
            "DELETE FROM appsheet_cache_meta WHERE NOT (table_name = ANY(%s))",
            (list(keep_tables),),
        )
        cursor.execute(
            """
            UPDATE appsheet_cache_meta m
            SET row_count = c.total
            FROM (
                SELECT table_name, COUNT(*) AS total
                FROM appsheet_cache_rows
                GROUP BY table_name
            ) c
            WHERE m.table_name = c.table_name
            """
        )
        cursor.execute(
            """
            DELETE FROM appsheet_cache_meta m
            WHERE NOT EXISTS (
                SELECT 1 FROM appsheet_cache_rows r WHERE r.table_name = m.table_name
            )
            """
        )


def build_plans(
    conn: psycopg.Connection[Any],
    keep_tables: tuple[str, ...],
) -> list[TablePlan]:
    used_targets: set[str] = set()
    plans: list[TablePlan] = []
    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT DISTINCT table_name
            FROM appsheet_cache_rows
            WHERE table_name = ANY(%s)
            ORDER BY table_name
            """,
            (list(keep_tables),),
        )
        source_tables = [row[0] for row in cursor.fetchall()]

    for source_table in source_tables:
        target_table = unique_name(f"terminal_{slugify(source_table)}", used_targets)
        used_targets.add(target_table)
        plans.append(TablePlan(source_table, target_table, tuple(read_columns(conn, source_table))))
    return plans


def read_columns(conn: psycopg.Connection[Any], source_table: str) -> list[tuple[str, str]]:
    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT key, COUNT(*) AS usage_count
            FROM appsheet_cache_rows
            CROSS JOIN LATERAL jsonb_object_keys(payload) AS key
            WHERE table_name = %s
            GROUP BY key
            ORDER BY usage_count DESC, key
            """,
            (source_table,),
        )
        source_keys = [row[0] for row in cursor.fetchall()]
    used_columns = set(RESERVED_COLUMNS)
    columns: list[tuple[str, str]] = []
    for source_key in source_keys:
        column_name = unique_name(slugify(source_key), used_columns)
        used_columns.add(column_name)
        columns.append((source_key, column_name))
    return columns


def create_metadata_tables(conn: psycopg.Connection[Any]) -> None:
    with conn.cursor() as cursor:
        cursor.execute(
            """
            CREATE TABLE terminal_table_catalog(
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
            CREATE TABLE terminal_column_catalog(
                source_table text NOT NULL,
                target_table text NOT NULL,
                source_column text NOT NULL,
                target_column text NOT NULL,
                PRIMARY KEY(source_table, source_column)
            )
            """
        )


def materialize_table(conn: psycopg.Connection[Any], plan: TablePlan) -> None:
    with conn.cursor() as cursor:
        column_defs = [
            sql.SQL("{} text").format(sql.Identifier(column_name))
            for _, column_name in plan.columns
        ]
        reserved_defs = [
            sql.SQL("source_table text NOT NULL"),
            sql.SQL("source_row_key text PRIMARY KEY"),
            sql.SQL("raw_payload jsonb NOT NULL"),
            sql.SQL("materialized_at timestamptz NOT NULL DEFAULT now()"),
        ]
        cursor.execute(
            sql.SQL("CREATE TABLE {} ({})").format(
                sql.Identifier(plan.target_table),
                sql.SQL(", ").join([*reserved_defs, *column_defs]),
            )
        )
        target_columns = [
            sql.Identifier("source_table"),
            sql.Identifier("source_row_key"),
            sql.Identifier("raw_payload"),
            *[sql.Identifier(column_name) for _, column_name in plan.columns],
        ]
        select_values = [
            sql.Literal(plan.source_table),
            sql.Identifier("row_key"),
            sql.Identifier("payload"),
            *[
                sql.SQL("payload ->> {}").format(sql.Literal(source_key))
                for source_key, _ in plan.columns
            ],
        ]
        cursor.execute(
            sql.SQL(
                "INSERT INTO {} ({}) SELECT {} FROM appsheet_cache_rows WHERE table_name = {}"
            ).format(
                sql.Identifier(plan.target_table),
                sql.SQL(", ").join(target_columns),
                sql.SQL(", ").join(select_values),
                sql.Literal(plan.source_table),
            )
        )
        cursor.execute(
            sql.SQL("CREATE INDEX {} ON {} USING gin(raw_payload)").format(
                sql.Identifier(f"idx_{plan.target_table}_raw_payload"),
                sql.Identifier(plan.target_table),
            )
        )


def refresh_catalog(conn: psycopg.Connection[Any], plans: list[TablePlan]) -> None:
    with conn.cursor() as cursor:
        for plan in plans:
            cursor.execute(
                "SELECT COUNT(*) FROM appsheet_cache_rows WHERE table_name = %s",
                (plan.source_table,),
            )
            source_row_count = int(cursor.fetchone()[0])
            cursor.execute(
                """
                INSERT INTO terminal_table_catalog(
                    source_table, target_table, classification, source_row_count
                )
                VALUES (%s, %s, 'cadastro', %s)
                """,
                (plan.source_table, plan.target_table, source_row_count),
            )
            cursor.executemany(
                """
                INSERT INTO terminal_column_catalog(
                    source_table, target_table, source_column, target_column
                )
                VALUES (%s, %s, %s, %s)
                """,
                [
                    (plan.source_table, plan.target_table, source_key, column_name)
                    for source_key, column_name in plan.columns
                ],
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


def unique_name(base: str, used: set[str]) -> str:
    name = base
    suffix = 2
    while name in used:
        short = base[: 55 - len(str(suffix)) - 1]
        name = f"{short}_{suffix}"
        suffix += 1
    return name


if __name__ == "__main__":
    if str(PROJECT_ROOT) not in sys.path:
        sys.path.insert(0, str(PROJECT_ROOT))
    raise SystemExit(main())
