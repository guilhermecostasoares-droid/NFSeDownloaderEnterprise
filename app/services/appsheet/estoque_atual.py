"""Estoque atual derivado exclusivamente de Lotes Operacionais."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.services.appsheet.numeric_codes import normalize_numeric_code

ESTOQUE_ATUAL_TABLE = "Estoque Atual"

ESTOQUE_ATUAL_COLUMNS: tuple[str, ...] = (
    "Lote",
    "NF",
    "Nome Cliente",
    "Produto",
    "Material",
    "Descricao Material",
    "Status Fiscal",
    "Peso Atual",
    "Peso Recebido",
    "Peso Expedido",
    "Status Operacional",
    "Localizacao Atual",
    "Carregamento",
    "Transporte Entrada",
    "Transporte Saida",
    "Data Recebimento",
    "Data Expedicao",
    "Avariado",
    "Ultimo Evento",
    "SapRef",
)


def build_estoque_atual_rows(
    row_provider: Callable[[str], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    operational_rows = row_provider("Lotes Operacionais")
    rows = [_from_operational_lot(row) for row in operational_rows]
    rows.sort(key=lambda row: str(row.get("Lote") or ""))
    return rows


def _from_operational_lot(row: dict[str, Any]) -> dict[str, Any]:
    status_fiscal = _normalize_status_fiscal(
        _first_value(row, keys=("StatusFiscal", "Status Fiscal")),
        nome_cliente=_first_value(row, keys=("NomeCliente", "Nome Cliente")),
        cliente_codigo=_first_value(row, keys=("Cliente",)),
    )
    return {
        "Lote": _first_value(row, keys=("Lote", "LoteOriginal")),
        "NF": normalize_numeric_code(_first_value(row, keys=("NFAtual", "NF", "Numero NF"))),
        "Nome Cliente": _first_value(row, keys=("NomeCliente", "Cliente")),
        "Produto": _first_value(row, keys=("Produto",)),
        "Material": normalize_numeric_code(_first_value(row, keys=("Material",))),
        "Descricao Material": _first_value(row, keys=("DescricaoMaterial",)),
        "Status Fiscal": status_fiscal,
        "Peso Atual": _first_value(row, keys=("PesoAtual",)),
        "Peso Recebido": _first_value(row, keys=("PesoRecebido",)),
        "Peso Expedido": _operational_peso_expedido(row),
        "Status Operacional": _first_value(row, keys=("StatusOperacional",)),
        "Localizacao Atual": _first_value(row, keys=("LocalizacaoAtual",)),
        "Transportes": _first_value(row, keys=("Transportes", "TransporteEntrada", "TransporteSaida")),
        "Carregamento": _first_value(row, keys=("Carregamento", "TransporteSaida")),
        "Transporte Entrada": _first_value(row, keys=("TransporteEntrada", "Transportes")),
        "Transporte Saida": _first_value(row, keys=("TransporteSaida",)),
        "Data Recebimento": _first_value(row, keys=("DataRecebimento",)),
        "Data Expedicao": _first_value(row, keys=("DataExpedicao",)),
        "Avariado": "Sim" if _first_value(row, keys=("StatusOperacional",)) == "NOK" else "",
        "Ultimo Evento": _first_value(
            row, keys=("UltimoEvento", "StatusOperacional")
        ),
        "SapRef": _first_value(row, keys=("SapRefAtual", "Lote", "LoteId")),
    }


def _normalize_status_fiscal(
    status_fiscal: Any,
    *,
    nome_cliente: Any = "",
    cliente_codigo: Any = "",
) -> str:
    """Garante AG/RE; se ausente, deriva do cliente ARMAZEM TSGJML."""
    from app.services.appsheet.fiscal_status import status_fiscal_for_cliente

    text = str(status_fiscal or "").strip().upper()
    if text in {"AG", "RE"}:
        return text
    return status_fiscal_for_cliente(nome_cliente, cliente_codigo=cliente_codigo)


def _fiscal_code(*values: Any) -> str:
    """Compat: normaliza AG/RE a partir de Status Fiscal ou textos legados."""
    for raw in values:
        text = str(raw or "").strip()
        if not text:
            continue
        upper = text.upper()
        lowered = text.casefold()
        if upper in {"AG", "RE"}:
            return upper
        if "armaz" in lowered or "remessa" in lowered:
            return "AG"
        if "venda" in lowered or "fatur" in lowered:
            return "RE"
    for raw in values:
        text = str(raw or "").strip()
        if text:
            return text
    return ""


def _first_value(*rows: dict[str, Any], keys: tuple[str, ...]) -> Any:
    for row in rows:
        for key in keys:
            value = row.get(key)
            if value not in (None, ""):
                return value
    return ""


def _operational_peso_expedido(row: dict[str, Any]) -> Any:
    explicit = _first_value(row, keys=("PesoExpedido", "Peso Expedido"))
    if explicit not in (None, ""):
        return explicit
    status = str(_first_value(row, keys=("StatusOperacional",)) or "").strip().casefold()
    if status in {"expedido", "saida", "saída"}:
        return _first_value(row, keys=("PesoRecebido", "PesoAtual", "Peso")) or "0"
    return "0"
