"""Helpers para formatar linhas/células no estilo AppSheet."""

from __future__ import annotations

from typing import Any

from PySide6.QtGui import QColor

from app.services.appsheet.appsheet_manifest import TableDefinition
from app.services.appsheet.column_types import (
    AppSheetType,
    color_hex_for_value,
    format_display_value,
    sort_key_for_value,
)


def format_table_matrix(
    table: TableDefinition | None,
    rows: list[dict],
    columns: list[str],
) -> tuple[list[list[str]], list[list[Any]], list[list[QColor | None]]]:
    """Retorna (display, sort_keys, backgrounds) para DataTable."""
    display_rows: list[list[str]] = []
    sort_rows: list[list[Any]] = []
    backgrounds: list[list[QColor | None]] = []
    for row in rows:
        display: list[str] = []
        sorts: list[Any] = []
        colors: list[QColor | None] = []
        for name in columns:
            column = table.column(name) if table is not None else None
            type_info = column.resolved_type() if column is not None else None
            raw = row.get(f"__display__{name}", row.get(name, ""))
            display.append(format_display_value(raw, type_info))
            sorts.append(sort_key_for_value(raw, type_info))
            bg = None
            if type_info and type_info.appsheet_type == AppSheetType.COLOR:
                hex_color = color_hex_for_value(raw)
                if hex_color:
                    bg = QColor(hex_color)
            colors.append(bg)
        display_rows.append(display)
        sort_rows.append(sorts)
        backgrounds.append(colors)
    return display_rows, sort_rows, backgrounds
