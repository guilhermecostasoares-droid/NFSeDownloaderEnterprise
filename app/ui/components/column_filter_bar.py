"""Barra de filtros por coluna (combos) para grades do Terminal."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QWidget,
)


class ColumnFilterBar(QFrame):
    """Filtros principais: um QComboBox por coluna configurada."""

    filters_changed = Signal()
    VALUE_SCAN_LIMIT = 1200
    MAX_VALUES_PER_FILTER = 180

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("FilterPanel")
        self._combos: dict[str, QComboBox] = {}
        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(10, 8, 10, 8)
        self._layout.setSpacing(8)
        self._title = QLabel("Filtros")
        self._title.setObjectName("FilterPanelTitle")
        self._layout.addWidget(self._title)
        self._apply_button = QPushButton("Aplicar filtros")
        self._apply_button.setObjectName("AppSheetPrimaryButton")
        self._apply_button.clicked.connect(self.filters_changed.emit)
        self._clear_button = QPushButton("Limpar")
        self._clear_button.clicked.connect(self.clear_filters)
        self._layout.addStretch()
        self._layout.addWidget(self._apply_button)
        self._layout.addWidget(self._clear_button)
        self.hide()

    def set_columns(self, columns: list[str]):
        """Recria combos para as colunas informadas."""
        # Remove combos antigos (mantém título e limpar)
        for combo in list(self._combos.values()):
            self._layout.removeWidget(combo)
            combo.deleteLater()
        self._combos.clear()

        insert_at = 1  # após o título
        for column in columns:
            combo = QComboBox()
            combo.setMinimumWidth(140)
            combo.setMaximumWidth(220)
            combo.addItem(f"{column}: (todos)", "")
            combo.currentIndexChanged.connect(self._mark_pending)
            self._combos[column] = combo
            self._layout.insertWidget(insert_at, combo)
            insert_at += 1

        if columns:
            self.show()
        else:
            self.hide()

    def populate_values(self, rows: list[dict]):
        """Preenche opções distintas a partir das linhas carregadas."""
        from app.services.appsheet.grouping import is_date_like_column
        from app.services.appsheet.schedule_service import parse_appsheet_datetime

        for column, combo in self._combos.items():
            current = combo.currentData()
            sample = rows[: self.VALUE_SCAN_LIMIT]
            raw_values = {
                str(row.get(column) or "").strip()
                for row in sample
                if str(row.get(column) or "").strip()
            }
            if is_date_like_column(column):
                def date_sort_key(item: str):
                    parsed = parse_appsheet_datetime(item)
                    return (0, parsed) if parsed is not None else (1, item.lower())

                values = sorted(raw_values, key=date_sort_key, reverse=True)
            else:
                values = sorted(raw_values, key=lambda item: item.lower())
            combo.blockSignals(True)
            combo.clear()
            combo.addItem(f"{column}: (todos)", "")
            for value in values[: self.MAX_VALUES_PER_FILTER]:
                label = value if len(value) <= 48 else value[:45] + "..."
                combo.addItem(label, value)
            index = combo.findData(current or "")
            combo.setCurrentIndex(index if index >= 0 else 0)
            combo.blockSignals(False)

    def selected_filters(self) -> dict[str, str]:
        return {
            column: str(combo.currentData() or "")
            for column, combo in self._combos.items()
            if combo.currentData() not in (None, "")
        }

    def clear_filters(self):
        for combo in self._combos.values():
            combo.blockSignals(True)
            combo.setCurrentIndex(0)
            combo.blockSignals(False)
        self.filters_changed.emit()

    def _mark_pending(self):
        self._apply_button.setText("Aplicar filtros")
        self._apply_button.setProperty("pending", True)

    def apply_to_rows(self, rows: list[dict]) -> list[dict]:
        filters = self.selected_filters()
        if not filters:
            return list(rows)
        result = []
        for row in rows:
            if all(str(row.get(column) or "").strip() == value for column, value in filters.items()):
                result.append(row)
        return result
