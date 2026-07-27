"""Visao canonica de transportes do Terminal Expedire."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

TRANSPORTES_TERMINAL_TABLE = "Transportes Terminal"

TRANSPORTES_TERMINAL_COLUMNS: tuple[str, ...] = (
    "TransporteId",
    "Transporte",
    "Operacoes",
    "Status Transporte",
    "Status Operacional",
    "Data Prevista",
    "Data Inicio",
    "Data Fim",
    "Motorista",
    "CPF Motorista",
    "Transportadora",
    "Cavalo",
    "Carreta",
    "Destino",
    "Cliente",
    "Peso",
    "Volumes",
    "Qtd Lotes",
    "Qtd NFs",
    "Qtd Saidas",
    "Ultimo Evento",
    "Fontes",
)


def build_transportes_terminal_rows(
    row_provider: Callable[[str], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    agendamentos = row_provider("Agendamentos")
    transportes = row_provider("Transportes")
    eventos_lote = row_provider("Eventos do Lote")
    lotes_operacionais = row_provider("Lotes Operacionais")
    transportes_lote = row_provider("Transportes do Lote")

    records: dict[str, dict[str, Any]] = {}


    for row in transportes:
        key = _transport_key(row, extra_keys=("TransporteId", "NumeroTransporte"))
        if not key:
            continue
        target = _record(records, key, row)
        _merge_base(
            target,
            row,
            operacao=_first(row, "TipoOperacao") or "Transporte",
            fonte="Transportes",
            status_keys=("Status",),
            date_start_keys=("DataPrevista", "DataAgendamento"),
            date_begin_keys=("InicioOperacao",),
            date_end_keys=("FimOperacao",),
        )

    for row in agendamentos:
        key = _transport_key(row)
        if not key:
            continue
        target = _record(records, key, row)
        _merge_base(
            target,
            row,
            operacao="Carregamento",
            fonte="Agendamentos",
            status_keys=("Status",),
            date_start_keys=("Data/Hora", "Data Agendamento", "Data prevista"),
            date_begin_keys=("Início Carregamento", "Início"),
            date_end_keys=("Final Carregamento",),
        )

    lotes_by_id = {
        str(row.get("LoteId") or row.get("Lote") or "").strip(): row
        for row in lotes_operacionais
        if str(row.get("LoteId") or row.get("Lote") or "").strip()
    }
    for row in transportes_lote:
        key = _first(row, "TransporteId", "NumeroTransporte", "Transporte")
        if not key:
            continue
        lot = lotes_by_id.get(str(row.get("LoteId") or row.get("Lote") or "").strip(), {})
        target = _record(records, key, row)
        _add_set_value(target, "_lotes", _first(row, "Lote", "LoteId") or _first(lot, "Lote", "LoteId"))
        _add_set_value(target, "_nfs", _first(row, "NFAtual", "NotaFiscal", "NotaFiscalId") or _first(lot, "NFAtual", "NotaFiscalAtualId"))
        _add_source(target, "Transportes do Lote")
        _put_if_blank(target, "Cliente", _first(row, "NomeCliente", "Cliente") or _first(lot, "NomeCliente", "Cliente"))
        _put_if_blank(target, "Peso", _first(row, "Peso", "PesoAtual") or _first(lot, "PesoAtual", "PesoRecebido"))
        _put_if_blank(target, "Status Operacional", _first(row, "StatusOperacional") or _first(lot, "StatusOperacional"))

    for row in eventos_lote:
        key = _transport_key(row)
        if not key:
            continue
        target = _record(records, key, row)
        event_type = _first(row, "Tipo Evento", "TipoEvento") or "Evento do Lote"
        _add_set_value(target, "_operacoes", event_type)
        _add_source(target, "Eventos do Lote")
        _add_set_value(target, "_lotes", _first(row, "Lote", "LoteId"))
        _add_set_value(target, "_nfs", _first(row, "NF", "NotaFiscalId"))
        _add_set_value(target, "_saidas", _first(row, "EventoId"))
        _put_if_blank(target, "Peso", _first(row, "Peso"))
        _put_if_blank(target, "Status Operacional", _first(row, "Status"))
        _put_if_blank(target, "Ultimo Evento", event_type)

    output: list[dict[str, Any]] = []
    for row in records.values():
        row["Operacoes"] = ", ".join(sorted(row.pop("_operacoes", set())))
        row["Fontes"] = ", ".join(sorted(row.pop("_fontes", set())))
        row["Qtd Lotes"] = str(len(row.pop("_lotes", set()) or []))
        row["Qtd NFs"] = str(len(row.pop("_nfs", set()) or []))
        row["Qtd Saidas"] = str(len(row.pop("_saidas", set()) or []))
        if not row.get("Ultimo Evento"):
            row["Ultimo Evento"] = _ultimo_evento(row)
        output.append({column: row.get(column, "") for column in TRANSPORTES_TERMINAL_COLUMNS})

    output.sort(key=lambda item: (str(item.get("Data Prevista") or ""), str(item.get("Transporte") or "")), reverse=True)
    return output


def _record(records: dict[str, dict[str, Any]], key: str, source: dict[str, Any]) -> dict[str, Any]:
    if key not in records:
        records[key] = {
            "TransporteId": key,
            "Transporte": _first(source, "Transporte") or key,
            "_operacoes": set(),
            "_fontes": set(),
            "_lotes": set(),
            "_nfs": set(),
            "_saidas": set(),
        }
    return records[key]


def _merge_base(
    target: dict[str, Any],
    row: dict[str, Any],
    *,
    operacao: str,
    fonte: str,
    status_keys: tuple[str, ...],
    date_start_keys: tuple[str, ...],
    date_begin_keys: tuple[str, ...],
    date_end_keys: tuple[str, ...],
) -> None:
    _add_set_value(target, "_operacoes", operacao)
    _add_source(target, fonte)
    _put_if_blank(target, "Status Transporte", _first(row, *status_keys))
    _put_if_blank(target, "Status Operacional", _first(row, "Status", "Status do transporte", "Disponibilidade"))
    _put_if_blank(target, "Data Prevista", _first(row, *date_start_keys))
    _put_if_blank(target, "Data Inicio", _first(row, *date_begin_keys))
    _put_if_blank(target, "Data Fim", _first(row, *date_end_keys))
    _put_if_blank(target, "Motorista", _first(row, "Nome Motorista", "Motorista"))
    _put_if_blank(target, "CPF Motorista", _first(row, "CPF Motorista", "CNH", "CNH Motorista", "Motorista"))
    _put_if_blank(target, "Transportadora", _first(row, "Transportadora"))
    _put_if_blank(target, "Cavalo", _first(row, "Cavalo"))
    _put_if_blank(target, "Carreta", _first(row, "Carreta 1", "Carreta"))
    _put_if_blank(target, "Destino", _first(row, "Destino", "Destinatário"))
    _put_if_blank(target, "Cliente", _first(row, "Clientes", "Destinatário"))
    _put_if_blank(target, "Peso", _first(row, "Peso transporte", "Peso", "Peso Notas Fiscais"))
    _put_if_blank(target, "Volumes", _first(row, "Volumes"))
    _put_if_blank(target, "Ultimo Evento", operacao)


def _transport_key(row: dict[str, Any], extra_keys: tuple[str, ...] = ()) -> str:
    for key in ("Transporte", *extra_keys, "_Id", "Chave"):
        value = str(row.get(key) or "").strip()
        if value:
            return value
    return ""


def _first(row: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        value = row.get(key)
        if value not in (None, ""):
            return value
    return ""


def _put_if_blank(row: dict[str, Any], column: str, value: Any) -> None:
    if value in (None, ""):
        return
    if row.get(column) in (None, ""):
        row[column] = value


def _add_set_value(row: dict[str, Any], column: str, value: Any) -> None:
    if value in (None, ""):
        return
    row.setdefault(column, set()).add(str(value).strip())


def _add_source(row: dict[str, Any], source: str) -> None:
    _add_set_value(row, "_fontes", source)


def _ultimo_evento(row: dict[str, Any]) -> str:
    operacoes = row.get("_operacoes") or set()
    for candidate in ("Saida", "saida", "Carregamento", "Entrada", "entrada"):
        if candidate in operacoes:
            return candidate
    return ""
