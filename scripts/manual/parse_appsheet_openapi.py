"""Parse AppSheet OpenAPI export and summarize tables/columns."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

SKIP_SCHEMAS = {
    "ActionRequestProperties",
    "FindRequestProperties",
    "AddRequestProperties",
}

TERMINAL_KEYWORDS = (
    "agendamento",
    "entrada",
    "descarga",
    "coleta",
    "avaria",
    "imagem",
    "fotogr",
    "checklist",
    "check",
    "documentos e evid",
    "localiza",
    "rastro",
    "lotes verif",
    "romaneio",
    "ocorr",
)


def main() -> None:
    root = Path(__file__).resolve().parents[2]
    path = root / "docs" / "appsheet-terminal-openapi.json"
    data = json.loads(path.read_text(encoding="utf-8"))

    schemas = data.get("components", {}).get("schemas", {})
    tables: dict[str, list[tuple[str, str]]] = {}
    for name, schema in schemas.items():
        if name.endswith("_Keys") or name in SKIP_SCHEMAS:
            continue
        props = schema.get("properties", {})
        if not props:
            continue
        cols = []
        for col, meta in props.items():
            col_type = meta.get("type")
            if not col_type:
                ref = meta.get("$ref", "")
                col_type = ref.split("/")[-1] if ref else "object"
            cols.append((col, str(col_type)))
        tables[name] = cols

    tags: dict[str, int] = defaultdict(int)
    for path_key, methods in data.get("paths", {}).items():
        parts = path_key.strip("/").split("/")
        if parts:
            tags[parts[0]] += len(methods)

    terminal_tables = []
    other_tables = []
    for table_name in sorted(tables):
        lowered = table_name.lower()
        if any(keyword in lowered for keyword in TERMINAL_KEYWORDS):
            terminal_tables.append(table_name)
        else:
            other_tables.append(table_name)

    print(f"Total tables: {len(tables)}")
    print(f"Total API path groups: {len(tags)}")
    print()
    print("=== TERMINAL CANDIDATE TABLES ===")
    for table_name in terminal_tables:
        print(
            f"  {table_name}: {len(tables[table_name])} cols, "
            f"{tags.get(table_name, 0)} endpoints"
        )
    print(f"  Subtotal: {len(terminal_tables)}")
    print()
    print("=== DETAIL: Agendamentos columns ===")
    for col, col_type in tables.get("Agendamentos", []):
        print(f"  - {col} ({col_type})")
    print()
    print("=== DETAIL: Entrada de lotes columns ===")
    for col, col_type in tables.get("Entrada de lotes", []):
        print(f"  - {col} ({col_type})")
    print()
    print("=== DETAIL: Imagens columns ===")
    for col, col_type in tables.get("Imagens", []):
        print(f"  - {col} ({col_type})")
    print()
    print("=== OTHER TABLES (names only) ===")
    for table_name in other_tables:
        print(f"  {table_name} ({len(tables[table_name])} cols)")


if __name__ == "__main__":
    main()
