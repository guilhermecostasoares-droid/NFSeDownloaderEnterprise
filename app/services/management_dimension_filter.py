"""Filtros dimensionais da gestão (modelo, grupo, tag)."""

from __future__ import annotations

EMPTY_MODEL_LABELS = {"(sem modelo)", "(vazio)"}
EMPTY_GROUP_LABELS = {"(sem grupo)", "(vazio)"}
EMPTY_TAG_LABELS = {"(sem tag)", "(vazio)"}


def append_dimension_filters(where: list[str], parameters: list, filters: dict) -> None:
    model = str(filters.get("model") or "").strip()
    if model:
        if model in EMPTY_MODEL_LABELS:
            where.append("NULLIF(TRIM(model), '') IS NULL")
        else:
            where.append("TRIM(model) = ?")
            parameters.append(model)

    group = str(filters.get("management_group") or "").strip()
    if group:
        if group in EMPTY_GROUP_LABELS:
            where.append("NULLIF(TRIM(management_group), '') IS NULL")
        else:
            where.append("TRIM(management_group) = ?")
            parameters.append(group)

    tag = str(filters.get("management_tag") or "").strip()
    if tag:
        if tag in EMPTY_TAG_LABELS:
            where.append("NULLIF(TRIM(management_tag), '') IS NULL")
        else:
            where.append("TRIM(management_tag) = ?")
            parameters.append(tag)
