"""Verifica tabelas relacionais terminal_* contra o cache AppSheet."""

from __future__ import annotations

import psycopg
from psycopg import sql

from postgres_common import postgres_dsn


def main() -> int:
    mismatches = []
    with psycopg.connect(postgres_dsn(), connect_timeout=20) as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT source_table, target_table, source_row_count
                FROM terminal_table_catalog
                ORDER BY source_table
                """
            )
            catalog = cursor.fetchall()
            for source_table, target_table, source_row_count in catalog:
                cursor.execute(
                    sql.SQL("SELECT COUNT(*) FROM {}").format(sql.Identifier(target_table))
                )
                target_count = int(cursor.fetchone()[0])
                if target_count != int(source_row_count):
                    mismatches.append((source_table, target_table, source_row_count, target_count))
            cursor.execute("SELECT COUNT(*) FROM terminal_table_catalog")
            table_count = int(cursor.fetchone()[0])
            cursor.execute("SELECT SUM(source_row_count) FROM terminal_table_catalog")
            row_count = int(cursor.fetchone()[0] or 0)

    print(f"Tabelas terminal_*: {table_count}")
    print(f"Linhas materializadas: {row_count}")
    if mismatches:
        print("Divergencias:")
        for item in mismatches:
            print(item)
        return 1
    print("Verificacao OK: terminal_* bate com o cache.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
