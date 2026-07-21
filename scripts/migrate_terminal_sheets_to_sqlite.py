"""Migra/sincroniza as tabelas do Terminal do Google Sheets para SQLite.

Uso:
    python scripts/migrate_terminal_sheets_to_sqlite.py

O script ignora a configuracao appsheet.backend=sqlite durante a execucao,
abre o cliente Google Sheets configurado em settings.local.json e grava as
tabelas no cache SQLite usado pelo backend local.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.config.config_manager import ConfigManager  # noqa: E402
from app.database import Database  # noqa: E402
from app.repositories.appsheet_cache_repository import AppSheetCacheRepository  # noqa: E402
from app.services.appsheet.appsheet_manifest import get_manifest  # noqa: E402
from app.services.appsheet.terminal_backend import build_terminal_client  # noqa: E402
from app.services.appsheet.terminal_service import TerminalService  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Sincroniza tabelas do Terminal do Google Sheets para SQLite."
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Mostra as tabelas que seriam sincronizadas sem acessar o Sheets.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    config_manager = ConfigManager()
    config = config_manager.all()
    appsheet = dict(config.get("appsheet") or {})
    appsheet["backend"] = "sheets"
    config["appsheet"] = appsheet

    manifest = get_manifest()
    table_names = [
        table.name
        for _domain_id, _domain_label in manifest.list_domains()
        for table in manifest.tables_for_domain(_domain_id)
    ]
    if args.dry_run:
        print(f"Tabelas planejadas: {len(table_names)}")
        for table_name in table_names:
            print(f"- {table_name}")
        return 0

    database = Database()
    cache = AppSheetCacheRepository(database)
    client = build_terminal_client(config)
    service = TerminalService(client, manifest, cache=cache)

    results = service.sync_tables(table_names)
    print(f"Tabelas sincronizadas para SQLite: {len(results)}")
    for item in results:
        print(
            f"- {item.get('table_name')}: "
            f"{item.get('row_count', 0)} linha(s), status={item.get('status', '')}"
        )
    database.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
