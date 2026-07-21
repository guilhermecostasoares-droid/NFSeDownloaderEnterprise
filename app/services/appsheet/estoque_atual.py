"""Estoque atual derivado das bases SAP, recepcao e saida.

O SIGOT usa a Base de Lotes como fonte fiscal/material e mantem a Entrada de
Lotes como evidencia operacional. Esta tabela virtual junta os dois mundos sem
duplicar dados em uma nova planilha quente do AppSheet.
"""

from __future__ import annotations

from typing import Any, Callable

ESTOQUE_ATUAL_TABLE = "Estoque Atual"

ESTOQUE_ATUAL_COLUMNS: tuple[str, ...] = (
    "Lote",
    "NF",
    "Nome Cliente",
    "Produto",
    "Material",
    "Descricao Material",
    "Status Fiscal",
    "Tipo Estoque",
    "Peso Atual",
    "Peso Recebido",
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
    base_rows = row_provider("Base de Lotes")
    coletas_rows = row_provider("Coletas")
    if coletas_rows:
        entrada_rows = _event_rows(coletas_rows, "entrada")
        saida_rows = _event_rows(coletas_rows, "saida")
        rastro_rows = _event_rows(coletas_rows, "movimentacao")
    else:
        entrada_rows = row_provider("Entrada de lotes")
        saida_rows = row_provider("Coleta Saída")
        rastro_rows = row_provider("Rastro Localizações")
    entradas_nf_rows = row_provider("Entradas")
    localizacao_rows = row_provider("Localização")
    cliente_rows = row_provider("Clientes")

    entradas_by_key = _index_many(entradas_nf_rows, ("Row Id", "Key", "_Id", "NF"))
    clientes_by_cnpj = {
        str(row.get("CNPJ") or "").strip(): str(row.get("CLIENTE") or row.get("Nome") or "").strip()
        for row in cliente_rows
        if str(row.get("CNPJ") or "").strip()
    }
    localizacao_by_key = _index_label(
        localizacao_rows,
        keys=("Chave", "_Id", "Row Id", "Localização", "Localizacao"),
        labels=("Localização", "Localizacao", "Endereco", "Endereço"),
    )

    entrada_by_lote = _newest_by(entrada_rows, _lote_key)
    saida_by_lote = _newest_by(saida_rows, _lote_key)
    rastro_by_lote = _newest_by(rastro_rows, _lote_key)
    base_by_lote = _newest_by(base_rows, _lote_key)

    rows: list[dict[str, Any]] = []
    for lote_key, base in base_by_lote.items():
        if not lote_key:
            continue
        entrada = entrada_by_lote.get(lote_key, {})
        saida = saida_by_lote.get(lote_key, {})
        rastro = rastro_by_lote.get(lote_key, {})
        nfe_row = _entry_for_lote(entrada, base, entradas_by_key)
        nf = _first_value(entrada, base, nfe_row, keys=("NF", "Nf", "Nota Fiscal", "Nº NF", "Número NF"))
        cliente_cnpj = _first_value(entrada, base, nfe_row, keys=("Cliente", "CNPJ"))
        cliente_nome = _first_value(
            entrada,
            base,
            nfe_row,
            keys=("Nome Cliente", "Nome do Cliente", "CLIENTE"),
        )
        if not cliente_nome and cliente_cnpj:
            cliente_nome = clientes_by_cnpj.get(cliente_cnpj, "")

        local_ref = _first_value(
            rastro,
            entrada,
            base,
            keys=("EnderecoDestino", "Endereço", "Quadra", "Coordenada", "Localizacao", "Localização", "EndPatio", "Endereco"),
        )
        localizacao = localizacao_by_key.get(str(local_ref).strip(), str(local_ref or "").strip())
        escoado = bool(saida) or _is_truthy(_first_value(base, entrada, keys=("Escoada?", "Escoado", "Expedido")))
        peso_recebido = _first_value(
            entrada,
            base,
            keys=("PesoLote", "Peso Lote", "PesoRecebido", "Peso Recebido", "Peso", "Quantidade"),
        )

        rows.append(
            {
                "Lote": _first_value(base, entrada, saida, keys=("Lote", "Lotes", "LoteColetado", "LoteRef")),
                "NF": nf,
                "Nome Cliente": cliente_nome or cliente_cnpj,
                "Produto": _first_value(base, entrada, keys=("Produto", "Codigo Produto", "Código Produto")),
                "Material": _first_value(base, entrada, keys=("Material", "Código", "Codigo")),
                "Descricao Material": _first_value(
                    base,
                    entrada,
                    keys=("Desc.Material", "Descrição Material", "Descricao Material", "Descrição"),
                ),
                "Status Fiscal": _first_value(
                    base,
                    nfe_row,
                    keys=("Status Fiscal", "StatusFiscal", "Tipo NF", "Modelo Fiscal"),
                ),
                "Tipo Estoque": _tipo_estoque(base, nfe_row),
                "Peso Atual": "0" if escoado else peso_recebido,
                "Peso Recebido": peso_recebido,
                "Status Operacional": _status_operacional(base, entrada, saida, escoado=escoado),
                "Localizacao Atual": localizacao,
                "Carregamento": _first_value(entrada, base, saida, keys=("Carregamento", "TransporteSaida", "Transporte")),
                "Transporte Entrada": _first_value(
                    entrada,
                    base,
                    nfe_row,
                    keys=("TransporteId", "TransporteEntrada", "Transporte de Entrada", "Descarga", "Transporte"),
                ),
                "Transporte Saida": _first_value(saida, entrada, keys=("TransporteId", "TransporteSaida", "Transporte")),
                "Data Recebimento": _first_value(
                    entrada,
                    nfe_row,
                    base,
                    keys=("DataHora", "DataDeRecebimento", "Data Recepção", "Data de Recebimento", "Data Faturamento"),
                ),
                "Data Expedicao": _first_value(saida, nfe_row, keys=("DataHora", "Data de expedição", "Data de Expedição")),
                "Avariado": _first_value(entrada, base, keys=("Avariado", "Avaria")),
                "Ultimo Evento": "Saida" if escoado else ("Recepcao" if entrada else "SAP"),
                "SapRef": _first_value(base, entrada, keys=("Row Id", "SapRef", "_Id")),
            }
        )

    rows.sort(key=lambda row: str(row.get("Lote") or ""))
    return rows


def _index_many(rows: list[dict[str, Any]], columns: tuple[str, ...]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for row in rows:
        for column in columns:
            key = str(row.get(column) or "").strip()
            if key and key not in result:
                result[key] = row
    return result


def _event_rows(rows: list[dict[str, Any]], expected: str) -> list[dict[str, Any]]:
    return [
        row
        for row in rows
        if str(row.get("TipoEvento") or "").strip().casefold() == expected
    ]


def _index_label(
    rows: list[dict[str, Any]],
    *,
    keys: tuple[str, ...],
    labels: tuple[str, ...],
) -> dict[str, str]:
    result: dict[str, str] = {}
    for row in rows:
        label = _first_value(row, keys=labels)
        if not label:
            continue
        for key_column in keys:
            key = str(row.get(key_column) or "").strip()
            if key:
                result[key] = str(label)
    return result


def _newest_by(
    rows: list[dict[str, Any]],
    key_getter: Callable[[dict[str, Any]], str],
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


def _entry_for_lote(
    entrada: dict[str, Any],
    base: dict[str, Any],
    entradas_by_key: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    for column in ("NFEVigente", "NFE", "NF", "Key", "Row Id"):
        value = str(entrada.get(column) or base.get(column) or "").strip()
        if value and value in entradas_by_key:
            return entradas_by_key[value]
    return {}


def _lote_key(row: dict[str, Any]) -> str:
    return str(
        row.get("Lote")
        or row.get("Lotes")
        or row.get("LoteColetado")
        or row.get("LoteRef")
        or ""
    ).strip()


def _first_value(*rows: dict[str, Any], keys: tuple[str, ...]) -> Any:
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


def _is_truthy(value: Any) -> bool:
    text = str(value or "").strip().lower()
    return text in {"true", "1", "sim", "yes", "y", "x", "escoada", "escoado", "expedido"}


def _status_operacional(
    base: dict[str, Any],
    entrada: dict[str, Any],
    saida: dict[str, Any],
    *,
    escoado: bool,
) -> str:
    if escoado:
        return "Expedido"
    status = _first_value(entrada, base, keys=("StatusOperacional", "Status", "Situacao", "Situação"))
    if status:
        return str(status)
    if entrada:
        return "Recebido"
    if base:
        return "SAP"
    return ""


def _tipo_estoque(base: dict[str, Any], nota: dict[str, Any]) -> str:
    fiscal = str(
        _first_value(
            base,
            nota,
            keys=("Status Fiscal", "StatusFiscal", "Tipo NF", "Modelo Fiscal"),
        )
        or ""
    ).strip().casefold()
    if fiscal == "ag" or "armaz" in fiscal:
        return "Armazem"
    return "Venda"
