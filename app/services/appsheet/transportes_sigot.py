"""Visao canonica de transportes para SIGOT/Expedire."""

from __future__ import annotations

from typing import Any, Callable

TRANSPORTES_SIGOT_TABLE = "Transportes SIGOT"

TRANSPORTES_SIGOT_COLUMNS: tuple[str, ...] = (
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
    "Localizacao Fila",
    "Ultimo Evento",
    "Fontes",
)


def build_transportes_sigot_rows(
    row_provider: Callable[[str], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    agendamentos = row_provider("Agendamentos")
    descargas = row_provider("Descarga")
    fila = row_provider("Fila")
    base_lotes = row_provider("Base de Lotes")
    entrada_lotes = row_provider("Entrada de lotes")
    entradas = row_provider("Entradas")
    coletas = row_provider("Coleta Saída")

    records: dict[str, dict[str, Any]] = {}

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

    for row in descargas:
        key = _transport_key(row)
        if not key:
            continue
        target = _record(records, key, row)
        _merge_base(
            target,
            row,
            operacao="Descarga",
            fonte="Descarga",
            status_keys=("Status do transporte", "Status"),
            date_start_keys=("Data/Hora", "Data da descarga", "Horário"),
            date_begin_keys=("Início Carregamento",),
            date_end_keys=("Final Carregamento",),
        )

    for row in fila:
        key = _transport_key(row)
        if not key:
            continue
        target = _record(records, key, row)
        _merge_base(
            target,
            row,
            operacao="Fila",
            fonte="Fila",
            status_keys=("Status", "Situação par marcação"),
            date_start_keys=("Data/Hora Disponibilidade", "Data e Hora marcação"),
            date_begin_keys=("Data e Hora loger",),
            date_end_keys=("Data e Hora Liberação da documentação",),
        )
        _put_if_blank(target, "Localizacao Fila", _first(row, "Localização inicial", "Local de Carregamento"))

    for row in base_lotes:
        key = _transport_key(row, extra_keys=("Descarga",))
        if not key:
            continue
        target = _record(records, key, row)
        _add_set_value(target, "_lotes", _first(row, "Lote"))
        _add_set_value(target, "_nfs", _first(row, "Número NF", "Documento", "Row Id NF"))
        _add_source(target, "Base de Lotes")
        _put_if_blank(target, "Cliente", _first(row, "Nome Cliente", "Cliente"))
        _put_if_blank(target, "Peso", _first(row, "Quantidade", "Peso Corrigido"))
        _put_if_blank(target, "Status Operacional", _first(row, "Status Nf", "Escoada?", "Bloqueado"))

    for row in entrada_lotes:
        key = _transport_key(row, extra_keys=("Carregamento", "TransporteEntrada"))
        if not key:
            continue
        target = _record(records, key, row)
        _add_set_value(target, "_lotes", _first(row, "Lotes", "LoteColetado"))
        _add_set_value(target, "_nfs", _first(row, "NF", "NFEVigente", "NFE"))
        _add_source(target, "Entrada de lotes")
        _put_if_blank(target, "Cliente", _first(row, "ClienteNF", "Cliente", "Destinatario"))
        _put_if_blank(target, "Peso", _first(row, "PesoLote"))
        _put_if_blank(target, "Status Operacional", _first(row, "Status", "Situacao", "StatusFiscalAtual"))

    for row in entradas:
        key = _transport_key(row, extra_keys=("Carregamento", "Transporte de Entrada"))
        if not key:
            continue
        target = _record(records, key, row)
        _add_set_value(target, "_nfs", _first(row, "NF", "Row Id", "Key"))
        _add_source(target, "Entradas")
        _put_if_blank(target, "Cliente", _first(row, "Nome Cliente", "Cliente"))
        _put_if_blank(target, "Peso", _first(row, "Peso Nf-e"))
        _put_if_blank(target, "Volumes", _first(row, "Volumes"))

    for row in coletas:
        key = _transport_key(row, extra_keys=("Transporte de Entrada",))
        if not key:
            continue
        target = _record(records, key, row)
        _add_set_value(target, "_saidas", _first(row, "Chave", "Lotes"))
        _add_set_value(target, "_lotes", _first(row, "Lotes", "LoteRef"))
        _add_source(target, "Coleta Saída")
        _put_if_blank(target, "Peso", _first(row, "Peso Lote"))
        _put_if_blank(target, "Ultimo Evento", "Saida")

    output: list[dict[str, Any]] = []
    for row in records.values():
        row["Operacoes"] = ", ".join(sorted(row.pop("_operacoes", set())))
        row["Fontes"] = ", ".join(sorted(row.pop("_fontes", set())))
        row["Qtd Lotes"] = str(len(row.pop("_lotes", set()) or []))
        row["Qtd NFs"] = str(len(row.pop("_nfs", set()) or []))
        row["Qtd Saidas"] = str(len(row.pop("_saidas", set()) or []))
        if not row.get("Ultimo Evento"):
            row["Ultimo Evento"] = _ultimo_evento(row)
        output.append({column: row.get(column, "") for column in TRANSPORTES_SIGOT_COLUMNS})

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
    for candidate in ("Fila", "Carregamento", "Descarga"):
        if candidate in operacoes:
            return candidate
    return ""
