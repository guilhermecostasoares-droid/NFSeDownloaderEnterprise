from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.service_container import container
from app.services.appsheet.canonical_operations import export_canonical_payload


def main():
    cache = container.terminal_controller.cache

    def row_provider(table_name):
        return cache.list_rows(table_name, limit=None)

    payload = export_canonical_payload(row_provider)
    output = Path("outputs/unified_operations_payload.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({name: len(rows) for name, rows in payload.items()}, ensure_ascii=False))


if __name__ == "__main__":
    main()
