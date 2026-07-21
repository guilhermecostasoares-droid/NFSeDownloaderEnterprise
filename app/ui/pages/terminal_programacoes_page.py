"""View Programações — calendário único estilo AppSheet (substitui Cargas Programadas)."""

from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.ui.components.schedule_calendar import SchedulePanel
from app.ui.pages.terminal_detail_dialog import TerminalDetailDialog
from app.ui.pages.terminal_record_dialog import TerminalRecordDialog
from app.ui.workers.appsheet_worker import AppSheetWorker


class TerminalProgramacoesPage(QWidget):
    """Calendário Dia/Semana/Mês da tabela Programações."""

    def __init__(self, controller, *, embedded: bool = True):
        super().__init__()
        self.controller = controller
        self._worker = None
        self._current_day = date.today()
        self._view_mode = "week"
        self._loaded_once = False
        self._embedded = embedded
        self.setObjectName("TerminalProgramacoesPage")
        self._build_ui()
        self._connect_events()
        self._update_date_label()
        self._show_filter_prompt()

    def showEvent(self, event):
        super().showEvent(event)
        if not self._loaded_once:
            self._loaded_once = True
            self._show_filter_prompt()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(10)

        title_row = QHBoxLayout()
        title = QLabel("Programações")
        title.setObjectName("AppSheetViewTitle")
        title_row.addWidget(title, 1)
        self.add_button = QPushButton("+ Add")
        self.add_button.setObjectName("AppSheetPrimaryButton")
        title_row.addWidget(self.add_button)
        layout.addLayout(title_row)

        toolbar_host = QFrame()
        toolbar_host.setObjectName("ScheduleToolbar")
        toolbar = QHBoxLayout(toolbar_host)
        toolbar.setContentsMargins(16, 10, 16, 10)
        toolbar.setSpacing(8)

        self.mode_group = QButtonGroup(self)
        self.day_button = QPushButton("DIA")
        self.week_button = QPushButton("Semana")
        self.month_button = QPushButton("Mês")
        for button in (self.day_button, self.week_button, self.month_button):
            button.setObjectName("ScheduleModeButton")
            button.setCheckable(True)
            toolbar.addWidget(button)
        self.mode_group.addButton(self.day_button, 0)
        self.mode_group.addButton(self.week_button, 1)
        self.mode_group.addButton(self.month_button, 2)
        self.week_button.setChecked(True)

        toolbar.addSpacing(8)
        self.prev_button = QPushButton("◀")
        self.prev_button.setObjectName("ScheduleNavButton")
        self.today_button = QPushButton("Hoje")
        self.today_button.setObjectName("ScheduleTodayButton")
        self.next_button = QPushButton("▶")
        self.next_button.setObjectName("ScheduleNavButton")
        for button in (self.prev_button, self.today_button, self.next_button):
            button.setFixedHeight(36)
            toolbar.addWidget(button)

        self.date_label = QLabel()
        self.date_label.setObjectName("ScheduleDateLabel")
        toolbar.addWidget(self.date_label, 1)

        self.refresh_button = QPushButton("Atualizar")
        toolbar.addWidget(self.refresh_button)
        layout.addWidget(toolbar_host)

        self.panel = SchedulePanel("Programações")
        layout.addWidget(self.panel, 1)

    def _connect_events(self):
        self.mode_group.idClicked.connect(self._on_mode_changed)
        self.prev_button.clicked.connect(self._go_previous)
        self.next_button.clicked.connect(self._go_next)
        self.today_button.clicked.connect(self._go_today)
        self.refresh_button.clicked.connect(lambda: self.refresh(sync_remote=False))
        self.add_button.clicked.connect(self._add_record)
        self.panel.event_clicked.connect(self._open_event)
        self.panel.day_clicked.connect(self._open_day_from_month)

    def _on_mode_changed(self, mode_id: int):
        self._view_mode = {0: "day", 1: "week", 2: "month"}.get(mode_id, "week")
        self._update_date_label()
        self.refresh()

    def _go_previous(self):
        if self._view_mode == "month":
            year, month = self._current_day.year, self._current_day.month - 1
            if month < 1:
                month, year = 12, year - 1
            self._current_day = date(year, month, 1)
        elif self._view_mode == "week":
            self._current_day -= timedelta(days=7)
        else:
            self._current_day -= timedelta(days=1)
        self._update_date_label()
        self.refresh()

    def _go_next(self):
        if self._view_mode == "month":
            year, month = self._current_day.year, self._current_day.month + 1
            if month > 12:
                month, year = 1, year + 1
            self._current_day = date(year, month, 1)
        elif self._view_mode == "week":
            self._current_day += timedelta(days=7)
        else:
            self._current_day += timedelta(days=1)
        self._update_date_label()
        self.refresh()

    def _go_today(self):
        self._current_day = date.today()
        self._update_date_label()
        self.refresh()

    def _open_day_from_month(self, day: date):
        self._current_day = day
        self.day_button.setChecked(True)
        self._view_mode = "day"
        self._update_date_label()
        self.refresh()

    def _update_date_label(self):
        if self._view_mode == "week":
            start = self._current_day - timedelta(days=self._current_day.weekday())
            end = start + timedelta(days=6)
            text = f"{start.strftime('%d/%m/%Y')} — {end.strftime('%d/%m/%Y')}"
        elif self._view_mode == "month":
            months = (
                "janeiro", "fevereiro", "março", "abril", "maio", "junho",
                "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
            )
            text = f"{months[self._current_day.month - 1]} de {self._current_day.year}"
        else:
            text = self._current_day.strftime("%d/%m/%Y")
        self.date_label.setText(text)

    def refresh(self, *, sync_remote: bool = False):
        if not self.controller.is_configured():
            return
        if self._worker is not None and self._worker.isRunning():
            return

        mode = self._view_mode
        current_day = self._current_day

        def operation():
            return self.controller.fetch_programacoes_schedule(
                mode,
                current_day,
                sync_remote=sync_remote,
            )

        self.refresh_button.setEnabled(False)
        self._worker = AppSheetWorker(operation, parent=self)
        self._worker.succeeded.connect(self._on_loaded)
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _show_filter_prompt(self):
        self.panel.set_week([], {})
        self.date_label.setToolTip(
            "Selecione o período e clique em Atualizar para carregar programações."
        )

    def _on_worker_finished(self):
        worker = self.sender()
        if worker is not None:
            worker.deleteLater()
        if self._worker is worker:
            self._worker = None
        self.refresh_button.setEnabled(True)

    def _on_loaded(self, payload: dict):
        mode = payload.get("mode", "week")
        day = payload.get("day")
        events = payload.get("events")
        if mode == "week":
            self.panel.set_week(payload.get("week_days", []), events or {})
        elif mode == "month":
            self.panel.set_month(payload.get("month_start") or day, events or {})
        else:
            self.panel.set_day(day, events or [])
        self.date_label.setToolTip(
            "Programações do cache local."
            if self.controller.has_local_data("Programações")
            else "Sem cache — sincronize no header."
        )

    def _on_failed(self, message: str):
        QMessageBox.critical(self, "Programações", message)

    def _open_event(self, event):
        table = self.controller.get_table("Programações")
        if table is None:
            return

        def related_loader(reference, source_record):
            return self.controller.find_related(reference, source_record)

        dialog = TerminalDetailDialog(
            table,
            event.raw,
            related_loader=related_loader,
            parent=self,
        )
        dialog.edit_requested.connect(lambda r=event.raw: self._edit_record(r))
        dialog.exec()

    def _edit_record(self, record: dict):
        table = self.controller.get_table("Programações")
        if table is None:
            return
        dialog = TerminalRecordDialog(
            table,
            record=record,
            parent=self,
            formula_engine=self.controller.formula_engine,
            ref_options_loader=self.controller.ref_options,
        )
        if dialog.exec() != QDialog.Accepted:
            return

        def operation():
            return self.controller.edit_rows("Programações", [dialog.values()])

        if self._worker is not None and self._worker.isRunning():
            return
        self._worker = AppSheetWorker(operation, parent=self)
        self._worker.succeeded.connect(lambda _r: self.refresh(sync_remote=False))
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _add_record(self):
        table = self.controller.get_table("Programações")
        if table is None:
            QMessageBox.information(
                self,
                "Programações",
                "Sincronize a tabela Programações antes de adicionar.",
            )
            return
        dialog = TerminalRecordDialog(
            table,
            parent=self,
            prepare_new_row=self.controller.prepare_new_row,
            formula_engine=self.controller.formula_engine,
            ref_options_loader=self.controller.ref_options,
        )
        if dialog.exec() != QDialog.Accepted:
            return

        def operation():
            return self.controller.add_rows("Programações", [dialog.values()])

        if self._worker is not None and self._worker.isRunning():
            return
        self._worker = AppSheetWorker(operation, parent=self)
        self._worker.succeeded.connect(lambda _r: self.refresh(sync_remote=False))
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()
