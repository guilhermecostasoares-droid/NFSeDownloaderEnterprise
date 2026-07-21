"""Coleta de saida enxuta para operacao SIGOT.

Esta visao reduz a tabela historica de Coleta Saida a um registro objetivo por
evento de lote, enriquecido apenas com referencias essenciais do SAP/recepcao.
"""

from __future__ import annotations

from typing import Any, Callable

COLETA_SAIDA_ENXUTA_TABLE = "Coleta Saída Enxuta"

COLETA_SAIDA_ENXUTA_COLUMNS: tuple[str, ...] = (
    "SaidaId",
    "Lote",
    "SapRef",
    "NF",
    "Nome Cliente",
    "Produto",
    "Material",
    "Peso",
    "Transporte Saida",
    "Transporte Entrada",
    "Carregamento",
    "Data Expedicao",
    "Status",
    "Localizacao Origem",
    "Leitura",
)


def build_coleta_saida_enxuta_rows(
    row_provider: Callable[[str], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    base_by_lote = _index_newest(row_provider("Base de Lotes"), _lote)
    entrada_by_lote = _index_newest(row_provider("Entrada de lotes"), _lote)
    entradas_by_key = _index_many(row_provider("Entradas"), ("Row Id", "Key", "_Id", "NF"))
    clientes_by_cnpj = {
        str(row.get("CNPJ") or "").strip(): str(row.get("CLIENTE") or row.get("Nome") or "").strip()
        for row in row_provider("Clientes")
        if str(row.get("CNPJ") or "").strip()
    }

    rows: list[dict[str, Any]] = []
    for source in row_provider("Coleta Saída"):
        lote = _lote(source)
        if not lote:
            continue
        base = base_by_lote.get(lote, {})
        entrada = entrada_by_lote.get(lote, {})
        nf_row = _nf_for_lote(entrada, base, entradas_by_key)
        cliente_cnpj = _first(entrada, base, nf_row, keys=("Cliente", "CNPJ"))
        cliente_nome = _first(
            entrada,
            base,
            nf_row,
            keys=("Nome Cliente", "Nome do Cliente", "CLIENTE"),
        )
        if not cliente_nome and cliente_cnpj:
            cliente_nome = clientes_by_cnpj.get(str(cliente_cnpj), "")
        rows.append(
            {
                "SaidaId": _first(source, keys=("Chave", "_Id", "Row Id", "Lotes")) or lote,
                "Lote": lote,
                "SapRef": _first(base, entrada, keys=("Row Id", "SapRef", "_Id")),
                "NF": _first(source, entrada, base, nf_row, keys=("NF", "Número NF", "Documento")),
                "Nome Cliente": cliente_nome or cliente_cnpj,
                "Produto": _first(base, entrada, keys=("Produto", "CodMaterial")),
                "Material": _first(base, entrada, keys=("Material", "Codigo", "Código")),
                "Peso": _first(source, entrada, base, keys=("Peso Lote", "PesoLote", "Quantidade")),
                "Transporte Saida": _first(source, entrada, keys=("Transporte", "TransporteSaida", "Carregamento")),
                "Transporte Entrada": _first(source, entrada, base, nf_row, keys=("Transporte de Entrada", "TransporteEntrada", "Descarga")),
                "Carregamento": _first(entrada, source, keys=("Carregamento", "Transporte")),
                "Data Expedicao": _first(source, entrada, nf_row, keys=("Data de expedição", "DataDeExpedicao", "Data de Expedição")),
                "Status": _first(source, entrada, base, keys=("Status", "Situacao", "StatusFiscalAtual")),
                "Localizacao Origem": _first(entrada, keys=("Localizacao", "EndPatio")),
                "Leitura": _first(source, keys=("Leitura", "Código de barras")),
            }
        )

    rows.sort(key=lambda row: (str(row.get("Data Expedicao") or ""), str(row.get("Lote") or "")), reverse=True)
    return rows


def _index_many(rows: list[dict[str, Any]], columns: tuple[str, ...]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for row in rows:
        for column in columns:
            key = str(row.get(column) or "").strip()
            if key and key not in result:
                result[key] = row
    return result


def _index_newest(
    rows: list[dict[str, Any]],
    key_getter,
) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for row in rows:
        key = key_getter(row)
        if not key:
            continue
        current = result.get(key)
        if current is None or _row_number(row) >= _row_number(current):
            result[key] = row
    return result


def _nf_for_lote(
    entrada: dict[str, Any],
    base: dict[str, Any],
    entradas_by_key: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    for column in ("NFEVigente", "NFE", "NF", "Row Id NF", "Documento"):
        value = str(entrada.get(column) or base.get(column) or "").strip()
        if value and value in entradas_by_key:
            return entradas_by_key[value]
    return {}


def _lote(row: dict[str, Any]) -> str:
    return str(
        row.get("Lote")
        or row.get("Lotes")
        or row.get("LoteColetado")
        or row.get("LoteRef")
        or ""
    ).strip()


def _first(*rows: dict[str, Any], keys: tuple[str, ...]) -> Any:
    for row in rows:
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
