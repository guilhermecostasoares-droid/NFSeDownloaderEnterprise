"""Cria tabelas relacionais reais no Neon a partir do cache AppSheet JSONB.

As tabelas criadas usam o prefixo `terminal_` no schema public, uma por tabela
ativa do Expedire. O cache original `appsheet_cache_*` permanece intacto.
"""

from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from dataclasses import dataclass
from typing import Any

import psycopg
from psycopg import sql

from postgres_common import PROJECT_ROOT, postgres_dsn

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.services.appsheet.data_policy import ACTIVE_TERMINAL_TABLES, classify_terminal_table

RESERVED_COLUMNS = {
    "company_id",
    "branch_id",
    "source_table",
    "source_row_key",
    "raw_payload",
    "materialized_at",
}


@dataclass(frozen=True)
class TablePlan:
    source_table: str
    target_table: str
    columns: tuple[tuple[str, str], ...]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Materializa appsheet_cache_rows em tabelas terminal_*."
    )
    parser.add_argument(
        "--drop",
        action="store_true",
        help="Remove e recria as tabelas terminal_* antes de popular.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    with psycopg.connect(postgres_dsn(), connect_timeout=20) as conn:
        plans = build_plans(conn)
        create_metadata_tables(conn)
        if args.drop:
            drop_terminal_tables(conn, plans)
        for plan in plans:
            materialize_table(conn, plan)
            print(f"{plan.target_table}: {len(plan.columns)} colunas")
        refresh_table_catalog(conn, plans)
        conn.commit()
    print(f"Tabelas reais criadas/atualizadas: {len(plans)}")
    return 0


def build_plans(conn: psycopg.Connection[Any]) -> list[TablePlan]:
    with conn.cursor() as cursor:
        cursor.execute(
            """
            SELECT DISTINCT table_name
            FROM appsheet_cache_rows
            WHERE table_name = ANY(%s)
            ORDER BY table_name
            """,
            (sorted(ACTIVE_TERMINAL_TABLES),),
        )
        source_tables = [row[0] for row in cursor.fetchall()]

    used_target_tables: set[str] = set()
    plans: list[TablePlan] = []
    for source_table in source_tables:
        target_table = unique_name(f"terminal_{slugify(source_table)}", used_target_tables)
        used_target_tables.add(target_table)
        columns = read_columns(conn, source_table)
        plans.append(TablePlan(source_table, target_table, tuple(columns)))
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


def drop_terminal_tables(conn: psycopg.Connection[Any], plans: list[TablePlan]) -> None:
    with conn.cursor() as cursor:
        for plan in plans:
            cursor.execute(
                sql.SQL("DROP TABLE IF EXISTS {}").format(sql.Identifier(plan.target_table))
            )


def materialize_table(conn: psycopg.Connection[Any], plan: TablePlan) -> None:
    with conn.cursor() as cursor:
        column_defs = [
            sql.SQL("{} text").format(sql.Identifier(column_name))
            for _, column_name in plan.columns
        ]
        cursor.execute(
            sql.SQL(
                """
                CREATE TABLE IF NOT EXISTS {} (
                    company_id text NOT NULL DEFAULT 'tsgjml',
                    branch_id text NOT NULL DEFAULT 'tsgjml-matriz',
                    source_table text NOT NULL,
                    source_row_key text NOT NULL,
                    raw_payload jsonb NOT NULL,
                    materialized_at timestamptz NOT NULL DEFAULT now(),
                    PRIMARY KEY(company_id, branch_id, source_row_key)
                    {}
                )
                """
            ).format(
                sql.Identifier(plan.target_table),
                sql.SQL(", ").join([sql.SQL(""), *column_defs])
                if column_defs
                else sql.SQL(""),
            )
        )
        ensure_columns(cursor, plan)
        cursor.execute(sql.SQL("TRUNCATE {}").format(sql.Identifier(plan.target_table)))
        insert_materialized_rows(cursor, plan)
        create_indexes(cursor, plan)


def ensure_columns(cursor: psycopg.Cursor[Any], plan: TablePlan) -> None:
    for _, column_name in plan.columns:
        cursor.execute(
            sql.SQL("ALTER TABLE {} ADD COLUMN IF NOT EXISTS {} text").format(
                sql.Identifier(plan.target_table),
                sql.Identifier(column_name),
            )
        )


def insert_materialized_rows(cursor: psycopg.Cursor[Any], plan: TablePlan) -> None:
    target_columns = [
        sql.Identifier("company_id"),
        sql.Identifier("branch_id"),
        sql.Identifier("source_table"),
        sql.Identifier("source_row_key"),
        sql.Identifier("raw_payload"),
        *[sql.Identifier(column_name) for _, column_name in plan.columns],
    ]
    select_values = [
        sql.Identifier("company_id"),
        sql.Identifier("branch_id"),
        sql.Literal(plan.source_table),
        sql.Identifier("row_key"),
        sql.Identifier("payload"),
        *[
            sql.SQL("payload ->> {}").format(sql.Literal(source_key))
            for source_key, _ in plan.columns
        ],
    ]
    cursor.execute(
        sql.SQL("INSERT INTO {} ({}) SELECT {} FROM appsheet_cache_rows WHERE table_name = {}").format(
            sql.Identifier(plan.target_table),
            sql.SQL(", ").join(target_columns),
            sql.SQL(", ").join(select_values),
            sql.Literal(plan.source_table),
        )
    )


def create_indexes(cursor: psycopg.Cursor[Any], plan: TablePlan) -> None:
    cursor.execute(
        sql.SQL("CREATE INDEX IF NOT EXISTS {} ON {} USING gin(raw_payload)").format(
            sql.Identifier(f"idx_{plan.target_table}_raw_payload"),
            sql.Identifier(plan.target_table),
        )
    )
    for candidate in ("status", "cpf", "cnpj", "numero", "transporteid", "lote"):
        if any(column_name == candidate for _, column_name in plan.columns):
            cursor.execute(
                sql.SQL("CREATE INDEX IF NOT EXISTS {} ON {} ({})").format(
                    sql.Identifier(f"idx_{plan.target_table}_{candidate}"),
                    sql.Identifier(plan.target_table),
                    sql.Identifier(candidate),
                )
            )


def refresh_table_catalog(conn: psycopg.Connection[Any], plans: list[TablePlan]) -> None:
    with conn.cursor() as cursor:
        cursor.execute("TRUNCATE terminal_table_catalog, terminal_column_catalog")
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
                VALUES (%s, %s, %s, %s)
                """,
                (
                    plan.source_table,
                    plan.target_table,
                    classify_terminal_table(plan.source_table),
                    source_row_count,
                ),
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
    raise SystemExit(main())
