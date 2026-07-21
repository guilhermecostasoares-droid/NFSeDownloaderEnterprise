"""Agrupamento e ordenação por data (Ano / Mês / Dia) para views AppSheet."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from app.services.appsheet.column_types import (
    AppSheetType,
    ColumnTypeInfo,
    sort_key_for_value,
)
from app.services.appsheet.schedule_service import parse_appsheet_datetime

GroupGranularity = Literal["none", "day", "month", "year", "raw"]

DATE_LIKE_TYPES = frozenset({AppSheetType.DATE, AppSheetType.DATETIME})

# Colunas de data preferidas para ordenação / agrupamento padrão
PREFERRED_DATE_COLUMNS: tuple[str, ...] = (
    "Data/Hora",
    "CampoLivre2",
    "Data Agendamento",
    "Data prevista",
    "Data da descarga",
    "CampoLivre1",
    "Data de Carregamento",
    "Data de entrega",
    "Data inicial",
    "Data Final",
    "Data Final",
    "Hora Chegada",
    "Data Recepção",
    "DataDeRecebimento",
    "Data de expedição",
    "Data",
)


def is_date_like_column(name: str, type_info: ColumnTypeInfo | None = None) -> bool:
    if type_info and type_info.appsheet_type in DATE_LIKE_TYPES:
        return True
    lowered = name.strip().lower()
    if lowered in {c.lower() for c in PREFERRED_DATE_COLUMNS}:
        return True
    if lowered.startswith("campo livre") or lowered.startswith("campolivre"):
        return True
    if "data" in lowered or "hora" in lowered:
        return True
    return False


def pick_default_date_column(
    columns: list[str],
    table_def=None,
) -> str | None:
    available = set(columns)
    for name in PREFERRED_DATE_COLUMNS:
        if name in available:
            return name
    for name in columns:
        type_info = None
        if table_def is not None:
            column = table_def.column(name)
            type_info = column.resolved_type() if column is not None else None
        if is_date_like_column(name, type_info):
            return name
    return None


def group_bucket(
    value: Any,
    granularity: GroupGranularity,
) -> tuple[str, tuple]:
    """Retorna (rótulo_exibição, chave_ordenação)."""
    if granularity in ("none", "raw"):
        text = str(value or "").strip() or "(sem valor)"
        if granularity == "raw" and " " in text and any(ch.isdigit() for ch in text):
            text = text.split(" ")[0]
        return text, (text.lower(),)

    parsed = parse_appsheet_datetime(value)
    if parsed is None:
        return "(sem data)", ("",)

    if granularity == "year":
        return str(parsed.year), (parsed.year,)
    if granularity == "month":
        months = (
            "janeiro",
            "fevereiro",
            "março",
            "abril",
            "maio",
            "junho",
            "julho",
            "agosto",
            "setembro",
            "outubro",
            "novembro",
            "dezembro",
        )
        label = f"{months[parsed.month - 1]} de {parsed.year}"
        return label, (parsed.year, parsed.month)
    # day
    label = parsed.strftime("%d/%m/%Y")
    return label, (parsed.year, parsed.month, parsed.day)


def sort_rows(
    rows: list[dict[str, Any]],
    column: str | None,
    *,
    table_def=None,
    ascending: bool = True,
) -> list[dict[str, Any]]:
    if not column:
        return list(rows)
    type_info = None
    if table_def is not None:
        col = table_def.column(column)
        type_info = col.resolved_type() if col is not None else None
    if type_info is None and is_date_like_column(column):
        type_info = ColumnTypeInfo(AppSheetType.DATETIME)

    def key_fn(row: dict[str, Any]):
        raw = row.get(column)
        key = sort_key_for_value(raw, type_info)
        if key is None:
            # Vazio no fim
            return (1, "")
        if isinstance(key, datetime):
            return (0, key)
        if isinstance(key, date):
            return (0, datetime(key.year, key.month, key.day))
        if isinstance(key, (int, float)):
            return (0, key)
        return (0, str(key).lower())

    return sorted(rows, key=key_fn, reverse=not ascending)


def build_groups(
    rows: list[dict[str, Any]],
    group_column: str,
    granularity: GroupGranularity,
) -> list[tuple[str, list[dict[str, Any]]]]:
    """Lista de (rótulo, linhas) ordenada do mais recente para o mais antigo."""
    buckets: dict[tuple, list[dict[str, Any]]] = {}
    labels: dict[tuple, str] = {}
    for row in rows:
        label, sort_key = group_bucket(row.get(group_column), granularity)
        buckets.setdefault(sort_key, []).append(row)
        labels[sort_key] = label
    ordered_keys = sorted(buckets.keys(), reverse=True)
    return [(labels[key], buckets[key]) for key in ordered_keys]
