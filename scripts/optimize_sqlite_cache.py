"""Limpa e otimiza o cache SQLite usado pelo backend Terminal."""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATABASE_PATH = PROJECT_ROOT / "database" / "nfse_enterprise.db"
DROP_PAYLOAD_FIELDS = {"Refresh", "Changes"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Remove metadados/colunas tecnicas inutilizadas e compacta o SQLite."
    )
    parser.add_argument(
        "--no-backup",
        action="store_true",
        help="Nao cria copia de seguranca antes da limpeza.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Mostra o que seria limpo sem alterar o banco.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not DATABASE_PATH.exists():
        raise SystemExit(f"Banco nao encontrado: {DATABASE_PATH}")

    backup_path = None
    if not args.no_backup and not args.dry_run:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = DATABASE_PATH.with_name(
            f"{DATABASE_PATH.stem}_before_cache_optimize_{timestamp}{DATABASE_PATH.suffix}"
        )
        shutil.copy2(DATABASE_PATH, backup_path)

    before_size = DATABASE_PATH.stat().st_size
    conn = sqlite3.connect(DATABASE_PATH, timeout=60)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA busy_timeout=60000")
        stale_tables = [
            row["table_name"]
            for row in conn.execute(
                """
                SELECT table_name
                FROM appsheet_cache_meta
                WHERE status != 'ok'
                  AND COALESCE(row_count, 0) = 0
                ORDER BY table_name
                """
            )
        ]
        pruned_rows, removed_fields = prune_payload_fields(conn, dry_run=args.dry_run)

        if not args.dry_run:
            for table_name in stale_tables:
                conn.execute(
                    "DELETE FROM appsheet_cache_rows WHERE table_name = ?",
                    (table_name,),
                )
                conn.execute(
                    "DELETE FROM appsheet_cache_meta WHERE table_name = ?",
                    (table_name,),
                )
            conn.commit()
            conn.execute("ANALYZE")
            conn.execute("PRAGMA optimize")
            conn.execute("VACUUM")
        after_size = DATABASE_PATH.stat().st_size
    finally:
        conn.close()

    print(f"Banco: {DATABASE_PATH}")
    print(f"Backup: {backup_path if backup_path else '(nao criado)'}")
    print(f"Tabelas de erro zeradas removidas: {len(stale_tables)}")
    for table_name in stale_tables:
        print(f"- {table_name}")
    print(f"Linhas JSON podadas: {pruned_rows}")
    print(f"Campos JSON removidos: {removed_fields}")
    print(f"Tamanho antes: {before_size / 1024 / 1024:.2f} MB")
    print(f"Tamanho depois: {after_size / 1024 / 1024:.2f} MB")
    return 0


def prune_payload_fields(conn: sqlite3.Connection, *, dry_run: bool) -> tuple[int, int]:
    changed_rows = 0
    removed_fields = 0
    rows = conn.execute(
        """
        SELECT table_name, row_key, payload
        FROM appsheet_cache_rows
        ORDER BY table_name, row_key
        """
    ).fetchall()
    for row in rows:
        try:
            payload = json.loads(row["payload"])
        except json.JSONDecodeError:
            continue
        if not isinstance(payload, dict):
            continue
        updated = dict(payload)
        removed_here = 0
        for field in DROP_PAYLOAD_FIELDS:
            if field in updated:
                del updated[field]
                removed_here += 1
        if not removed_here:
            continue
        changed_rows += 1
        removed_fields += removed_here
        if dry_run:
            continue
        conn.execute(
            """
            UPDATE appsheet_cache_rows
            SET payload = ?
            WHERE table_name = ? AND row_key = ?
            """,
            (
                json.dumps(updated, ensure_ascii=False, separators=(",", ":")),
                row["table_name"],
                row["row_key"],
            ),
        )
    if not dry_run:
        conn.commit()
    return changed_rows, removed_fields


if __name__ == "__main__":
    raise SystemExit(main())
