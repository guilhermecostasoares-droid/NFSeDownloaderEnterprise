"""Timeline virtual de eventos por lote para o Expedire/Expedire."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

EVENTOS_LOTE_TABLE = "Eventos do Lote"

EVENTOS_LOTE_COLUMNS: tuple[str, ...] = (
    "EventoId",
    "Lote",
    "SapRef",
    "Tipo Evento",
    "Data Evento",
    "Status",
    "Origem",
    "Transporte",
    "Localizacao",
    "Peso",
    "Cor Etiqueta Marcação",
    "CodigoEtiqueta",
    "Imagem",
    "Observacao",
    "TipoAnomalia",
    "LoteOriginal",
    "LoteNovo",
    "DataResolucao",
)


def build_eventos_lote_rows(
    row_provider: Callable[[str], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    rows = [dict(row) for row in row_provider(EVENTOS_LOTE_TABLE)]

    rows.sort(key=lambda row: (str(row.get("Lote") or ""), _event_order(row), str(row.get("EventoId") or "")))
    return rows


def _event(
    source: dict[str, Any],
    *,
    lote: str,
    sap_ref: Any = "",
    tipo: str,
    data: Any = "",
    status: Any = "",
    origem: str,
    transporte: Any = "",
    localizacao: Any = "",
    peso: Any = "",
    imagem: Any = "",
    observacao: Any = "",
) -> dict[str, Any]:
    source_key = _first(source, "Chave", "Row ID", "Row Id", "_Id", "EventoId") or _row_number(source)
    return {
        "EventoId": f"{origem}:{source_key}:{tipo}:{lote}",
        "Lote": lote,
        "SapRef": sap_ref,
        "Tipo Evento": tipo,
        "Data Evento": data,
        "Status": status,
        "Origem": origem,
        "Transporte": transporte,
        "Localizacao": localizacao,
        "Peso": peso,
        "Imagem": imagem,
        "Observacao": observacao,
    }


def _sap_index(rows: list[dict[str, Any]]) -> dict[str, str]:
    result: dict[str, str] = {}
    for row in rows:
        lote = _lote(row)
        sap_ref = _first(row, "Row Id", "SapRef", "_Id")
        if lote and sap_ref and lote not in result:
            result[lote] = str(sap_ref)
    return result


def _lote(row: dict[str, Any]) -> str:
    return str(_first(row, "Lote", "Lotes", "LoteColetado", "LoteRef") or "").strip()


def _first(row: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        value = row.get(key)
        if value not in (None, ""):
            return value
    return ""


def _row_number(row: dict[str, Any]) -> int:
    try:
        return int(row.get("_RowNumber") or 0)
    except (TypeError, ValueError):
        return 0


def _event_order(row: dict[str, Any]) -> int:
    tipo = str(row.get("Tipo Evento") or row.get("TipoEvento") or "").strip()
    order = {
        "Recepcao": 1,
        "Entrada": 1,
        "Localizacao": 2,
        "Movimentacao": 2,
        "Avaria": 3,
        "Anomalia": 3,
        "Imagem": 4,
        "Reclassificacao": 5,
        "Reclassificação": 5,
        "Devolucao": 6,
        "Saida": 7,
    }
    return order.get(tipo, 99)
