"""Aplica a reducao/unificacao indicada em appsheet_cache_meta.xlsx.

O script trabalha no cache local SQLite por padrao. Ele cria backup, consolida
linhas nas tabelas alvo preservando todos os campos originais e move as tabelas
substituidas para arquivos de historico antes de remove-las do cache ativo.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sqlite3
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import openpyxl

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PLAN = Path.home() / "Downloads" / "appsheet_cache_meta.xlsx"
DEFAULT_SQLITE = PROJECT_ROOT / "database" / "nfse_enterprise.db"


@dataclass(frozen=True)
class PlanItem:
    source_table: str
    action: str
    tag: str
    target_table: str


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Unifica e arquiva tabelas AppSheet conforme planilha de reducao."
    )
    parser.add_argument("--plan", type=Path, default=DEFAULT_PLAN)
    parser.add_argument("--sqlite-path", type=Path, default=DEFAULT_SQLITE)
    parser.add_argument("--apply", action="store_true", help="Executa alteracoes.")
    parser.add_argument(
        "--postgres",
        action="store_true",
        help="Tambem aplica no PostgreSQL/Neon quando EXPEDIRE_POSTGRES_DSN existir.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    items = read_plan(args.plan)
    print(f"Acoes com unificacao/renomeacao: {len(items)}")
    for item in items:
        print(f"- {item.source_table} -> {item.target_table} ({item.action})")

    if not args.apply:
        print("Dry-run: nada foi alterado. Use --apply para executar.")
        return 0

    sqlite_result = apply_sqlite(args.sqlite_path, items, plan_path=args.plan)
    print_summary("SQLite", sqlite_result)

    if args.postgres:
        postgres_result = apply_postgres_if_configured(items, plan_path=args.plan)
        if postgres_result is not None:
            print_summary("PostgreSQL", postgres_result)
    return 0


def read_plan(path: Path) -> list[PlanItem]:
    if not path.exists():
        raise SystemExit(f"Planilha nao encontrada: {path}")
    workbook = openpyxl.load_workbook(path, data_only=True)
    sheet = workbook.active
    headers = [str(cell.value or "").strip() for cell in sheet[1]]
    index = {name: pos for pos, name in enumerate(headers)}
    required = {"table_name", "Ação a tomar", "Tag"}
    missing = required - set(index)
    if missing:
        raise SystemExit(f"Colunas ausentes na planilha: {', '.join(sorted(missing))}")

    items: list[PlanItem] = []
    for row in sheet.iter_rows(min_row=2, values_only=True):
        source = str(row[index["table_name"]] or "").strip()
        action = str(row[index["Ação a tomar"]] or "").strip()
        tag = str(row[index["Tag"]] or "").strip()
        if not source or not action:
            continue
        target = resolve_target(action)
        if source == target and "chamar de colaboradores" not in action.casefold():
            continue
        items.append(PlanItem(source, action, tag, target))
    return items


def resolve_target(action: str) -> str:
    text = action.strip().casefold()
    if "eventos de lote" in text or "enventos de lote" in text:
        return "Eventos do Lote"
    if "veiculos" in text or "veículos" in text:
        return "Veiculos"
    if "checklist operacional" in text:
        return "Checklist Entrada Operacional"
    if "checklist de veículo" in text or "checklist de veiculo" in text:
        return "Checklist Veiculo Operacional"
    if "agendamentos" in text:
        return "Agendamentos"
    if "notas fiscais transporte" in text:
        return "Notas Fiscais Transporte"
    if "base de lotes" in text:
        return "Lotes Operacionais"
    if "somente janelas" in text:
        return "Janelas"
    if "endereços" in text or "enderecos" in text:
        return "Enderecos"
    if "colaboradores" in text or "user" in text:
        return "Colaboradores"
    if "registros de transportes" in text:
        return "Fotos Transporte"
    raise SystemExit(f"Acao sem alvo conhecido: {action}")


def apply_sqlite(
    db_path: Path,
    items: list[PlanItem],
    *,
    plan_path: Path,
) -> dict[str, Any]:
    if not db_path.exists():
        raise SystemExit(f"SQLite nao encontrado: {db_path}")
    timestamp = now_stamp()
    backup_path = db_path.with_name(f"{db_path.stem}_before_appsheet_reduction_{timestamp}{db_path.suffix}")
    shutil.copy2(db_path, backup_path)

    conn = sqlite3.connect(db_path, timeout=60)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA busy_timeout=60000")
        ensure_sqlite_archive(conn)
        result = apply_items(
            conn,
            items,
            plan_source=str(plan_path),
            style="sqlite",
        )
        conn.execute("ANALYZE")
        conn.execute("PRAGMA optimize")
        conn.commit()
    finally:
        conn.close()
    result["backup"] = str(backup_path)
    return result


def ensure_sqlite_archive(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS appsheet_cache_rows_archive(
            archived_at text NOT NULL,
            plan_source text NOT NULL,
            target_table text NOT NULL,
            table_name text NOT NULL,
            row_key text NOT NULL,
            payload text NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS appsheet_cache_meta_archive(
            archived_at text NOT NULL,
            plan_source text NOT NULL,
            target_table text NOT NULL,
            table_name text NOT NULL,
            synced_at text,
            row_count integer,
            status text,
            message text
        )
        """
    )


