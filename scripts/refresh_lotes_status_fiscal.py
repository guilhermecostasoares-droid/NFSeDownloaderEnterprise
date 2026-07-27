"""Atualiza StatusFiscal AG/RE e limpa TipoEstoque nos lotes do Neon."""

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

from app.services.appsheet.fiscal_status import (
    is_armazem_tsgjml,
    status_fiscal_for_cliente,
)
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
            armazem_codes: set[str] = set()
            for armazenagem1, cliente in cur.fetchall():
                codigo = normalize_numeric_code(armazenagem1)
                nome = str(cliente or "").strip()
                if not codigo or not nome:
                    continue
                clientes.setdefault(codigo, nome)
                if is_armazem_tsgjml(nome, cliente_codigo=codigo):
                    armazem_codes.add(codigo)
            print(f"clientes: {len(clientes)} | armazem codes: {sorted(armazem_codes)}")

            cur.execute(
                """
                SELECT source_row_key, raw_payload, cliente, nomecliente, statusfiscal, tipoestoque
                FROM terminal_lotes_operacionais
                """
            )
            rows = cur.fetchall()
            updated = 0
            ag_count = 0
            re_count = 0
            for source_row_key, payload, cliente_col, nome_col, status_col, tipo_col in rows:
                data = payload if isinstance(payload, dict) else json.loads(payload or "{}")
                codigo = normalize_numeric_code(data.get("Cliente") or cliente_col)
                nome = str(data.get("NomeCliente") or nome_col or "").strip()
                if not nome and codigo:
                    nome = clientes.get(codigo, "")
                desired = status_fiscal_for_cliente(
                    nome,
                    cliente_codigo=codigo,
                    armazem_codes=armazem_codes,
                )
                if desired == "AG":
                    ag_count += 1
                else:
                    re_count += 1
                current_fiscal = str(data.get("StatusFiscal") or status_col or "").strip().upper()
                current_tipo = str(data.get("TipoEstoque") or tipo_col or "").strip()
                current_nome = str(data.get("NomeCliente") or nome_col or "").strip()
                if current_fiscal == desired and not current_tipo and (not nome or current_nome == nome):
                    continue
                data["StatusFiscal"] = desired
                data["TipoEstoque"] = ""
                if nome:
                    data["NomeCliente"] = nome
                cur.execute(
                    """
                    UPDATE terminal_lotes_operacionais
                    SET raw_payload = %s,
                        statusfiscal = %s,
                        tipoestoque = %s,
                        nomecliente = %s,
                        materialized_at = now()
                    WHERE source_row_key = %s
                    """,
                    (
                        Jsonb(data),
                        desired,
                        "",
                        data.get("NomeCliente") or current_nome,
                        source_row_key,
                    ),
                )
                updated += 1
        conn.commit()
    print(f"lotes atualizados: {updated}")
    print(f"distribuicao AG={ag_count} RE={re_count}")


if __name__ == "__main__":
    main()
