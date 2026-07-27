"""Defaults operacionais para formularios do Terminal Expedire."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from app.services.appsheet.appsheet_manifest import TableDefinition
from app.services.appsheet.column_types import AppSheetType

NOW_DATETIME_COLUMNS = {
    "datahora",
    "data/hora",
    "data e hora",
    "data abertura",
    "data conclusao",
    "data submissao",
    "data inspeção",
    "data inspecao",
    "ultima conferencia",
    "xmlimportadoem",
}
NOW_DATE_COLUMNS = {
    "data",
    "data cadastro",
    "data recepção",
    "data recepcao",
    "data de recebimento",
    "dataderecebimento",
    "data emissão",
    "data emissao",
}
USER_COLUMNS = {
    "usuario",
    "usuarioid",
    "user",
    "useratual",
    "operador",
    "operadorid",
    "conferente",
    "conferenteid",
    "responsavel",
    "responsável",
    "responsavelid",
    "solicitante",
    "criadopor",
    "atualizadopor",
}


def apply_initial_defaults(
    table: TableDefinition,
    values: dict[str, Any] | None,
    current_user: dict[str, Any] | None,
) -> dict[str, Any]:
    result = dict(values or {})
    user = current_user or {}
    now = datetime.now()
    for column in table.columns:
        if result.get(column.name) not in (None, ""):
            continue
        info = column.resolved_type()
        normalized = _normalize(column.name)
        if info.appsheet_type == AppSheetType.DATETIME and _is_now_column(normalized):
            result[column.name] = now.strftime("%d/%m/%Y %H:%M:%S")
            continue
        if info.appsheet_type == AppSheetType.DATE and normalized in NOW_DATE_COLUMNS:
            result[column.name] = now.strftime("%d/%m/%Y")
            continue
        if normalized in USER_COLUMNS:
            user_value = _user_value_for_column(column.name, info.appsheet_type, user)
            if user_value:
                result[column.name] = user_value
            continue
        if normalized == "filial":
            result[column.name] = _first(user, "filial", "Filial", "branch") or "TSG - JML"
            continue
        if normalized == "status" and column.enum_values:
            result[column.name] = _preferred_status(column.enum_values)
    return result


def is_auto_managed_column(table: TableDefinition, column_name: str) -> bool:
    column = table.column(column_name)
    if column is None:
        return False
    normalized = _normalize(column_name)
    info = column.resolved_type()
    if normalized in USER_COLUMNS or normalized == "filial":
        return True
    if info.appsheet_type == AppSheetType.DATETIME and _is_now_column(normalized):
        return True
    return info.appsheet_type == AppSheetType.DATE and normalized in NOW_DATE_COLUMNS


def _is_now_column(normalized: str) -> bool:
    return normalized in NOW_DATETIME_COLUMNS or normalized.endswith("em")


def _user_value_for_column(column_name: str, appsheet_type: AppSheetType, user: dict[str, Any]) -> str:
    normalized = _normalize(column_name)
    if appsheet_type == AppSheetType.REF or normalized.endswith("id"):
        return _first(user, "CPF", "cpf", "id", "username", "email")
    if "email" in normalized:
        return _first(user, "email", "Email")
    return _first(user, "name", "Nome", "username", "Usuario", "Usuário", "email")


def _preferred_status(options: tuple[str, ...]) -> str:
    normalized = {_normalize(option): option for option in options}
    for key in ("aberto", "ativo", "pendente", "rascunho", "concluido"):
        if key in normalized:
            return normalized[key]
    return options[0] if options else ""


def _first(source: dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = source.get(key)
        if value not in (None, ""):
            return str(value).strip()
    return ""


def _normalize(value: str) -> str:
    text = str(value or "").strip().casefold()
    text = re.sub(r"\s+", " ", text)
    return text