def apply_items(
    conn: sqlite3.Connection,
    items: list[PlanItem],
    *,
    plan_source: str,
    style: str,
) -> dict[str, Any]:
    archived_tables = 0
    archived_rows = 0
    target_counts: dict[str, int] = {}
    warnings: list[str] = []
    grouped: dict[str, list[PlanItem]] = {}
    for item in items:
        grouped.setdefault(item.target_table, []).append(item)

    for target_table, group in grouped.items():
        source_tables = [item.source_table for item in group if item.source_table != target_table]
        existing = read_table_rows(conn, target_table, style=style)
        merged: list[tuple[str, dict[str, Any]]] = []
        for row_key, payload in existing:
            if payload.get("_PlanoReducao") == "appsheet_cache_meta":
                continue
            merged.append((row_key, payload))

        for source_table in source_tables:
            source_rows = read_table_rows(conn, source_table, style=style)
            if not source_rows:
                warnings.append(f"{source_table}: sem linhas para unificar.")
            for row_key, payload in source_rows:
                enriched = dict(payload)
                enriched.setdefault("_OrigemTabela", source_table)
                enriched.setdefault("_OrigemRowKey", row_key)
                enriched["_PlanoReducao"] = "appsheet_cache_meta"
                merged.append((f"{source_table}:{row_key}", enriched))
            archived_rows += archive_source(
                conn,
                source_table,
                target_table,
                plan_source=plan_source,
                style=style,
            )
            delete_source(conn, source_table, style=style)
            archived_tables += 1

        replace_target(conn, target_table, merged, style=style)
        target_counts[target_table] = count_rows(conn, target_table, style=style)

    return {
        "archived_tables": archived_tables,
        "archived_rows": archived_rows,
        "target_counts": target_counts,
        "warnings": warnings,
    }


def read_table_rows(conn, table_name: str, *, style: str) -> list[tuple[str, dict[str, Any]]]:
    placeholder = "%s" if style == "postgres" else "?"
    rows = conn.execute(
        f"SELECT row_key, payload FROM appsheet_cache_rows WHERE table_name = {placeholder} ORDER BY row_key",
        (table_name,),
    ).fetchall()
    result: list[tuple[str, dict[str, Any]]] = []
    for row in rows:
        payload = row["payload"]
        if isinstance(payload, str):
            payload = json.loads(payload)
        if isinstance(payload, dict):
            result.append((str(row["row_key"]), payload))
    return result


