"""Importa Eventos + Notas Fiscais do Lote e sincroniza datas nos lotes."""

from __future__ import annotations

import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from openpyxl import load_workbook  # noqa: E402

from app.core.service_container import ServiceContainer  # noqa: E402
from app.services.appsheet.eventos_lote import EVENTOS_LOTE_TABLE  # noqa: E402
from app.services.appsheet.lotes_operacionais import (  # noqa: E402
    LOTES_NOTAS_FISCAIS_TABLE,
)
from app.services.expedire_input_service import ExpedireInputError  # noqa: E402

FISCAL_PATH = Path(r"c:\Users\user\Downloads\expedire_input_fiscal_lotes.xlsx")
CHUNK_SIZE = 500
ONLY_TABLES = {EVENTOS_LOTE_TABLE, LOTES_NOTAS_FISCAIS_TABLE}


def _rows_from_sheet_fast(service, sheet, spec) -> tuple[list[dict], int]:
    rows_iter = sheet.iter_rows(values_only=True)
    try:
        header_row = next(rows_iter)
    except StopIteration:
        return [], 0
    headers = [service._clean_header(value) for value in header_row]
    header_map = {header: index for index, header in enumerate(headers) if header}
    missing = [column for column in spec.required if column not in header_map]
    if missing:
        raise ExpedireInputError(
            f"Aba {spec.sheet_name}: colunas obrigatorias ausentes: {', '.join(missing)}"
        )

    rows: list[dict] = []
    skipped = 0
    for values in rows_iter:
        payload = {}
        for column in spec.columns:
            col_index = header_map.get(column)
            if col_index is None:
                continue
            value = values[col_index] if col_index < len(values) else None
            payload[column] = service._clean_value(value)
        if not any(value not in (None, "") for value in payload.values()):
            continue
        if any(not str(payload.get(column) or "").strip() for column in spec.required):
            skipped += 1
            continue
        rows.append(payload)
    return rows, skipped


def main() -> int:
    if not FISCAL_PATH.exists():
        print(f"Arquivo nao encontrado: {FISCAL_PATH}")
        return 1

    container = ServiceContainer()
    service = container.terminal_controller.input_service
    spec = service.get_spec("fiscal_lotes")

    print(f"Lendo workbook: {FISCAL_PATH.name} ...", flush=True)
    workbook = load_workbook(FISCAL_PATH, data_only=True, read_only=True)
    prepared_by_table: dict[str, list] = {}
    for sheet_spec in spec.sheets:
        if sheet_spec.target_table not in ONLY_TABLES:
            print(f"  Pulando {sheet_spec.target_table}", flush=True)
            continue
        sheet_name = service._resolve_sheet_name(
            list(workbook.sheetnames), sheet_spec.sheet_name
        )
        if sheet_name is None:
            raise RuntimeError(f"Aba ausente: {sheet_spec.sheet_name}")
        print(f"  Lendo aba {sheet_name}...", flush=True)
        started = time.perf_counter()
        rows, skipped = _rows_from_sheet_fast(service, workbook[sheet_name], sheet_spec)
        prepared_by_table[sheet_spec.target_table] = [
            service._stamp_row(row) for row in rows
        ]
        skip_msg = f", {skipped} ignoradas" if skipped else ""
        print(
            f"  {sheet_name}: {len(rows)} linhas{skip_msg} "
            f"({time.perf_counter() - started:.1f}s)",
            flush=True,
        )
    workbook.close()

    # Ordem: vinculos NF primeiro, depois eventos (alimentam o sync dos lotes).
    for table_name in (LOTES_NOTAS_FISCAIS_TABLE, EVENTOS_LOTE_TABLE):
        prepared = prepared_by_table.get(table_name) or []
        total = len(prepared)
        if not prepared:
            print(f"Gravando {table_name}: 0 linhas", flush=True)
            continue
        started = time.perf_counter()
        for offset in range(0, total, CHUNK_SIZE):
            chunk = prepared[offset : offset + CHUNK_SIZE]
            service._add_input_rows(table_name, chunk)
            done = min(offset + CHUNK_SIZE, total)
            print(
                f"  {table_name}: {done}/{total} "
                f"({100.0 * done / total:.1f}%) "
                f"[{time.perf_counter() - started:.1f}s]",
                flush=True,
            )
        print(
            f"Gravado {table_name}: {total} em {time.perf_counter() - started:.1f}s",
            flush=True,
        )

    print("\nAtualizando datas/UltimoEvento em Lotes Operacionais...", flush=True)
    started = time.perf_counter()
    updated = service._apply_lote_updates_from_eventos(
        prepared_by_table.get(EVENTOS_LOTE_TABLE) or []
    )
    print(
        f"Lotes atualizados: {updated} ({time.perf_counter() - started:.1f}s)",
        flush=True,
    )

    service._refresh_estoque_atual()
    print("\nInput Eventos + NFs do Lote concluido.", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
