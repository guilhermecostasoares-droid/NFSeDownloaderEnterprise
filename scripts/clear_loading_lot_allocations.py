"""Remove lotes de todos os carregamentos para reteste da montagem de carga.

Apaga:
- vinculos M:N em Transportes do Lote (TipoOperacao=Carregamento)
- eventos Separacao / MarcacaoFisica
- campos legados de saida/carregamento em Lotes Operacionais
- resumo Volumes/PesoPrevisto dos transportes de carregamento
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(PROJECT_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from app.core.service_container import container  # noqa: E402
from app.services.appsheet.lotes_operacionais import (  # noqa: E402
    LOTES_OPERACIONAIS_TABLE,
    LOTES_TRANSPORTES_TABLE,
    remove_transport_id,
    transport_ids_from_row,
)


def _norm(value) -> str:
    return str(value or "").strip().casefold()


def _is_loading_link(row: dict) -> bool:
    tipo = _norm(row.get("TipoOperacao"))
    status = _norm(row.get("StatusVinculo"))
    if status in {"removido", "cancelado", "inativo"}:
        return False
    if tipo == "descarga":
        return False
    return tipo in {"", "carregamento"} or status in {
        "alocado para carregamento",
        "ativo",
    }


def _is_loading_event(row: dict) -> bool:
    tipo = _norm(row.get("Tipo Evento") or row.get("TipoEvento")).replace(" ", "")
    status = _norm(row.get("Status"))
    return tipo in {"separacao", "marcacaofisica"} or status in {
        "alocado para carregamento",
        "localizado para embarque",
    }


def main() -> int:
    controller = container.terminal_controller

    links = list(controller.fetch_rows(LOTES_TRANSPORTES_TABLE, limit=None) or [])
    loading_links = [row for row in links if _is_loading_link(row)]
    if loading_links:
        controller.delete_rows(LOTES_TRANSPORTES_TABLE, loading_links)

    events = list(controller.fetch_rows("Eventos do Lote", limit=None) or [])
    loading_events = [row for row in events if _is_loading_event(row)]
    if loading_events:
        controller.delete_rows("Eventos do Lote", loading_events)

    transports = list(controller.fetch_rows("Transportes", limit=None) or [])
    loading_transport_ids: set[str] = set()
    for row in transports:
        if _norm(row.get("TipoOperacao")) != "carregamento":
            continue
        for column in ("TransporteId", "NumeroTransporte", "Transporte"):
            value = str(row.get(column) or "").strip()
            if value and value != "0":
                loading_transport_ids.add(value)

    operational = list(controller.fetch_rows(LOTES_OPERACIONAIS_TABLE, limit=None) or [])
    lot_updates: list[dict] = []
    for row in operational:
        updated = dict(row)
        changed = False
        for column in ("Carregamento", "TransporteSaida", "Transporte Saida"):
            if str(updated.get(column) or "").strip():
                updated[column] = ""
                changed = True
        legacy = transport_ids_from_row(updated)
        cleaned = legacy
        for transport_id in loading_transport_ids:
            cleaned = remove_transport_id(cleaned, transport_id)
        if cleaned != legacy:
            updated["Transportes"] = cleaned
            changed = True
        if changed:
            lot_updates.append(updated)
    if lot_updates:
        controller.edit_rows(LOTES_OPERACIONAIS_TABLE, lot_updates)

    transport_updates: list[dict] = []
    for row in transports:
        if _norm(row.get("TipoOperacao")) != "carregamento":
            continue
        updated = dict(row)
        updated["Volumes"] = "0"
        updated["PesoPrevisto"] = "0"
        status = str(updated.get("Status") or "").strip()
        if status in {
            "Aguardando marcação física",
            "Aguardando marcacao fisica",
            "Em montagem",
            "Separada fisicamente",
        } or not status:
            updated["Status"] = "Em montagem"
        transport_updates.append(updated)
    if transport_updates:
        controller.edit_rows("Transportes", transport_updates)

    print(f"Vinculos carregamento removidos: {len(loading_links)}")
    print(f"Eventos Separacao/Marcacao removidos: {len(loading_events)}")
    print(f"Lotes operacionais atualizados: {len(lot_updates)}")
    print(f"Transportes de carregamento resetados: {len(transport_updates)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
