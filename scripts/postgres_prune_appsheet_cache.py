"""Arquiva e remove do Neon tabelas AppSheet fora da politica ativa do Expedire.

Por seguranca, roda em modo dry-run por padrao. Use --apply para executar.
"""

from __future__ import annotations

import argparse
import sys

import psycopg

from postgres_common import PROJECT_ROOT, postgres_dsn

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.services.appsheet.data_policy import ACTIVE_TERMINAL_TABLES


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Limpa tabelas legado do cache Neon.")
    parser.add_argument("--apply", action="store_true", help="Executa a limpeza.")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    with psycopg.connect(postgres_dsn(), connect_timeout=20) as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT table_name, COUNT(*) AS total
                FROM appsheet_cache_rows
                WHERE NOT (table_name = ANY(%s))
                GROUP BY table_name
                ORDER BY total DESC, table_name
                """,
                (sorted(ACTIVE_TERMINAL_TABLES),),
            )
            candidates = cursor.fetchall()
            total_rows = sum(int(total) for _, total in candidates)
            print(f"Tabelas candidatas a limpeza: {len(candidates)}")
            print(f"Linhas candidatas a limpeza: {total_rows}")
            for table_name, total in candidates:
                print(f"- {table_name}: {total}")
            if not args.apply:
                print("Dry-run: nada foi alterado. Rode com --apply para limpar.")
                return 0
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS appsheet_cache_rows_archive(
                    archived_at timestamptz NOT NULL DEFAULT now(),
                    table_name text NOT NULL,
                    row_key text NOT NULL,
                    payload jsonb NOT NULL
                )
                """
            )
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS appsheet_cache_meta_archive(
                    archived_at timestamptz NOT NULL DEFAULT now(),
                    table_name text NOT NULL,
                    synced_at text,
                    row_count integer,
                    status text,
                    message text
                )
                """
            )
            cursor.execute(
                """
                INSERT INTO appsheet_cache_rows_archive(table_name, row_key, payload)
                SELECT table_name, row_key, payload
                FROM appsheet_cache_rows
                WHERE NOT (table_name = ANY(%s))
                """,
                (sorted(ACTIVE_TERMINAL_TABLES),),
            )
            cursor.execute(
                """
                INSERT INTO appsheet_cache_meta_archive(
                    table_name, synced_at, row_count, status, message
                )
                SELECT table_name, synced_at, row_count, status, message
                FROM appsheet_cache_meta
                WHERE NOT (table_name = ANY(%s))
                """,
                (sorted(ACTIVE_TERMINAL_TABLES),),
            )
            cursor.execute(
                """
                DELETE FROM appsheet_cache_rows
                WHERE NOT (table_name = ANY(%s))
                """,
                (sorted(ACTIVE_TERMINAL_TABLES),),
            )
            cursor.execute(
                """
                DELETE FROM appsheet_cache_meta
                WHERE NOT (table_name = ANY(%s))
                """,
                (sorted(ACTIVE_TERMINAL_TABLES),),
            )
        conn.commit()
    print("Limpeza aplicada no Neon.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
