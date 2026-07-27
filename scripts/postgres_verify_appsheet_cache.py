"""Compara contagens do cache AppSheet entre SQLite local e PostgreSQL."""

from __future__ import annotations

import sqlite3

import psycopg

from postgres_common import PROJECT_ROOT, postgres_dsn


SQLITE_PATH = PROJECT_ROOT / "database" / "nfse_enterprise.db"


def main() -> int:
    sqlite_counts = read_sqlite_counts()
    postgres_counts = read_postgres_counts()

    all_tables = sorted(set(sqlite_counts) | set(postgres_counts))
    mismatches = [
        table_name
        for table_name in all_tables
        if sqlite_counts.get(table_name, 0) != postgres_counts.get(table_name, 0)
    ]

    print(f"Tabelas SQLite: {len(sqlite_counts)}")
    print(f"Tabelas PostgreSQL: {len(postgres_counts)}")
    print(f"Linhas SQLite: {sum(sqlite_counts.values())}")
    print(f"Linhas PostgreSQL: {sum(postgres_counts.values())}")

    if mismatches:
        print("Divergencias encontradas:")
        for table_name in mismatches[:50]:
            print(
                f"- {table_name}: "
                f"sqlite={sqlite_counts.get(table_name, 0)}, "
                f"postgres={postgres_counts.get(table_name, 0)}"
            )
        return 1

    print("Verificacao OK: contagens por tabela iguais.")
    return 0


def read_sqlite_counts() -> dict[str, int]:
    with sqlite3.connect(SQLITE_PATH) as conn:
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            """
            SELECT table_name, COUNT(*) AS total
            FROM appsheet_cache_rows
            GROUP BY table_name
            ORDER BY table_name
            """
        ).fetchall()
    return {row["table_name"]: int(row["total"]) for row in rows}


def read_postgres_counts() -> dict[str, int]:
    with psycopg.connect(postgres_dsn(), connect_timeout=20) as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT table_name, COUNT(*) AS total
                FROM appsheet_cache_rows
                GROUP BY table_name
                ORDER BY table_name
                """
            )
            rows = cursor.fetchall()
    return {str(table_name): int(total) for table_name, total in rows}


if __name__ == "__main__":
    raise SystemExit(main())