def archive_source(
    conn,
    source_table: str,
    target_table: str,
    *,
    plan_source: str,
    style: str,
) -> int:
    archived_at = datetime.now(UTC).astimezone().isoformat(timespec="seconds")
    placeholder = "%s" if style == "postgres" else "?"
    rows = conn.execute(
        f"SELECT row_key, payload FROM appsheet_cache_rows WHERE table_name = {placeholder}",
        (source_table,),
    ).fetchall()
    meta = conn.execute(
        f"""
        SELECT table_name, synced_at, row_count, status, message
        FROM appsheet_cache_meta
        WHERE table_name = {placeholder}
        """,
        (source_table,),
    ).fetchone()
    if rows:
        conn.executemany(
            """
            INSERT INTO appsheet_cache_rows_archive(
                archived_at, plan_source, target_table, table_name, row_key, payload
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """
            if style == "sqlite"
            else """
            INSERT INTO appsheet_cache_rows_archive(
                archived_at, plan_source, target_table, table_name, row_key, payload
            )
            VALUES (%s, %s, %s, %s, %s, %s::jsonb)
            """,
            [
                (
                    archived_at,
                    plan_source,
                    target_table,
                    source_table,
                    row["row_key"],
                    row["payload"] if isinstance(row["payload"], str) else json.dumps(row["payload"], ensure_ascii=False),
                )
                for row in rows
            ],
        )
    if meta:
        conn.execute(
            """
            INSERT INTO appsheet_cache_meta_archive(
                archived_at, plan_source, target_table, table_name, synced_at, row_count, status, message
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """
            if style == "sqlite"
            else """
            INSERT INTO appsheet_cache_meta_archive(
                archived_at, plan_source, target_table, table_name, synced_at, row_count, status, message
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                archived_at,
                plan_source,
                target_table,
                source_table,
                meta["synced_at"],
                meta["row_count"],
                meta["status"],
                meta["message"],
            ),
        )
    return len(rows)


def delete_source(conn, source_table: str, *, style: str) -> None:
    placeholder = "%s" if style == "postgres" else "?"
    conn.execute(f"DELETE FROM appsheet_cache_rows WHERE table_name = {placeholder}", (source_table,))
    conn.execute(f"DELETE FROM appsheet_cache_meta WHERE table_name = {placeholder}", (source_table,))


def replace_target(
    conn,
    target_table: str,
    rows: list[tuple[str, dict[str, Any]]],
    *,
    style: str,
) -> None:
    placeholder = "%s" if style == "postgres" else "?"
    conn.execute(f"DELETE FROM appsheet_cache_rows WHERE table_name = {placeholder}", (target_table,))
    seen: dict[str, int] = {}
    batch = []
    for index, (row_key, payload) in enumerate(rows):
        key = row_key or f"idx:{index}"
        repeat = seen.get(key, 0)
        seen[key] = repeat + 1
        if repeat:
            key = f"{key}#{repeat + 1}"
        payload_text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        batch.append((target_table, key, payload_text))
    if batch:
        conn.executemany(
            """
            INSERT INTO appsheet_cache_rows(table_name, row_key, payload)
            VALUES (?, ?, ?)
            """
            if style == "sqlite"
            else """
            INSERT INTO appsheet_cache_rows(table_name, row_key, payload)
            VALUES (%s, %s, %s::jsonb)
            """,
            batch,
        )
    synced_at = datetime.now(UTC).astimezone().isoformat(timespec="seconds")
    conn.execute(
        """
        INSERT INTO appsheet_cache_meta(table_name, synced_at, row_count, status, message)
        VALUES (?, ?, ?, 'ok', '')
        ON CONFLICT(table_name) DO UPDATE SET
            synced_at = excluded.synced_at,
            row_count = excluded.row_count,
            status = excluded.status,
            message = excluded.message
        """
        if style == "sqlite"
        else """
        INSERT INTO appsheet_cache_meta(table_name, synced_at, row_count, status, message)
        VALUES (%s, %s, %s, 'ok', '')
        ON CONFLICT(table_name) DO UPDATE SET
            synced_at = excluded.synced_at,
            row_count = excluded.row_count,
            status = excluded.status,
            message = excluded.message
        """,
        (target_table, synced_at, len(batch)),
    )


def count_rows(conn, table_name: str, *, style: str) -> int:
    placeholder = "%s" if style == "postgres" else "?"
    row = conn.execute(
        f"SELECT COUNT(*) AS total FROM appsheet_cache_rows WHERE table_name = {placeholder}",
        (table_name,),
    ).fetchone()
    return int(row["total"] if row else 0)


def apply_postgres_if_configured(
    items: list[PlanItem],
    *,
    plan_path: Path,
) -> dict[str, Any] | None:
    sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
    from postgres_common import postgres_dsn

    try:
        dsn = postgres_dsn()
    except SystemExit as exc:
        print(str(exc))
        return None

    import psycopg
    from psycopg.rows import dict_row

    with psycopg.connect(dsn, connect_timeout=20, row_factory=dict_row) as conn:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS appsheet_cache_rows_archive(
                    archived_at timestamptz NOT NULL DEFAULT now(),
                    plan_source text NOT NULL,
                    target_table text NOT NULL,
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
                    plan_source text NOT NULL,
                    target_table text NOT NULL,
                    table_name text NOT NULL,
                    synced_at text,
                    row_count integer,
                    status text,
                    message text
                )
                """
            )
            result = apply_items(
                cursor,
                items,
                plan_source=str(plan_path),
                style="postgres",
            )
        conn.commit()
    return result


def print_summary(label: str, result: dict[str, Any]) -> None:
    print(f"{label}: tabelas arquivadas/removidas: {result['archived_tables']}")
    print(f"{label}: linhas arquivadas: {result['archived_rows']}")
    if result.get("backup"):
        print(f"{label}: backup: {result['backup']}")
    print(f"{label}: contagens alvo")
    for table_name, total in sorted(result["target_counts"].items()):
        print(f"- {table_name}: {total}")
    for warning in result.get("warnings") or []:
        print(f"Aviso: {warning}")


def now_stamp() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


if __name__ == "__main__":
    raise SystemExit(main())
