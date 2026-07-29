"""Widgets reutilizaveis para dashboards BI (estilo Looker / Data Studio)."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.services.appsheet.bi_dashboard_service import format_peso
from app.ui.components.filter_multi_select import FilterMultiSelect

STATUS_COLORS = (
    "#155E75",
    "#B45309",
    "#e74c3c",
    "#0F3F4F",
    "#155E75",
    "#9b59b6",
    "#B45309",
    "#1abc9c",
    "#7f8c8d",
)


class BiDonutChart(QWidget):
    """Grafico de rosca simples (sem dependencia de QtCharts)."""

    def __init__(self, title: str = "Status", parent=None):
        super().__init__(parent)
        self._title = title
        self._slices: list[dict[str, Any]] = []
        self.setMinimumSize(220, 220)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(240)

    def set_title(self, title: str) -> None:
        self._title = str(title or "Status")
        self.update()

    def set_slices(self, slices: list[dict[str, Any]]) -> None:
        self._slices = list(slices or [])
        self.update()

    def paintEvent(self, event) -> None:  # noqa: N802
        del event
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)

        rect = self.rect().adjusted(8, 28, -8, -8)
        side = min(rect.width(), rect.height())
        chart = QRectF(
            rect.center().x() - side / 2,
            rect.center().y() - side / 2,
            side,
            side,
        )

        painter.setPen(Qt.NoPen)
        painter.setFont(QFont(self.font().family(), 11, QFont.Bold))
        painter.setPen(QColor("#18212F"))
        painter.drawText(QRectF(0, 4, self.width(), 22), Qt.AlignCenter, self._title)
        painter.setPen(Qt.NoPen)

        total = sum(float(item.get("peso") or item.get("value") or 0) for item in self._slices)
        if total <= 0:
            painter.setBrush(QColor("#E0F2FE"))
            painter.drawEllipse(chart)
            painter.setBrush(QColor("white"))
            hole = chart.adjusted(side * 0.28, side * 0.28, -side * 0.28, -side * 0.28)
            painter.drawEllipse(hole)
            painter.setPen(QColor("#7a8699"))
            painter.drawText(chart, Qt.AlignCenter, "Sem dados")
            return

        start = 90 * 16
        for index, item in enumerate(self._slices):
            value = float(item.get("peso") or item.get("value") or 0)
            if value <= 0:
                continue
            span = int(round(-360 * 16 * (value / total)))
            color = QColor(item.get("color") or STATUS_COLORS[index % len(STATUS_COLORS)])
            painter.setBrush(color)
            painter.drawPie(chart, start, span)
            start += span

        painter.setBrush(QColor("white"))
        hole = chart.adjusted(side * 0.28, side * 0.28, -side * 0.28, -side * 0.28)
        painter.drawEllipse(hole)

        painter.setPen(QColor("#18212F"))
        painter.setFont(QFont(self.font().family(), 10, QFont.Bold))
        painter.drawText(hole, Qt.AlignCenter, f"{len(self._slices)} status")


class BiStatusChecklist(QFrame):
    """Resumo por status com checkboxes (filtra o dashboard)."""

    selection_changed = Signal()

    def __init__(self, title: str = "Status", value_label: str = "Peso", parent=None):
        super().__init__(parent)
        self.setObjectName("BiStatusChecklist")
        self._value_label = value_label
        self._items: list[dict[str, Any]] = []
        self._checks: dict[str, QCheckBox] = {}

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(6)

        header = QHBoxLayout()
        title_label = QLabel(title)
        title_label.setObjectName("BiPanelTitle")
        header.addWidget(title_label, 1)
        self.value_header = QLabel(value_label)
        self.value_header.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.value_header.setObjectName("BiPanelMuted")
        header.addWidget(self.value_header)
        layout.addLayout(header)

        self.body = QVBoxLayout()
        self.body.setSpacing(4)
        layout.addLayout(self.body)

    def set_items(self, items: list[dict[str, Any]]) -> None:
        previous = set(self.selected_statuses())
        while self.body.count():
            item = self.body.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._checks.clear()
        self._items = list(items or [])

        for index, entry in enumerate(self._items):
            status = str(entry.get("status") or "")
            row = QHBoxLayout()
            check = QCheckBox(status)
            color = entry.get("color") or STATUS_COLORS[index % len(STATUS_COLORS)]
            check.setStyleSheet(f"QCheckBox {{ color: {color}; font-weight: 600; }}")
            check.blockSignals(True)
            check.setChecked(not previous or status in previous)
            check.blockSignals(False)
            check.toggled.connect(lambda _checked=False: self.selection_changed.emit())
            self._checks[status] = check
            row.addWidget(check, 1)
            peso = format_peso(float(entry.get("peso") or 0))
            value = QLabel(peso)
            value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            value.setObjectName("BiPanelMuted")
            row.addWidget(value)
            wrap = QWidget()
            wrap.setLayout(row)
            self.body.addWidget(wrap)

    def selected_statuses(self) -> list[str]:
        return [name for name, check in self._checks.items() if check.isChecked()]

    def clear_selection(self) -> None:
        for check in self._checks.values():
            check.setChecked(True)
        self.selection_changed.emit()


class BiGreenTable(QFrame):
    """Tabela com cabecalho verde estilo Looker Studio."""

    def __init__(self, title: str = "", parent=None):
        super().__init__(parent)
        self.setObjectName("BiGreenTable")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.title = QLabel(title)
        self.title.setObjectName("BiGreenTableTitle")
        self.title.setContentsMargins(12, 10, 12, 8)
        layout.addWidget(self.title)

        self.table = QTableWidget()
        self.table.setObjectName("BiGreenTableWidget")
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().hide()
        self.table.setShowGrid(True)
        self.table.setWordWrap(False)
        self.table.setFocusPolicy(Qt.NoFocus)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.table.horizontalHeader().setDefaultAlignment(Qt.AlignCenter)
        self.table.setMinimumHeight(160)
        layout.addWidget(self.table)

    def set_title(self, title: str) -> None:
        self.title.setText(title)

    def set_headers(self, headers: list[str]) -> None:
        self.table.clear()
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        self.table.setRowCount(0)

    def load_rows(self, rows: list[list[Any]], *, highlight_total: bool = True) -> None:
        self.table.setRowCount(0)
        for values in rows:
            row = self.table.rowCount()
            self.table.insertRow(row)
            is_total = highlight_total and any(
                str(value).strip().casefold().startswith("total") for value in values[:1]
            )
            for col, value in enumerate(values):
                item = QTableWidgetItem(str(value if value is not None else ""))
                item.setTextAlignment(Qt.AlignCenter)
                if is_total:
                    font = item.font()
                    font.setBold(True)
                    item.setFont(font)
                    item.setBackground(QColor("#E0F2FE"))
                self.table.setItem(row, col, item)
        self.table.resizeColumnsToContents()

    def set_max_visible_rows(self, count: int, row_height: int = 28) -> None:
        header_h = self.table.horizontalHeader().height() or 28
        self.table.setMaximumHeight(header_h + max(count, 1) * row_height + 8)


class BiFilterSidebar(QFrame):
    """Barra lateral de filtros verticais + checklist + rosca."""

    filters_changed = Signal()
    apply_requested = Signal()
    clear_requested = Signal()

    def __init__(self, title: str = "Filtros", parent=None):
        super().__init__(parent)
        self.setObjectName("BiFilterSidebar")
        self.setMinimumWidth(260)
        self.setMaximumWidth(320)

        root = QVBoxLayout(self)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(8)

        brand = QLabel("TSG · Expedire")
        brand.setObjectName("BiSidebarBrand")
        brand.setAlignment(Qt.AlignCenter)
        root.addWidget(brand)

        heading = QLabel(title)
        heading.setObjectName("BiPanelTitle")
        root.addWidget(heading)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.filters_host = QWidget()
        self.filters_layout = QVBoxLayout(self.filters_host)
        self.filters_layout.setContentsMargins(0, 0, 0, 0)
        self.filters_layout.setSpacing(8)
        self.filters_layout.addStretch(1)
        scroll.setWidget(self.filters_host)
        root.addWidget(scroll, 1)

        actions = QHBoxLayout()
        self.apply_button = QPushButton("Aplicar")
        self.apply_button.setObjectName("AppSheetPrimaryButton")
        self.apply_button.clicked.connect(self.apply_requested.emit)
        self.clear_button = QPushButton("Limpar")
        self.clear_button.clicked.connect(self.clear_requested.emit)
        actions.addWidget(self.clear_button)
        actions.addWidget(self.apply_button)
        root.addLayout(actions)

        self.status_checklist = BiStatusChecklist("Status (filtro)")
        self.status_checklist.selection_changed.connect(self.filters_changed.emit)
        root.addWidget(self.status_checklist)

        self.donut = BiDonutChart("Distribuição")
        root.addWidget(self.donut)

        self._fields: dict[str, FilterMultiSelect | Any] = {}

    def add_multi_filter(self, key: str, label: str) -> FilterMultiSelect:
        block = QVBoxLayout()
        block.setSpacing(2)
        caption = QLabel(label)
        caption.setObjectName("BiFilterLabel")
        widget = FilterMultiSelect(label)
        widget.selection_changed.connect(self.filters_changed.emit)
        block.addWidget(caption)
        block.addWidget(widget)
        # inserir antes do stretch
        index = max(0, self.filters_layout.count() - 1)
        wrap = QWidget()
        wrap.setLayout(block)
        self.filters_layout.insertWidget(index, wrap)
        self._fields[key] = widget
        return widget

    def add_text_filter(self, key: str, label: str, placeholder: str = "") -> Any:
        from PySide6.QtWidgets import QLineEdit

        block = QVBoxLayout()
        block.setSpacing(2)
        caption = QLabel(label)
        caption.setObjectName("BiFilterLabel")
        widget = QLineEdit()
        widget.setPlaceholderText(placeholder or label)
        widget.setClearButtonEnabled(True)
        widget.textChanged.connect(lambda _=None: self.filters_changed.emit())
        block.addWidget(caption)
        block.addWidget(widget)
        index = max(0, self.filters_layout.count() - 1)
        wrap = QWidget()
        wrap.setLayout(block)
        self.filters_layout.insertWidget(index, wrap)
        self._fields[key] = widget
        return widget

    def add_date_filter(self, key: str, label: str):
        from app.ui.components.advanced_filter_panel import OptionalDateEdit

        block = QVBoxLayout()
        block.setSpacing(2)
        caption = QLabel(label)
        caption.setObjectName("BiFilterLabel")
        widget = OptionalDateEdit()
        widget.dateChanged.connect(lambda _=None: self.filters_changed.emit())
        block.addWidget(caption)
        block.addWidget(widget)
        index = max(0, self.filters_layout.count() - 1)
        wrap = QWidget()
        wrap.setLayout(block)
        self.filters_layout.insertWidget(index, wrap)
        self._fields[key] = widget
        return widget

    def date_value(self, key: str):
        widget = self._fields.get(key)
        if widget is None:
            return None
        getter = getattr(widget, "date_or_none", None)
        if callable(getter):
            return getter()
        return None

    def field(self, key: str):
        return self._fields.get(key)

    def multi_values(self, key: str) -> list[str]:
        widget = self._fields.get(key)
        if isinstance(widget, FilterMultiSelect):
            return widget.selected_values()
        return []

    def text_value(self, key: str) -> str:
        widget = self._fields.get(key)
        if widget is None:
            return ""
        text = getattr(widget, "text", None)
        return str(text() if callable(text) else "").strip()

    def set_multi_options(self, key: str, values: list[str]) -> None:
        widget = self._fields.get(key)
        if isinstance(widget, FilterMultiSelect):
            widget.set_options(values)

    def clear_fields(self) -> None:
        for widget in self._fields.values():
            if isinstance(widget, FilterMultiSelect):
                widget.clear_selection()
            elif hasattr(widget, "clear"):
                widget.clear()
        self.status_checklist.clear_selection()
