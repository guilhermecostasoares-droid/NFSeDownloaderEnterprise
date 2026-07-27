"""Base compartilhada dos dashboards BI de estoque e transportes."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from app.services.appsheet.bi_dashboard_service import (
    format_peso,
    status_breakdown,
)
from app.ui.components.bi_dashboard_widgets import (
    STATUS_COLORS,
    BiFilterSidebar,
    BiGreenTable,
)
from app.ui.workers.appsheet_worker import AppSheetWorker


class BiDashboardPage(QWidget):
    """Layout Looker-like: filtros laterais + pivot + tabelas."""

    TABLE_NAME = ""
    PAGE_TITLE = "Dashboard"
    PAGE_SUBTITLE = ""
    STATUS_KEY = "Status"
    PESO_KEY = "Peso"
    CLIENTE_KEY = "Cliente"

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self._all_rows: list[dict] = []
        self._worker: AppSheetWorker | None = None
        self.setObjectName("BiDashboardPage")
        self._build_ui()
        self._wire_sidebar_filters()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)

        header = QHBoxLayout()
        titles = QVBoxLayout()
        title = QLabel(self.PAGE_TITLE)
        title.setObjectName("BiDashboardTitle")
        subtitle = QLabel(self.PAGE_SUBTITLE)
        subtitle.setObjectName("BiDashboardSubtitle")
        subtitle.setWordWrap(True)
        titles.addWidget(title)
        titles.addWidget(subtitle)
        header.addLayout(titles, 1)

        self.status_label = QLabel("Carregue os dados para visualizar o painel.")
        self.status_label.setObjectName("BiDashboardSubtitle")
        header.addWidget(self.status_label, 0, Qt.AlignRight | Qt.AlignVCenter)

        self.refresh_button = QPushButton("Atualizar")
        self.refresh_button.setObjectName("AppSheetPrimaryButton")
        self.refresh_button.setMinimumHeight(36)
        self.refresh_button.clicked.connect(self.refresh)
        header.addWidget(self.refresh_button, 0, Qt.AlignTop)
        root.addLayout(header)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setChildrenCollapsible(False)

        self.sidebar = BiFilterSidebar("Filtros do painel")
        self.sidebar.apply_requested.connect(self._apply_filters)
        self.sidebar.clear_requested.connect(self._clear_filters)
        self.sidebar.filters_changed.connect(self._on_live_filter_hint)
        splitter.addWidget(self.sidebar)

        right_scroll = QScrollArea()
        right_scroll.setWidgetResizable(True)
        right_scroll.setFrameShape(QScrollArea.NoFrame)
        right_host = QWidget()
        right_layout = QVBoxLayout(right_host)
        right_layout.setContentsMargins(8, 0, 0, 0)
        right_layout.setSpacing(12)

        self.pivot_table = BiGreenTable("Cliente × Status / Peso / Lotes")
        self.mid_table = BiGreenTable("Consolidado")
        self.detail_table = BiGreenTable("Detalhe")
        right_layout.addWidget(self.pivot_table)
        right_layout.addWidget(self.mid_table)
        right_layout.addWidget(self.detail_table)
        right_layout.addStretch(1)
        right_scroll.setWidget(right_host)
        splitter.addWidget(right_scroll)

        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([280, 900])
        root.addWidget(splitter, 1)

    def _wire_sidebar_filters(self) -> None:
        raise NotImplementedError

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        if not self._all_rows and self._worker is None:
            self.refresh()

    def refresh(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        self.refresh_button.setEnabled(False)
        self.status_label.setText("Carregando dados…")
        table_name = self.TABLE_NAME

        def operation():
            return self.controller.fetch_rows(table_name, limit=None) or []

        worker = AppSheetWorker(operation, self)
        worker.succeeded.connect(self._on_rows_loaded)
        worker.failed.connect(self._on_load_failed)
        worker.finished_safe.connect(self._on_worker_finished)
        self._worker = worker
        worker.start()

    def _on_rows_loaded(self, rows: object) -> None:
        self._all_rows = list(rows or [])
        self._populate_filter_options(self._all_rows)
        self._apply_filters()

    def _on_load_failed(self, message: str) -> None:
        self.status_label.setText("Falha ao carregar.")
        QMessageBox.warning(self, self.PAGE_TITLE, f"Não foi possível carregar os dados:\n{message}")

    def _on_worker_finished(self) -> None:
        self.refresh_button.setEnabled(True)
        self._worker = None

    def _populate_filter_options(self, rows: list[dict]) -> None:
        raise NotImplementedError

    def _filter_rows(self, rows: list[dict]) -> list[dict]:
        raise NotImplementedError

    def _build_mid_rows(self, rows: list[dict]) -> tuple[list[str], list[list[Any]]]:
        raise NotImplementedError

    def _build_detail_rows(self, rows: list[dict]) -> tuple[list[str], list[list[Any]]]:
        raise NotImplementedError

    def _on_live_filter_hint(self) -> None:
        if self._all_rows:
            self.status_label.setText("Filtros alterados — clique em Aplicar.")

    def _clear_filters(self) -> None:
        self.sidebar.clear_fields()
        self._apply_filters()

    def _apply_filters(self) -> None:
        filtered = self._filter_rows(self._all_rows)
        selected_status = set(self.sidebar.status_checklist.selected_statuses())
        if selected_status and len(selected_status) < len(self.sidebar.status_checklist._checks):
            filtered = [
                row
                for row in filtered
                if (str(row.get(self.STATUS_KEY) or "").strip() or "(sem status)")
                in selected_status
            ]

        breakdown = status_breakdown(
            filtered,
            status_key=self.STATUS_KEY,
            peso_key=self.PESO_KEY,
        )
        for index, item in enumerate(breakdown):
            item["color"] = STATUS_COLORS[index % len(STATUS_COLORS)]

        # Checklist usa o universo filtrado pelos demais filtros (sem o checklist)
        base_for_checklist = self._filter_rows(self._all_rows)
        checklist_items = status_breakdown(
            base_for_checklist,
            status_key=self.STATUS_KEY,
            peso_key=self.PESO_KEY,
        )
        for index, item in enumerate(checklist_items):
            item["color"] = STATUS_COLORS[index % len(STATUS_COLORS)]
        self.sidebar.status_checklist.blockSignals(True)
        self.sidebar.status_checklist.set_items(checklist_items)
        self.sidebar.status_checklist.blockSignals(False)
        self.sidebar.donut.set_slices(breakdown)

        self._render_pivot(filtered)
        mid_headers, mid_rows = self._build_mid_rows(filtered)
        self.mid_table.set_headers(mid_headers)
        self.mid_table.load_rows(mid_rows)
        detail_headers, detail_rows = self._build_detail_rows(filtered)
        self.detail_table.set_headers(detail_headers)
        self.detail_table.load_rows(detail_rows)

        total_peso = sum(
            float(item.get("peso") or 0) for item in breakdown
        )
        self.status_label.setText(
            f"{len(filtered)} registro(s) · {format_peso(total_peso)} kg"
        )

    def _render_pivot(self, rows: list[dict]) -> None:
        from app.services.appsheet.bi_dashboard_service import pivot_cliente_status

        statuses, matrix = pivot_cliente_status(
            rows,
            cliente_key=self.CLIENTE_KEY,
            status_key=self.STATUS_KEY,
            peso_key=self.PESO_KEY,
        )
        headers = ["Cliente"]
        for status in statuses:
            headers.append(f"{status}\nPeso")
            headers.append(f"{status}\nLotes")
        headers.extend(["Total geral\nPeso", "Total geral\nLotes"])
        self.pivot_table.set_title("Status / Peso / Lotes")
        self.pivot_table.set_headers(headers)

        table_rows: list[list[Any]] = []
        totals = {status: {"peso": 0.0, "lotes": 0} for status in statuses}
        grand_peso = 0.0
        grand_lotes = 0
        for entry in matrix:
            line: list[Any] = [entry.get("Cliente") or ""]
            for status in statuses:
                peso = float(entry.get(f"{status}|peso") or 0)
                lotes = int(entry.get(f"{status}|lotes") or 0)
                line.append(format_peso(peso) if peso else "")
                line.append(str(lotes) if lotes else "")
                totals[status]["peso"] += peso
                totals[status]["lotes"] += lotes
            row_peso = float(entry.get("Total|peso") or 0)
            row_lotes = int(entry.get("Total|lotes") or 0)
            line.append(format_peso(row_peso))
            line.append(str(row_lotes))
            grand_peso += row_peso
            grand_lotes += row_lotes
            table_rows.append(line)

        total_line: list[Any] = ["Total geral"]
        for status in statuses:
            total_line.append(format_peso(totals[status]["peso"]))
            total_line.append(str(totals[status]["lotes"]))
        total_line.append(format_peso(grand_peso))
        total_line.append(str(grand_lotes))
        if table_rows:
            table_rows.append(total_line)
        self.pivot_table.load_rows(table_rows)

    @staticmethod
    def _match_multi(row: dict, selected: list[str], *keys: str) -> bool:
        if not selected:
            return True
        wanted = {value.casefold() for value in selected}
        for key in keys:
            text = str(row.get(key) or "").strip()
            if text and text.casefold() in wanted:
                return True
        return False

    @staticmethod
    def _match_contains(row: dict, needle: str, *keys: str) -> bool:
        text = str(needle or "").strip()
        if not text:
            return True
        target = text.casefold()
        for key in keys:
            value = str(row.get(key) or "").strip().casefold()
            if target in value:
                return True
        return False

    @staticmethod
    def _match_date_range(row: dict, start, end, *keys: str) -> bool:
        if start is None and end is None:
            return True
        from app.services.appsheet.schedule_service import parse_appsheet_datetime

        raw = ""
        for key in keys:
            raw = row.get(key)
            if raw not in (None, ""):
                break
        parsed = parse_appsheet_datetime(raw)
        if parsed is None:
            return False
        day = parsed.date() if hasattr(parsed, "date") else parsed
        if start is not None and day < start:
            return False
        if end is not None and day > end:
            return False
        return True
