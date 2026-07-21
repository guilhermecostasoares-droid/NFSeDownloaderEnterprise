"""Timeline virtual de eventos por lote para o SIGOT/Expedire."""

from __future__ import annotations

from typing import Any, Callable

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
    "Imagem",
    "Observacao",
)


def build_eventos_lote_rows(
    row_provider: Callable[[str], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    sap_by_lote = _sap_index(row_provider("Base de Lotes"))

    for row in row_provider("Entrada de lotes"):
        lote = _lote(row)
        if not lote:
            continue
        sap_ref = _first(row, "SapRef") or sap_by_lote.get(lote, "")
        rows.append(
            _event(
                row,
                lote=lote,
                sap_ref=sap_ref,
                tipo="Recepcao",
                data=_first(row, "DataDeRecebimento", "DataNF"),
                status=_first(row, "Status", "Situacao", "StatusFiscalAtual"),
                origem="Entrada de lotes",
                transporte=_first(row, "TransporteEntrada", "Transporte"),
                localizacao=_first(row, "Localizacao", "EndPatio"),
                peso=_first(row, "PesoLote"),
                observacao=_first(row, "MotivosAnomalias", "Anomalias"),
            )
        )
        devolucao_data = _first(row, "DataDevolucao")
        devolucao_nf = _first(row, "NFEDevolutiva")
        if devolucao_data or devolucao_nf:
            rows.append(
                _event(
                    row,
                    lote=lote,
                    sap_ref=sap_ref,
                    tipo="Devolucao",
                    data=devolucao_data,
                    status="Devolucao",
                    origem="Entrada de lotes",
                    transporte=_first(row, "Carregamento", "Transporte"),
                    peso=_first(row, "PesoLote"),
                    observacao=devolucao_nf,
                )
            )

    for row in row_provider("Coleta Saída"):
        lote = _lote(row)
        if not lote:
            continue
        rows.append(
            _event(
                row,
                lote=lote,
                sap_ref=sap_by_lote.get(lote, ""),
                tipo="Saida",
                data=_first(row, "Data de expedição"),
                status=_first(row, "Status"),
                origem="Coleta Saída",
                transporte=_first(row, "Transporte", "Transporte de Entrada"),
                peso=_first(row, "Peso Lote"),
                observacao=_first(row, "Leitura", "Código de barras"),
            )
        )

    for row in row_provider("Rastro Localizações"):
        lote = _lote(row)
        if not lote:
            continue
        rows.append(
            _event(
                row,
                lote=lote,
                sap_ref=sap_by_lote.get(lote, ""),
                tipo="Localizacao",
                data=_first(row, "Data", "Data Evento", "_RowNumber"),
                status="",
                origem="Rastro Localizações",
                localizacao=_first(row, "Endereço", "Quadra", "Coordenada"),
                observacao=_first(row, "Leitura", "Coordenada"),
            )
        )

    for row in row_provider("Avarias"):
        lote = _lote(row)
        if not lote:
            continue
        rows.append(
            _event(
                row,
                lote=lote,
                sap_ref=sap_by_lote.get(lote, ""),
                tipo="Avaria",
                data=_first(row, "Data", "Data / Hora de desembalo", "Data de solicitação Customer"),
                status=_first(row, "Status", "Passivo de Bloqueio?"),
                origem="Avarias",
                observacao=_first(row, "Tipo de Avaria", "Obs", "Resolução"),
            )
        )

    for row in row_provider("Imagens"):
        lote = _lote(row)
        if not lote:
            continue
        rows.append(
            _event(
                row,
                lote=lote,
                sap_ref=sap_by_lote.get(lote, ""),
                tipo="Imagem",
                data=_first(row, "Data"),
                status=_first(row, "Status"),
                origem="Imagens",
                imagem=_first(row, "Imagem"),
            )
        )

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
    order = {
        "Recepcao": 1,
        "Localizacao": 2,
        "Avaria": 3,
        "Imagem": 4,
        "Devolucao": 5,
        "Saida": 6,
    }
    return order.get(str(row.get("Tipo Evento") or ""), 99)
