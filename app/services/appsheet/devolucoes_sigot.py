"""Workflow canonico de devolucoes para SIGOT/Expedire."""

from __future__ import annotations

from typing import Any, Callable

DEVOLUCOES_SIGOT_TABLE = "Devolucoes SIGOT"

DEVOLUCOES_SIGOT_COLUMNS: tuple[str, ...] = (
    "DevolucaoId",
    "Lote",
    "SapRef",
    "NF",
    "NFEDevolutiva",
    "Cliente",
    "Nome Cliente",
    "Transporte",
    "Data",
    "Status",
    "Origem",
    "Motivo",
    "Observacao",
)


def build_devolucoes_sigot_rows(
    row_provider: Callable[[str], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    sap_by_lote = _sap_index(row_provider("Base de Lotes"))
    clientes = _clientes(row_provider("Clientes"))

    for row in row_provider("Entrada de lotes"):
        data = _first(row, "DataDevolucao", "Data Devolucao", "Data de devolucao")
        nfe_devolutiva = _first(row, "NFEDevolutiva", "NFE Devolutiva", "NFDevolutiva")
        if not data and not nfe_devolutiva:
            continue
        rows.append(
            _row(
                row,
                origem="Entrada de lotes",
                sap_by_lote=sap_by_lote,
                clientes=clientes,
                data=data,
                nfe_devolutiva=nfe_devolutiva,
                status="Devolucao",
            )
        )

    for table_name in ("Devolucoes", "Devoluções", "Solicitações de Devoluções", "Devoluções solicitadas", "Registro devolutivo"):
        for source in row_provider(table_name):
            lote = _lote(source)
            nfe_devolutiva = _first(source, "NFEDevolutiva", "NFDevolutiva", "NFE", "NF")
            status = _first(source, "Status", "Situacao", "Situação") or "Devolucao"
            if not lote and not nfe_devolutiva:
                continue
            rows.append(
                _row(
                    source,
                    origem=table_name,
                    sap_by_lote=sap_by_lote,
                    clientes=clientes,
                    data=_first(source, "Data", "DataDevolucao", "Data de solicitação", "DataSolicitacao"),
                    nfe_devolutiva=nfe_devolutiva,
                    status=status,
                )
            )

    unique: dict[str, dict[str, Any]] = {}
    for row in rows:
        unique.setdefault(str(row["DevolucaoId"]), row)
    result = list(unique.values())
    result.sort(key=lambda item: (str(item.get("Lote") or ""), str(item.get("Data") or "")))
    return result


def _row(
    source: dict[str, Any],
    *,
    origem: str,
    sap_by_lote: dict[str, str],
    clientes: dict[str, str],
    data: Any,
    nfe_devolutiva: Any,
    status: Any,
) -> dict[str, Any]:
    lote = _lote(source)
    cliente = str(_first(source, "Cliente", "CNPJ", "Destinatario", "Destinatário") or "").strip()
    key = _first(source, "Chave", "Row ID", "Row Id", "_Id") or lote or nfe_devolutiva
    return {
        "DevolucaoId": f"{origem}:{key}",
        "Lote": lote,
        "SapRef": _first(source, "SapRef") or sap_by_lote.get(lote, ""),
        "NF": _first(source, "NF", "NFE", "NFEVigente"),
        "NFEDevolutiva": nfe_devolutiva,
        "Cliente": cliente,
        "Nome Cliente": _first(source, "Nome Cliente", "NomeCliente") or clientes.get(cliente, ""),
        "Transporte": _first(source, "Transporte", "Carregamento", "TransporteEntrada"),
        "Data": data,
        "Status": status,
        "Origem": origem,
        "Motivo": _first(source, "Motivo", "Anomalia", "MotivosAnomalias", "Tipo de Avaria"),
        "Observacao": _first(source, "Observacao", "Observações", "Observacoes", "Obs"),
    }


def _sap_index(rows: list[dict[str, Any]]) -> dict[str, str]:
    result: dict[str, str] = {}
    for row in rows:
        lote = _lote(row)
        sap_ref = _first(row, "Row Id", "SapRef", "_Id")
        if lote and sap_ref and lote not in result:
            result[lote] = str(sap_ref)
    return result


def _clientes(rows: list[dict[str, Any]]) -> dict[str, str]:
    result: dict[str, str] = {}
    for row in rows:
        key = str(_first(row, "CNPJ", "CLIENTE", "Cliente") or "").strip()
        name = str(_first(row, "CLIENTE", "Nome", "Nome Cliente") or "").strip()
        if key and name:
            result[key] = name
    return result


def _lote(row: dict[str, Any]) -> str:
    return str(_first(row, "Lote", "Lotes", "LoteColetado", "LoteRef") or "").strip()


def _first(row: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        value = row.get(key)
        if value not in (None, ""):
            return value
    return ""
