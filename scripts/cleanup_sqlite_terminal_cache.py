"""Reduz o cache SQLite local para uso offline/fallback.

Mantem somente tabelas ativas do Terminal Expedire e compacta o banco.
Por padrao faz dry-run. Use --apply para executar.
"""

from __future__ import annotations

import argparse
import shutil
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SQLITE_PATH = PROJECT_ROOT / "database" / "nfse_enterprise.db"

if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.services.appsheet.data_policy import ACTIVE_TERMINAL_TABLES


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Limpa cache SQLite legado do Terminal.")
    parser.add_argument("--apply", action="store_true", help="Executa a limpeza.")
    parser.add_argument(
        "--no-backup",
        action="store_true",
        help="Nao cria backup antes da limpeza.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not SQLITE_PATH.exists():
        raise SystemExit(f"SQLite nao encontrado: {SQLITE_PATH}")

    with sqlite3.connect(SQLITE_PATH) as conn:
        conn.row_factory = sqlite3.Row
        candidates = conn.execute(
            """
            SELECT table_name, COUNT(*) AS total
            FROM appsheet_cache_rows
            GROUP BY table_name
            ORDER BY total DESC, table_name
            """
        ).fetchall()
        stale = [
            row
            for row in candidates
            if row["table_name"] not in ACTIVE_TERMINAL_TABLES
        ]
        print(f"Tabelas candidatas a limpeza SQLite: {len(stale)}")
        print(f"Linhas candidatas a limpeza SQLite: {sum(int(row['total']) for row in stale)}")
        for row in stale:
            print(f"- {row['table_name']}: {row['total']}")
        if not args.apply:
            print("Dry-run: nada foi alterado. Rode com --apply para limpar.")
            return 0

    backup_path = None
    if not args.no_backup:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = SQLITE_PATH.with_name(
            f"{SQLITE_PATH.stem}_before_terminal_cache_cleanup_{timestamp}{SQLITE_PATH.suffix}"
        )
        shutil.copy2(SQLITE_PATH, backup_path)

    with sqlite3.connect(SQLITE_PATH) as conn:
        placeholders = ",".join("?" for _ in ACTIVE_TERMINAL_TABLES)
        params = tuple(sorted(ACTIVE_TERMINAL_TABLES))
        conn.execute(
            f"DELETE FROM appsheet_cache_rows WHERE table_name NOT IN ({placeholders})",
            params,
        )
        conn.execute(
            f"DELETE FROM appsheet_cache_meta WHERE table_name NOT IN ({placeholders})",
            params,
        )
        conn.commit()
        conn.execute("ANALYZE")
        conn.execute("PRAGMA optimize")
        conn.execute("VACUUM")
    print(f"Backup: {backup_path if backup_path else '(nao criado)'}")
    print("Limpeza SQLite aplicada.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
