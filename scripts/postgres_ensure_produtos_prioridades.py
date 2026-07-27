"""Garante no Neon as bases Produtos e Prioridades Materiais.

Cria:
- tabelas relacionais terminal_*
- catalogo terminal_*
- meta em appsheet_cache_meta (cache AppSheet vazio pronto para escrita)

Uso:
  python scripts/postgres_ensure_produtos_prioridades.py
  python scripts/postgres_ensure_produtos_prioridades.py --seed-from-lotes
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from datetime import UTC, datetime
from pathlib import Path

import psycopg
from psycopg import sql

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(PROJECT_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from postgres_common import postgres_dsn  # noqa: E402

CLASSIFICATION_PRODUTOS = "cadastro"
CLASSIFICATION_PRIORIDADES = "operacional_neon"

PRODUTOS_COLUMNS = (
    "Material",
    "Descrição",
    "Cliente",
    "Aço",
    "Bitola",
    "GV",
    "NQ",
)

PRIORIDADES_MATERIAIS_COLUMNS = (
    "Chave",
    "Programação",
    "Material",
    "Info1",
    "Status",
    "Status Execução",
    "Status Fiscal",
    "Cor Execução",
    "Color",
    "Data Prevista",
    "Quantidade Solicitada",
    "Quantidade em estoque",
    "Quantidade Separada",
    "Quantidade Atendida",
    "Quantidade Expedida",
)

TABLE_SPECS = (
    ("Produtos", PRODUTOS_COLUMNS, CLASSIFICATION_PRODUTOS),
    ("Prioridades Materiais", PRIORIDADES_MATERIAIS_COLUMNS, CLASSIFICATION_PRIORIDADES),
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Cria/atualiza Produtos e Prioridades Materiais no Neon."
    )
    parser.add_argument(
        "--drop",
        action="store_true",
        help="Remove e recria as tabelas terminal_* dessas bases.",
    )
    parser.add_argument(
        "--seed-from-lotes",
        action="store_true",
        help="Popula Produtos com materiais distintos de Lotes Operacionais (se vazia).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    with psycopg.connect(postgres_dsn(), connect_timeout=20) as conn:
        with conn.cursor() as cursor:
            ensure_base_tables(cursor)
            for source_table, columns, classification in TABLE_SPECS:
                target_table = f"terminal_{slugify(source_table)}"
                ensure_table(
                    cursor,
                    source_table,
                    target_table,
                    columns,
                    classification,
                    drop=args.drop,
                )
                print(f"OK {source_table} -> {target_table}")
            if args.seed_from_lotes:
                seeded = seed_produtos_from_lotes(cursor)
                print(f"Produtos semeados a partir de Lotes Operacionais: {seeded}")
                ensure_table(
                    cursor,
                    "Produtos",
                    f"terminal_{slugify('Produtos')}",
                    PRODUTOS_COLUMNS,
                    CLASSIFICATION_PRODUTOS,
                    drop=False,
                )
        conn.commit()
    print("Bases Produtos e Prioridades Materiais garantidas no Neon.")
    return 0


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
    *,
    drop: bool,
) -> None:
    if drop:
        cursor.execute(
            sql.SQL("DROP TABLE IF EXISTS {} CASCADE").format(sql.Identifier(target_table))
        )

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
        sql.SQL("CREATE INDEX IF NOT EXISTS {} ON {} USING gin(raw_payload)").format(
            sql.Identifier(f"idx_{target_table}_raw_payload"),
            sql.Identifier(target_table),
        )
    )
    for column in ("Material", "Chave", "Programação", "Cliente", "Status"):
        if column not in columns:
            continue
        normalized = slugify(column)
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


def seed_produtos_from_lotes(cursor) -> int:
    cursor.execute(
        "SELECT COUNT(*) FROM appsheet_cache_rows WHERE table_name = %s",
        ("Produtos",),
    )
    if int(cursor.fetchone()[0] or 0) > 0:
        return 0

    cursor.execute(
        """
        SELECT DISTINCT
            NULLIF(TRIM(payload->>'Material'), ''),
            NULLIF(
                TRIM(
                    COALESCE(
                        payload->>'Desc.Material',
                        payload->>'Descrição Material',
                        payload->>'Descricao Material',
                        payload->>'Descrição',
                        payload->>'Descricao',
                        ''
                    )
                ),
                ''
            ),
            NULLIF(TRIM(COALESCE(payload->>'Cliente', payload->>'Nome Cliente', '')), '')
        FROM appsheet_cache_rows
        WHERE table_name = %s
          AND COALESCE(TRIM(payload->>'Material'), '') <> ''
        """,
        ("Lotes Operacionais",),
    )
    rows = cursor.fetchall()
    if not rows:
        return 0

    now = datetime.now(UTC).isoformat(timespec="seconds")
    inserted = 0
    for material, descricao, cliente in rows:
        if not material:
            continue
        payload = {
            "Material": material,
            "Descrição": descricao or "",
            "Descricao": descricao or "",
            "Cliente": cliente or "",
            "Aço": "",
            "Bitola": "",
            "GV": "",
            "NQ": "",
            "CriadoEm": now,
        }
        cursor.execute(
            """
            INSERT INTO appsheet_cache_rows(table_name, row_key, payload)
            VALUES (%s, %s, %s::jsonb)
            ON CONFLICT(table_name, row_key) DO NOTHING
            """,
            ("Produtos", material, json.dumps(payload, ensure_ascii=False)),
        )
        inserted += cursor.rowcount
    return inserted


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
