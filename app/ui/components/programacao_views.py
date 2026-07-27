"""Visualizações de Programações: Lista, Dia, Semana (resumo), Status e Grade."""

from __future__ import annotations

import calendar
from datetime import date

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.services.appsheet.programacao_schedule import (
    cliente_label,
    format_programacao_dates,
    group_events_by_resource,
    group_events_by_status,
    programacao_span_days,
)
from app.services.appsheet.schedule_service import ScheduleEvent
from app.ui.components.data_table import RECORD_ID_ROLE, SORT_ROLE, DataTable


def _contrast_text(hex_color: str) -> str:
    color = QColor(hex_color)
    return "#0f172a" if color.lightness() > 165 else "#f8fafc"


class ProgramacaoCard(QFrame):
    clicked = Signal(object)

    def __init__(self, schedule_event: ScheduleEvent, *, compact: bool = False, parent=None):
        super().__init__(parent)
        self.schedule_event = schedule_event
        self.setObjectName("ProgramacaoCard")
        self.setCursor(Qt.PointingHandCursor)
        start = schedule_event.start.date()
        end = schedule_event.end.date()
        span = programacao_span_days(start, end)
        client = cliente_label(schedule_event.raw)
        dates = format_programacao_dates(start, end)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.setSpacing(4)

        title = QLabel(client)
        title.setObjectName("ProgramacaoCardTitle")
        title.setWordWrap(True)
        layout.addWidget(title)

        date_label = QLabel(dates)
        date_label.setObjectName("ProgramacaoCardDate")
        layout.addWidget(date_label)

        meta_parts = []
        if span > 1:
            meta_parts.append(f"{span} dias")
        if schedule_event.status:
            meta_parts.append(schedule_event.status)
        if meta_parts:
            meta = QLabel(" · ".join(meta_parts))
            meta.setObjectName("ProgramacaoCardMeta")
            meta.setWordWrap(True)
            layout.addWidget(meta)

        if not compact:
            qty = schedule_event.raw.get("Quantidade Total") or schedule_event.raw.get(
                "Quantidade"
            )
            if qty not in (None, ""):
                qty_label = QLabel(f"Qtd: {qty}")
                qty_label.setObjectName("ProgramacaoCardMeta")
                layout.addWidget(qty_label)

        self.setStyleSheet(
            f"#ProgramacaoCard {{"
            f"background:{schedule_event.color_hex};"
            f"border:1px solid rgba(15,23,42,0.12);"
            f"border-radius:10px;"
            f"}}"
            f"#ProgramacaoCardTitle {{ color:{_contrast_text(schedule_event.color_hex)};"
            f" font-weight:800; font-size:12px; }}"
            f"#ProgramacaoCardDate, #ProgramacaoCardMeta {{"
            f" color:{_contrast_text(schedule_event.color_hex)}; font-size:11px; font-weight:600;"
            f" }}"
        )

    def mousePressEvent(self, mouse_event):
        if mouse_event.button() == Qt.LeftButton:
            self.clicked.emit(self.schedule_event)
        super().mousePressEvent(mouse_event)


class ProgramacaoListView(QWidget):
    event_clicked = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        self.empty_label = QLabel("Nenhuma programação neste período.")
        self.empty_label.setObjectName("ProgramacaoEmptyLabel")
        self.empty_label.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.empty_label)

        self.table = DataTable(
            ["Cliente", "Início", "Fim", "Período", "Status", "Qtd"]
        )
        self.table.cellDoubleClicked.connect(self._on_cell)
        layout.addWidget(self.table, 1)
        self._events: list[ScheduleEvent] = []

    def set_events(self, events: list[ScheduleEvent]):
        self._events = list(events)
        self.table.setRowCount(0)
        self.empty_label.setVisible(not events)
        self.table.setVisible(bool(events))
        if not events:
            return
        self.table.setSortingEnabled(False)
        self.table.setRowCount(len(events))
        for row, event in enumerate(events):
            start = event.start.date()
            end = event.end.date()
            span = programacao_span_days(start, end)
            period = "1 dia" if span == 1 else f"{span} dias"
            values = [
                cliente_label(event.raw),
                start.strftime("%d/%m/%Y"),
                end.strftime("%d/%m/%Y"),
                period,
                event.status or "—",
                str(event.raw.get("Quantidade Total") or event.raw.get("Quantidade") or "—"),
            ]
            for col, text in enumerate(values):
                item = QTableWidgetItem(text)
                if col == 1:
                    item.setData(SORT_ROLE, start.toordinal())
                elif col == 2:
                    item.setData(SORT_ROLE, end.toordinal())
                elif col == 3:
                    item.setData(SORT_ROLE, span)
                else:
                    item.setData(SORT_ROLE, text.casefold())
                item.setData(RECORD_ID_ROLE, event.record_id)
                self.table.setItem(row, col, item)
            self.table.item(row, 0).setBackground(QColor(event.color_hex))
        self.table.setSortingEnabled(True)
        self.table.resizeColumnsToContents()

    def _on_cell(self, row: int, _column: int):
        item = self.table.item(row, 0)
        if item is None:
            return
        record_id = item.data(RECORD_ID_ROLE)
        for event in self._events:
            if event.record_id == record_id:
                self.event_clicked.emit(event)
                return


