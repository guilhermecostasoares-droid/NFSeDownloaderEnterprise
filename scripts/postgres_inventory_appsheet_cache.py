"""Gera inventario do cache AppSheet no PostgreSQL/Neon."""

from __future__ import annotations

import csv
import sys
from pathlib import Path
from typing import Any

import psycopg

from postgres_common import PROJECT_ROOT, postgres_dsn

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.services.appsheet.appsheet_manifest import get_manifest
from app.services.appsheet.data_policy import ACTIVE_TERMINAL_TABLES, classify_terminal_table

OUTPUT_DIR = PROJECT_ROOT / "reports" / "postgres"
CSV_PATH = OUTPUT_DIR / "appsheet_cache_inventory.csv"
MD_PATH = OUTPUT_DIR / "appsheet_cache_inventory.md"


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    manifest = get_manifest()
    rows = read_inventory()
    for row in rows:
        table_name = str(row["table_name"])
        table = manifest.get_table(table_name)
        row["classification"] = classify_terminal_table(table_name)
        row["active"] = table_name in ACTIVE_TERMINAL_TABLES
        row["manifest_columns"] = len(table.columns) if table else 0
        row["manifest_known"] = table is not None

    write_csv(rows)
    write_markdown(rows)
    print(f"Inventario CSV: {CSV_PATH}")
    print(f"Resumo Markdown: {MD_PATH}")
    return 0


def read_inventory() -> list[dict[str, Any]]:
    with psycopg.connect(postgres_dsn(), connect_timeout=20) as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                WITH row_counts AS (
                    SELECT
                        table_name,
                        COUNT(*) AS row_count,
                        SUM(pg_column_size(payload)) AS payload_bytes
                    FROM appsheet_cache_rows
                    GROUP BY table_name
                ),
                keys AS (
                    SELECT table_name, COUNT(DISTINCT key) AS json_columns
                    FROM appsheet_cache_rows
                    CROSS JOIN LATERAL jsonb_object_keys(payload) AS key
                    GROUP BY table_name
                )
                SELECT
                    m.table_name,
                    COALESCE(r.row_count, 0) AS row_count,
                    COALESCE(m.synced_at, '') AS synced_at,
                    COALESCE(m.status, '') AS status,
                    COALESCE(m.message, '') AS message,
                    COALESCE(k.json_columns, 0) AS json_columns,
                    COALESCE(r.payload_bytes, 0) AS payload_bytes
                FROM appsheet_cache_meta m
                LEFT JOIN row_counts r ON r.table_name = m.table_name
                LEFT JOIN keys k ON k.table_name = m.table_name
                ORDER BY row_count DESC, m.table_name
                """
            )
            columns = [column.name for column in cursor.description]
            return [dict(zip(columns, values, strict=True)) for values in cursor.fetchall()]


def write_csv(rows: list[dict[str, Any]]) -> None:
    fieldnames = [
        "table_name",
        "classification",
        "active",
        "manifest_known",
        "row_count",
        "json_columns",
        "manifest_columns",
        "payload_mb",
        "synced_at",
        "status",
        "message",
    ]
    with CSV_PATH.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    **{name: row.get(name, "") for name in fieldnames},
                    "payload_mb": round(int(row.get("payload_bytes") or 0) / 1024 / 1024, 3),
                }
            )


def write_markdown(rows: list[dict[str, Any]]) -> None:
    active_rows = [row for row in rows if row["active"]]
    inactive_rows = [row for row in rows if not row["active"]]
    lines = [
        "# Inventario cache AppSheet Neon",
        "",
        f"- Tabelas totais: {len(rows)}",
        f"- Tabelas ativas: {len(active_rows)}",
        f"- Tabelas legado/desconsideradas: {len(inactive_rows)}",
        f"- Linhas totais: {sum(int(row['row_count']) for row in rows)}",
        f"- Linhas ativas: {sum(int(row['row_count']) for row in active_rows)}",
        "",
        "## Maiores tabelas",
        "",
        "| Tabela | Classe | Ativa | Linhas | Colunas JSON | MB aprox |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in rows[:30]:
        lines.append(
            "| {table_name} | {classification} | {active} | {row_count} | "
            "{json_columns} | {payload_mb:.3f} |".format(
                table_name=row["table_name"],
                classification=row["classification"],
                active="sim" if row["active"] else "nao",
                row_count=row["row_count"],
                json_columns=row["json_columns"],
                payload_mb=int(row.get("payload_bytes") or 0) / 1024 / 1024,
            )
        )
    lines.extend(["", "## Tabelas legado/desconsideradas", ""])
    for row in inactive_rows:
        lines.append(f"- {row['table_name']} ({row['row_count']} linhas)")
    MD_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
