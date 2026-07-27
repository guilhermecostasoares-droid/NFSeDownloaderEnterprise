"""Atualiza NomeCliente em Lotes Operacionais via Clientes.Armazenagem1."""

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


def _load_dsn() -> str:
    env_path = ROOT / ".env"
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
    return os.environ["EXPEDIRE_POSTGRES_DSN"]


def main() -> None:
    dsn = _load_dsn()
    with psycopg.connect(dsn) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT armazenagem1, cliente
                FROM terminal_clientes
                WHERE COALESCE(armazenagem1, '') <> ''
                  AND COALESCE(cliente, '') <> ''
                """
            )
            clientes: dict[str, str] = {}
            for armazenagem1, cliente in cur.fetchall():
                codigo = normalize_numeric_code(armazenagem1)
                nome = str(cliente or "").strip()
                if codigo and nome and codigo not in clientes:
                    clientes[codigo] = nome
            print(f"clientes indexados: {len(clientes)}")

            cur.execute(
                """
                SELECT source_row_key, raw_payload, cliente, nomecliente
                FROM terminal_lotes_operacionais
                """
            )
            rows = cur.fetchall()
            updated = 0
            unmatched = 0
            for source_row_key, payload, cliente_col, nome_col in rows:
                data = payload if isinstance(payload, dict) else json.loads(payload or "{}")
                codigo = normalize_numeric_code(data.get("Cliente") or cliente_col)
                if not codigo:
                    continue
                nome = clientes.get(codigo)
                if not nome:
                    unmatched += 1
                    continue
                current = str(data.get("NomeCliente") or nome_col or "").strip()
                if current == nome:
                    continue
                data["NomeCliente"] = nome
                cur.execute(
                    """
                    UPDATE terminal_lotes_operacionais
                    SET raw_payload = %s,
                        nomecliente = %s,
                        materialized_at = now()
                    WHERE source_row_key = %s
                    """,
                    (Jsonb(data), nome, source_row_key),
                )
                updated += 1
        conn.commit()
    print(f"lotes atualizados: {updated}")
    print(f"lotes sem match em Armazenagem1: {unmatched}")


if __name__ == "__main__":
    main()