class ProgramacaoDaySummaryView(QWidget):
    event_clicked = Signal(object)
    day_clicked = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(8)

        self.header = QLabel()
        self.header.setObjectName("ProgramacaoSectionTitle")
        root.addWidget(self.header)

        self.empty_label = QLabel("Nenhuma programação neste dia.")
        self.empty_label.setObjectName("ProgramacaoEmptyLabel")
        self.empty_label.setAlignment(Qt.AlignCenter)
        root.addWidget(self.empty_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setObjectName("ProgramacaoScroll")
        self.cards_host = QWidget()
        self.cards_layout = QVBoxLayout(self.cards_host)
        self.cards_layout.setContentsMargins(4, 4, 4, 4)
        self.cards_layout.setSpacing(8)
        self.cards_layout.addStretch(1)
        scroll.setWidget(self.cards_host)
        root.addWidget(scroll, 1)

    def set_day(self, day: date, events: list[ScheduleEvent]):
        weekday = ["Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado", "Domingo"][
            day.weekday()
        ]
        self.header.setText(f"{weekday}, {day.strftime('%d/%m/%Y')} · {len(events)} programação(ões)")
        while self.cards_layout.count() > 1:
            item = self.cards_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self.empty_label.setVisible(not events)
        for event in events:
            card = ProgramacaoCard(event)
            card.clicked.connect(self.event_clicked.emit)
            self.cards_layout.insertWidget(self.cards_layout.count() - 1, card)


class ProgramacaoWeekSummaryView(QWidget):
    """Resumo semanal em colunas (sem timeline horário)."""

    event_clicked = Signal(object)
    day_clicked = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        self.empty_label = QLabel("Nenhuma programação nesta semana.")
        self.empty_label.setObjectName("ProgramacaoEmptyLabel")
        self.empty_label.setAlignment(Qt.AlignCenter)
        root.addWidget(self.empty_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setObjectName("ProgramacaoScroll")
        self.host = QWidget()
        self.grid = QGridLayout(self.host)
        self.grid.setContentsMargins(4, 4, 4, 4)
        self.grid.setSpacing(8)
        scroll.setWidget(self.host)
        root.addWidget(scroll, 1)

    def set_week(self, days: list[date], events_by_day: dict[date, list[ScheduleEvent]]):
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        total = sum(len(events_by_day.get(day, [])) for day in days)
        self.empty_label.setVisible(total == 0)
        labels = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
        today = date.today()
        for index, day in enumerate(days):
            header = QFrame()
            header.setObjectName("ProgramacaoDayHeader")
            header.setProperty("today", day == today)
            header_layout = QVBoxLayout(header)
            header_layout.setContentsMargins(8, 8, 8, 8)
            title = QLabel(f"{labels[index]} {day.strftime('%d/%m')}")
            title.setObjectName("ProgramacaoDayHeaderTitle")
            count = QLabel(f"{len(events_by_day.get(day, []))} item(ns)")
            count.setObjectName("ProgramacaoDayHeaderCount")
            header_layout.addWidget(title)
            header_layout.addWidget(count)
            header.mousePressEvent = (  # type: ignore[method-assign]
                lambda _e, d=day: self.day_clicked.emit(d)
            )
            header.setCursor(Qt.PointingHandCursor)
            self.grid.addWidget(header, 0, index)

            column = QWidget()
            column_layout = QVBoxLayout(column)
            column_layout.setContentsMargins(0, 0, 0, 0)
            column_layout.setSpacing(6)
            day_events = events_by_day.get(day, [])
            # Evita repetir o mesmo card em todo dia do intervalo: mostra
            # no dia de início ou no 1º dia visível da semana.
            for event in day_events:
                starts = event.start.date()
                if starts == day or (starts < days[0] and day == days[0]):
                    card = ProgramacaoCard(event, compact=True)
                    card.clicked.connect(self.event_clicked.emit)
                    column_layout.addWidget(card)
            column_layout.addStretch(1)
            self.grid.addWidget(column, 1, index)
            self.grid.setColumnStretch(index, 1)


class ProgramacaoMonthSummaryView(QWidget):
    event_clicked = Signal(object)
    day_clicked = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.empty_label = QLabel("Nenhuma programação neste mês.")
        self.empty_label.setObjectName("ProgramacaoEmptyLabel")
        self.empty_label.setAlignment(Qt.AlignCenter)
        root.addWidget(self.empty_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setObjectName("ProgramacaoScroll")
        self.host = QWidget()
        self.grid = QGridLayout(self.host)
        self.grid.setContentsMargins(4, 4, 4, 4)
        self.grid.setSpacing(4)
        scroll.setWidget(self.host)
        root.addWidget(scroll, 1)

    def set_month(self, month_start: date, events_by_day: dict[date, list[ScheduleEvent]]):
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        total = sum(len(items) for items in events_by_day.values())
        self.empty_label.setVisible(total == 0)
        for col, label in enumerate(["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]):
            header = QLabel(label)
            header.setAlignment(Qt.AlignCenter)
            header.setObjectName("ProgramacaoMonthHeader")
            self.grid.addWidget(header, 0, col)

        weeks = calendar.Calendar(firstweekday=0).monthdayscalendar(
            month_start.year, month_start.month
        )
        today = date.today()
        for row, week in enumerate(weeks, start=1):
            for col, day_num in enumerate(week):
                cell = QFrame()
                cell.setObjectName("ProgramacaoMonthCell")
                cell_layout = QVBoxLayout(cell)
                cell_layout.setContentsMargins(6, 6, 6, 6)
                cell_layout.setSpacing(2)
                if not day_num:
                    cell.setEnabled(False)
                    self.grid.addWidget(cell, row, col)
                    continue
                day = date(month_start.year, month_start.month, day_num)
                day_events = events_by_day.get(day, [])
                title = QLabel(str(day_num))
                title.setObjectName("ProgramacaoMonthDay")
                if day == today:
                    title.setStyleSheet("font-weight:900; color:#1b5e20;")
                cell_layout.addWidget(title)
                clients = []
                for event in day_events[:3]:
                    clients.append(cliente_label(event.raw))
                if clients:
                    chip = QLabel("\n".join(clients))
                    chip.setObjectName("ProgramacaoMonthChip")
                    chip.setWordWrap(True)
                    cell_layout.addWidget(chip)
                if len(day_events) > 3:
                    more = QLabel(f"+{len(day_events) - 3}")
                    more.setObjectName("ProgramacaoCardMeta")
                    cell_layout.addWidget(more)
                cell_layout.addStretch(1)
                cell.mousePressEvent = (  # type: ignore[method-assign]
                    lambda _e, d=day, events=day_events: self._on_day(d, events)
                )
                cell.setCursor(Qt.PointingHandCursor)
                self.grid.addWidget(cell, row, col)

    def _on_day(self, day: date, events: list[ScheduleEvent]):
        self.day_clicked.emit(day)
        if len(events) == 1:
            self.event_clicked.emit(events[0])


class ProgramacaoKanbanView(QWidget):
    event_clicked = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.empty_label = QLabel("Nenhuma programação para montar o quadro de status.")
        self.empty_label.setObjectName("ProgramacaoEmptyLabel")
        self.empty_label.setAlignment(Qt.AlignCenter)
        root.addWidget(self.empty_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        scroll.setObjectName("ProgramacaoScroll")
        self.host = QWidget()
        self.columns = QHBoxLayout(self.host)
        self.columns.setContentsMargins(4, 4, 4, 4)
        self.columns.setSpacing(10)
        scroll.setWidget(self.host)
        root.addWidget(scroll, 1)

    def set_events(self, events: list[ScheduleEvent]):
        while self.columns.count():
            item = self.columns.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        self.empty_label.setVisible(not events)
        if not events:
            return
        buckets = group_events_by_status(events)
        for status, items in buckets.items():
            column = QFrame()
            column.setObjectName("ProgramacaoKanbanColumn")
            column.setMinimumWidth(220)
            column_layout = QVBoxLayout(column)
            column_layout.setContentsMargins(8, 8, 8, 8)
            column_layout.setSpacing(8)
            header = QLabel(f"{status} ({len(items)})")
            header.setObjectName("ProgramacaoKanbanHeader")
            header.setWordWrap(True)
            column_layout.addWidget(header)
            for event in items:
                card = ProgramacaoCard(event, compact=True)
                card.clicked.connect(self.event_clicked.emit)
                column_layout.addWidget(card)
            column_layout.addStretch(1)
            self.columns.addWidget(column)
        self.columns.addStretch(1)


class ProgramacaoResourceGridView(QWidget):
    """Grade recurso (janela/hora) × dias da semana."""

    event_clicked = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.hint = QLabel(
            "Grade por janela/hora. Programações só com data ficam em “Sem janela” "
            "e podem ocupar vários dias."
        )
        self.hint.setObjectName("ProgramacaoHint")
        self.hint.setWordWrap(True)
        root.addWidget(self.hint)

        self.empty_label = QLabel("Nenhuma programação nesta grade.")
        self.empty_label.setObjectName("ProgramacaoEmptyLabel")
        self.empty_label.setAlignment(Qt.AlignCenter)
        root.addWidget(self.empty_label)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setObjectName("ProgramacaoScroll")
        self.host = QWidget()
        self.grid = QGridLayout(self.host)
        self.grid.setContentsMargins(4, 4, 4, 4)
        self.grid.setSpacing(4)
        scroll.setWidget(self.host)
        root.addWidget(scroll, 1)

    def set_week(self, days: list[date], events: list[ScheduleEvent]):
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()

        self.empty_label.setVisible(not events)
        if not days:
            return

        corner = QLabel("Janela")
        corner.setObjectName("ProgramacaoGridCorner")
        self.grid.addWidget(corner, 0, 0)
        labels = ["Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom"]
        for index, day in enumerate(days):
            header = QLabel(f"{labels[index]}\n{day.strftime('%d/%m')}")
            header.setAlignment(Qt.AlignCenter)
            header.setObjectName("ProgramacaoGridHeader")
            self.grid.addWidget(header, 0, index + 1)

        lanes = group_events_by_resource(events, days=days)
        if not events:
            return
        visible_lanes = [
            lane
            for lane, by_day in lanes.items()
            if any(by_day.get(day) for day in days)
        ]
        if not visible_lanes:
            return

        for row, lane in enumerate(visible_lanes, start=1):
            label = QLabel(lane)
            label.setObjectName("ProgramacaoGridLane")
            label.setMinimumWidth(88)
            self.grid.addWidget(label, row, 0)
            by_day = lanes[lane]
            for col, day in enumerate(days, start=1):
                cell = QFrame()
                cell.setObjectName("ProgramacaoGridCell")
                cell_layout = QVBoxLayout(cell)
                cell_layout.setContentsMargins(4, 4, 4, 4)
                cell_layout.setSpacing(4)
                cell_events = by_day.get(day, [])
                # Dedup: só renderiza no 1º dia visível do intervalo na semana
                rendered = 0
                for event in cell_events:
                    starts = event.start.date()
                    if not (starts == day or (starts < days[0] and day == days[0])):
                        continue
                    card = ProgramacaoCard(event, compact=True)
                    card.clicked.connect(self.event_clicked.emit)
                    cell_layout.addWidget(card)
                    rendered += 1
                if rendered == 0 and cell_events:
                    # Continuidade multi-dia: chip discreto
                    cont = QLabel(f"↳ {len(cell_events)}")
                    cont.setObjectName("ProgramacaoCardMeta")
                    cont.setToolTip("Continuidade de programação multi-dia")
                    cell_layout.addWidget(cont)
                cell_layout.addStretch(1)
                cell.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
                self.grid.addWidget(cell, row, col)
            self.grid.setRowStretch(row, 0)
        for col in range(1, len(days) + 1):
            self.grid.setColumnStretch(col, 1)


class ProgramacaoBoard(QWidget):
    """Container que troca entre as visualizações de programações."""

    event_clicked = Signal(object)
    day_clicked = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ProgramacaoBoard")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        self.count_label = QLabel("")
        self.count_label.setObjectName("SchedulePanelCount")
        layout.addWidget(self.count_label)

        self.list_view = ProgramacaoListView()
        self.day_view = ProgramacaoDaySummaryView()
        self.week_view = ProgramacaoWeekSummaryView()
        self.month_view = ProgramacaoMonthSummaryView()
        self.kanban_view = ProgramacaoKanbanView()
        self.resource_view = ProgramacaoResourceGridView()

        self._views = {
            "list": self.list_view,
            "day": self.day_view,
            "week": self.week_view,
            "month": self.month_view,
            "status": self.kanban_view,
            "resources": self.resource_view,
        }
        self.stack = QStackedWidget()
        for view in self._views.values():
            view.event_clicked.connect(self.event_clicked.emit)
            if hasattr(view, "day_clicked"):
                view.day_clicked.connect(self.day_clicked.emit)
            self.stack.addWidget(view)
        layout.addWidget(self.stack, 1)

        self._mode = "list"
        self.stack.setCurrentWidget(self.list_view)

    def set_mode(self, mode: str):
        if mode not in self._views:
            mode = "list"
        self._mode = mode
        self.stack.setCurrentWidget(self._views[mode])

    def show_list(self, events: list[ScheduleEvent]):
        self.set_mode("list")
        self.list_view.set_events(events)
        self._set_count(len(events), "no período")

    def show_day(self, day: date, events: list[ScheduleEvent]):
        self.set_mode("day")
        self.day_view.set_day(day, events)
        self._set_count(len(events), "neste dia")

    def show_week(self, days: list[date], events_by_day: dict[date, list[ScheduleEvent]]):
        self.set_mode("week")
        self.week_view.set_week(days, events_by_day)
        total = sum(len(items) for items in events_by_day.values())
        # Contagem única aproximada pelo record_id
        unique = {
            event.record_id
            for items in events_by_day.values()
            for event in items
        }
        self._set_count(len(unique), "na semana", raw_total=total)

    def show_month(self, month_start: date, events_by_day: dict[date, list[ScheduleEvent]]):
        self.set_mode("month")
        self.month_view.set_month(month_start, events_by_day)
        unique = {
            event.record_id
            for items in events_by_day.values()
            for event in items
        }
        self._set_count(len(unique), "no mês")

    def show_status(self, events: list[ScheduleEvent]):
        self.set_mode("status")
        self.kanban_view.set_events(events)
        self._set_count(len(events), "no quadro de status")

    def show_resources(self, days: list[date], events: list[ScheduleEvent]):
        self.set_mode("resources")
        self.resource_view.set_week(days, events)
        self._set_count(len(events), "na grade de janelas")

    def clear_prompt(self, message: str):
        self.count_label.setText(message)
        self.count_label.setStyleSheet(
            "color:#b45309; font-size:12px; font-weight:600;"
        )
        self.show_list([])

    def _set_count(self, count: int, suffix: str, *, raw_total: int | None = None):
        if count:
            text = f"{count} programação(ões) {suffix}"
            if raw_total and raw_total != count:
                text += f" ({raw_total} ocorrências diárias)"
            self.count_label.setText(text)
            self.count_label.setStyleSheet(
                "color:#64748b; font-size:12px; font-weight:600;"
            )
        else:
            self.count_label.setText(f"Nenhuma programação {suffix}")
            self.count_label.setStyleSheet(
                "color:#b45309; font-size:12px; font-weight:600;"
            )
