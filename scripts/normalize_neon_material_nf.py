"""Normaliza Material/NF no Neon (sem zeros a esquerda, sem decimais)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.appsheet.numeric_codes import normalize_numeric_code

TABLE_SPECS = (
    ("Lotes Operacionais", ("Material", "MaterialOriginal", "NFAtual", "Cliente")),
    ("Transportes do Lote", ("Material", "Cliente")),
    ("Notas Fiscais do Lote", ("Material", "NF", "Cliente")),
    ("Notas Fiscais", ("NF", "Cliente")),
    ("Notas Fiscais Transporte", ("Numero", "Material")),
)


def _load_dsn() -> str:
    env_path = ROOT / ".env"
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
    return os.environ["EXPEDIRE_POSTGRES_DSN"]


def _normalize_payload(payload: dict, fields: tuple[str, ...]) -> tuple[dict, bool]:
    changed = False
    updated = dict(payload or {})
    for field in fields:
        if field not in updated:
            continue
        current = updated.get(field)
        if current in (None, ""):
            continue
        normalized = normalize_numeric_code(current)
        if normalized and str(current) != normalized:
            updated[field] = normalized
            changed = True
    return updated, changed


def main() -> None:
    dsn = _load_dsn()
    summary: dict[str, int] = {}
    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            for source_table, fields in TABLE_SPECS:
                cur.execute(
                    "SELECT target_table FROM terminal_table_catalog WHERE source_table = %s",
                    (source_table,),
                )
                row = cur.fetchone()
                if not row:
                    print(f"skip missing table: {source_table}")
                    continue
                target_table = row[0]
                cur.execute(
                    """
                    SELECT source_column, target_column
                    FROM terminal_column_catalog
                    WHERE source_table = %s
                    """,
                    (source_table,),
                )
                column_map = {src: tgt for src, tgt in cur.fetchall()}
                physical = [column_map[field] for field in fields if field in column_map]
                select_cols = (
                    ", ".join(["source_row_key", "raw_payload", *physical])
                    if physical
                    else "source_row_key, raw_payload"
                )
                cur.execute(f"SELECT {select_cols} FROM {target_table}")
                rows = cur.fetchall()
                updated_count = 0
                for record in rows:
                    source_row_key = record[0]
                    payload = (
                        record[1]
                        if isinstance(record[1], dict)
                        else json.loads(record[1] or "{}")
                    )
                    new_payload, changed = _normalize_payload(payload, fields)
                    if not changed:
                        continue
                    set_parts = ["raw_payload = %s", "materialized_at = now()"]
                    values: list = [Jsonb(new_payload)]
                    for field in fields:
                        target_col = column_map.get(field)
                        if not target_col:
                            continue
                        set_parts.append(f"{target_col} = %s")
                        values.append(new_payload.get(field))
                    values.append(source_row_key)
                    cur.execute(
                        f"UPDATE {target_table} SET {', '.join(set_parts)} WHERE source_row_key = %s",
                        values,
                    )
                    updated_count += 1
                summary[source_table] = updated_count
                print(f"{source_table}: updated {updated_count}")
        conn.commit()
    print("done", summary)


if __name__ == "__main__":
    main()
