"""View Programações — Lista / Dia / Semana / Status / Grade por janela."""

from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QComboBox,
    QCompleter,
    QDateEdit,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.ui.components.programacao_views import ProgramacaoBoard
from app.ui.pages.loading_allocation_dialog import LoadingAllocationDialog
from app.ui.pages.terminal_detail_dialog import TerminalDetailDialog
from app.ui.pages.terminal_record_dialog import TerminalRecordDialog
from app.ui.workers.appsheet_worker import AppSheetWorker

ALL_CLIENTS_LABEL = "Todos os clientes"


class TerminalProgramacoesPage(QWidget):
    """Programações com visualizações focadas em cliente e intervalo de datas."""

    FAMILY_AGENDA = "agenda"
    FAMILY_STATUS = "status"
    FAMILY_RESOURCES = "resources"

    def __init__(self, controller, *, embedded: bool = True):
        super().__init__()
        self.controller = controller
        self._worker = None
        self._current_day = date.today()
        self._family = self.FAMILY_AGENDA
        self._view_mode = "list"
        self._loaded_once = False
        self._embedded = embedded
        self._updating_filters = False
        self.setObjectName("TerminalProgramacoesPage")
        self._build_ui()
        self._connect_events()
        self._sync_toolbar_visibility()
        self._sync_filter_dates_from_current()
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

        filter_host = QFrame()
        filter_host.setObjectName("ScheduleToolbar")
        filter_layout = QHBoxLayout(filter_host)
        filter_layout.setContentsMargins(16, 10, 16, 10)
        filter_layout.setSpacing(8)

        filter_layout.addWidget(QLabel("De"))
        self.date_from = QDateEdit()
        self.date_from.setCalendarPopup(True)
        self.date_from.setDisplayFormat("dd/MM/yyyy")
        self.date_from.setMinimumWidth(120)
        filter_layout.addWidget(self.date_from)

        filter_layout.addWidget(QLabel("Até"))
        self.date_to = QDateEdit()
        self.date_to.setCalendarPopup(True)
        self.date_to.setDisplayFormat("dd/MM/yyyy")
        self.date_to.setMinimumWidth(120)
        filter_layout.addWidget(self.date_to)

        filter_layout.addSpacing(8)
        filter_layout.addWidget(QLabel("Cliente"))
        self.cliente_filter = QComboBox()
        self.cliente_filter.setEditable(True)
        self.cliente_filter.setInsertPolicy(QComboBox.NoInsert)
        self.cliente_filter.setMinimumWidth(220)
        self.cliente_filter.setMaxVisibleItems(16)
        line = self.cliente_filter.lineEdit()
        if line is not None:
            line.setPlaceholderText("Todos os clientes")
            line.setClearButtonEnabled(True)
        completer = QCompleter(self.cliente_filter.model(), self.cliente_filter)
        completer.setCompletionMode(QCompleter.PopupCompletion)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        completer.setFilterMode(Qt.MatchContains)
        self.cliente_filter.setCompleter(completer)
        self.cliente_filter.addItem(ALL_CLIENTS_LABEL)
        filter_layout.addWidget(self.cliente_filter, 1)

        self.apply_filters_button = QPushButton("Filtrar")
        self.apply_filters_button.setObjectName("AppSheetPrimaryButton")
        self.apply_filters_button.setToolTip(
            "Aplica o intervalo de datas e o cliente selecionado"
        )
        filter_layout.addWidget(self.apply_filters_button)

        self.clear_cliente_button = QPushButton("Limpar cliente")
        self.clear_cliente_button.setObjectName("ScheduleNavButton")
        filter_layout.addWidget(self.clear_cliente_button)
        layout.addWidget(filter_host)

        family_host = QFrame()
        family_host.setObjectName("ScheduleToolbar")
        family_layout = QHBoxLayout(family_host)
        family_layout.setContentsMargins(16, 10, 16, 10)
        family_layout.setSpacing(8)
        family_label = QLabel("Visualização")
        family_label.setObjectName("ProgramacaoHint")
        family_layout.addWidget(family_label)

        self.family_group = QButtonGroup(self)
        self.agenda_family_button = QPushButton("Agenda")
        self.agenda_family_button.setToolTip(
            "Lista (padrão), Dia e Semana/Mês em resumo"
        )
        self.status_family_button = QPushButton("Status")
        self.status_family_button.setToolTip("Quadro Kanban por status de execução")
        self.resources_family_button = QPushButton("Janelas")
        self.resources_family_button.setToolTip(
            "Grade por janela/hora × dias (recursos)"
        )
        for button in (
            self.agenda_family_button,
            self.status_family_button,
            self.resources_family_button,
        ):
            button.setObjectName("ScheduleModeButton")
            button.setCheckable(True)
            family_layout.addWidget(button)
        self.family_group.addButton(self.agenda_family_button, 0)
        self.family_group.addButton(self.status_family_button, 1)
        self.family_group.addButton(self.resources_family_button, 2)
        self.agenda_family_button.setChecked(True)
        family_layout.addStretch(1)
        layout.addWidget(family_host)

        toolbar_host = QFrame()
        toolbar_host.setObjectName("ScheduleToolbar")
        toolbar = QHBoxLayout(toolbar_host)
        toolbar.setContentsMargins(16, 10, 16, 10)
        toolbar.setSpacing(8)

        self.mode_group = QButtonGroup(self)
        self.list_button = QPushButton("Lista")
        self.day_button = QPushButton("Dia")
        self.week_button = QPushButton("Semana")
        self.month_button = QPushButton("Mês")
        for button in (
            self.list_button,
            self.day_button,
            self.week_button,
            self.month_button,
        ):
            button.setObjectName("ScheduleModeButton")
            button.setCheckable(True)
            toolbar.addWidget(button)
        self.mode_group.addButton(self.list_button, 0)
        self.mode_group.addButton(self.day_button, 1)
        self.mode_group.addButton(self.week_button, 2)
        self.mode_group.addButton(self.month_button, 3)
        self.list_button.setChecked(True)
        self.week_button.setToolTip("Resumo semanal por colunas (cliente + datas)")
        self.month_button.setToolTip("Resumo mensal de densidade por dia")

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
        self._toolbar_host = toolbar_host

        self.board = ProgramacaoBoard()
        layout.addWidget(self.board, 1)

    def _connect_events(self):
        self.family_group.idClicked.connect(self._on_family_changed)
        self.mode_group.idClicked.connect(self._on_mode_changed)
        self.prev_button.clicked.connect(self._go_previous)
        self.next_button.clicked.connect(self._go_next)
        self.today_button.clicked.connect(self._go_today)
        self.refresh_button.clicked.connect(lambda: self.refresh(sync_remote=False))
        self.apply_filters_button.clicked.connect(self._apply_filters)
        self.clear_cliente_button.clicked.connect(self._clear_cliente_filter)
        self.cliente_filter.currentIndexChanged.connect(self._on_cliente_changed)
        self.add_button.clicked.connect(self._add_record)
        self.board.event_clicked.connect(self._open_event)
        self.board.day_clicked.connect(self._open_day_from_summary)

    @staticmethod
    def _to_qdate(value: date) -> QDate:
        return QDate(value.year, value.month, value.day)

    @staticmethod
    def _from_qdate(value: QDate) -> date:
        return date(value.year(), value.month(), value.day())

    def _filter_range(self) -> tuple[date, date]:
        start = self._from_qdate(self.date_from.date())
        end = self._from_qdate(self.date_to.date())
        if end < start:
            start, end = end, start
            self._updating_filters = True
            self.date_from.setDate(self._to_qdate(start))
            self.date_to.setDate(self._to_qdate(end))
            self._updating_filters = False
        return start, end

    def _selected_cliente(self) -> str | None:
        text = self.cliente_filter.currentText().strip()
        if not text or text.casefold() == ALL_CLIENTS_LABEL.casefold():
            return None
        return text

    def _sync_filter_dates_from_current(self):
        step = self._period_step()
        if step == "month":
            start = self._current_day.replace(day=1)
            if start.month == 12:
                end = date(start.year + 1, 1, 1) - timedelta(days=1)
            else:
                end = date(start.year, start.month + 1, 1) - timedelta(days=1)
        elif step == "day":
            start = end = self._current_day
        else:
            start = self._current_day - timedelta(days=self._current_day.weekday())
            end = start + timedelta(days=6)
        self._updating_filters = True
        self.date_from.setDate(self._to_qdate(start))
        self.date_to.setDate(self._to_qdate(end))
        self._updating_filters = False

    def _fill_cliente_combo(self, clients: list[str]) -> bool:
        """Atualiza o combo. Retorna True se a seleção atual foi limpa."""
        current = self._selected_cliente()
        selection_cleared = False
        self._updating_filters = True
        self.cliente_filter.blockSignals(True)
        self.cliente_filter.clear()
        self.cliente_filter.addItem(ALL_CLIENTS_LABEL)
        for client in clients:
            self.cliente_filter.addItem(client)
        if current:
            index = self.cliente_filter.findText(current, Qt.MatchFixedString)
            if index < 0:
                index = 0
                selection_cleared = True
            self.cliente_filter.setCurrentIndex(index)
            if self.cliente_filter.lineEdit() is not None:
                if index == 0:
                    self.cliente_filter.lineEdit().clear()
                else:
                    self.cliente_filter.lineEdit().setText(
                        self.cliente_filter.itemText(index)
                    )
        else:
            self.cliente_filter.setCurrentIndex(0)
            if self.cliente_filter.lineEdit() is not None:
                self.cliente_filter.lineEdit().clear()
        completer = self.cliente_filter.completer()
        if completer is not None:
            completer.setModel(self.cliente_filter.model())
        self.cliente_filter.blockSignals(False)
        self._updating_filters = False
        return selection_cleared

    def _apply_filters(self):
        start, _end = self._filter_range()
        self._current_day = start
        self._update_date_label()
        self.refresh()

    def _clear_cliente_filter(self):
        self._updating_filters = True
        self.cliente_filter.setCurrentIndex(0)
        if self.cliente_filter.lineEdit() is not None:
            self.cliente_filter.lineEdit().clear()
        self._updating_filters = False
        self.refresh()

    def _on_cliente_changed(self, _index: int):
        if self._updating_filters:
            return
        self.refresh()

    def _on_family_changed(self, family_id: int):
        if family_id == 1:
            self._family = self.FAMILY_STATUS
            self._view_mode = "status"
        elif family_id == 2:
            self._family = self.FAMILY_RESOURCES
            self._view_mode = "resources"
        else:
            self._family = self.FAMILY_AGENDA
            if self._view_mode not in {"list", "day", "week", "month"}:
                self._view_mode = "list"
                self.list_button.setChecked(True)
        self._sync_toolbar_visibility()
        self._update_date_label()
        self.refresh()

    def _on_mode_changed(self, mode_id: int):
        self._family = self.FAMILY_AGENDA
        self.agenda_family_button.setChecked(True)
        self._view_mode = {0: "list", 1: "day", 2: "week", 3: "month"}.get(
            mode_id, "list"
        )
        self._sync_toolbar_visibility()
        self._sync_filter_dates_from_current()
        self._update_date_label()
        self.refresh()

    def _sync_toolbar_visibility(self):
        agenda = self._family == self.FAMILY_AGENDA
        for button in (
            self.list_button,
            self.day_button,
            self.week_button,
            self.month_button,
        ):
            button.setVisible(agenda)

    def _period_step(self) -> str:
        if self._view_mode in {"list", "week", "status", "resources"}:
            return "week"
        if self._view_mode == "month":
            return "month"
        return "day"

    def _go_previous(self):
        step = self._period_step()
        if step == "month":
            year, month = self._current_day.year, self._current_day.month - 1
            if month < 1:
                month, year = 12, year - 1
            self._current_day = date(year, month, 1)
        elif step == "week":
            self._current_day -= timedelta(days=7)
        else:
            self._current_day -= timedelta(days=1)
        self._sync_filter_dates_from_current()
        self._update_date_label()
        self.refresh()

    def _go_next(self):
        step = self._period_step()
        if step == "month":
            year, month = self._current_day.year, self._current_day.month + 1
            if month > 12:
                month, year = 1, year + 1
            self._current_day = date(year, month, 1)
        elif step == "week":
            self._current_day += timedelta(days=7)
        else:
            self._current_day += timedelta(days=1)
        self._sync_filter_dates_from_current()
        self._update_date_label()
        self.refresh()

    def _go_today(self):
        self._current_day = date.today()
        self._sync_filter_dates_from_current()
        self._update_date_label()
        self.refresh()

    def _open_day_from_summary(self, day: date):
        self._current_day = day
        self._family = self.FAMILY_AGENDA
        self.agenda_family_button.setChecked(True)
        self.day_button.setChecked(True)
        self._view_mode = "day"
        self._sync_toolbar_visibility()
        self._sync_filter_dates_from_current()
        self._update_date_label()
        self.refresh()

    def _update_date_label(self):
        start, end = self._filter_range()
        if self._view_mode == "month":
            months = (
                "janeiro", "fevereiro", "março", "abril", "maio", "junho",
                "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
            )
            text = (
                f"{months[self._current_day.month - 1]} de {self._current_day.year}"
                f" · filtro {start.strftime('%d/%m/%Y')} — {end.strftime('%d/%m/%Y')}"
            )
        elif self._view_mode == "day":
            text = (
                f"{self._current_day.strftime('%d/%m/%Y')}"
                f" · filtro {start.strftime('%d/%m/%Y')} — {end.strftime('%d/%m/%Y')}"
            )
        else:
            text = f"{start.strftime('%d/%m/%Y')} — {end.strftime('%d/%m/%Y')}"
        self.date_label.setText(text)

    def refresh(self, *, sync_remote: bool = False):
        if not self.controller.is_configured():
            return
        if self._worker is not None and self._worker.isRunning():
            return

        mode = self._view_mode
        current_day = self._current_day
        range_start, range_end = self._filter_range()
        cliente = self._selected_cliente()

        def operation():
            return self.controller.fetch_programacoes_schedule(
                mode,
                current_day,
                sync_remote=sync_remote,
                range_start=range_start,
                range_end=range_end,
                cliente=cliente,
            )

        self.refresh_button.setEnabled(False)
        self.apply_filters_button.setEnabled(False)
        self._worker = AppSheetWorker(operation, parent=self)
        self._worker.succeeded.connect(self._on_loaded)
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _show_filter_prompt(self):
        self.board.clear_prompt(
            "Defina o intervalo/cliente e clique em Filtrar ou Atualizar."
        )
        self.date_label.setToolTip(
            "Defina o intervalo de datas e o cliente, depois filtre."
        )

    def _on_worker_finished(self):
        worker = self.sender()
        if worker is not None:
            worker.deleteLater()
        if self._worker is worker:
            self._worker = None
        self.refresh_button.setEnabled(True)
        self.apply_filters_button.setEnabled(True)

    def _on_loaded(self, payload: dict):
        mode = payload.get("mode", "list")
        day = payload.get("day")
        events = payload.get("events")
        self._fill_cliente_combo(list(payload.get("clients") or []))
        if mode == "list":
            self.board.show_list(events or [])
        elif mode == "status":
            self.board.show_status(events or [])
        elif mode == "resources":
            self.board.show_resources(payload.get("week_days", []), events or [])
        elif mode == "week":
            self.board.show_week(payload.get("week_days", []), events or {})
        elif mode == "month":
            self.board.show_month(payload.get("month_start") or day, events or {})
        else:
            self.board.show_day(day, events or [])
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
        dialog.loading_allocation_requested.connect(self._open_loading_allocation)
        dialog.alter_loading_requested.connect(self._open_loading_allocation_for_transport)
        dialog.release_loading_schedule_requested.connect(
            lambda prog, transport, d=dialog: self._release_loading_for_schedule(
                prog, transport, on_success=d.refresh_data
            )
        )
        dialog.unrelease_loading_schedule_requested.connect(
            lambda prog, transport, d=dialog: self._unrelease_loading_for_schedule(
                prog, transport, on_success=d.refresh_data
            )
        )
        dialog.delete_requested.connect(lambda r=event.raw: self._delete_programacao(r))
        dialog.add_related_requested.connect(
            lambda ref, source, d=dialog: self._add_related_record(
                ref.target_table,
                source,
                on_success=d.refresh_data,
            )
        )
        dialog.edit_related_requested.connect(
            lambda table, row, d=dialog: self._edit_related_record(
                table,
                row,
                on_success=d.refresh_data,
            )
        )
        dialog.delete_related_requested.connect(
            lambda table, row, d=dialog: self._delete_related_record(
                table,
                row,
                on_success=d.refresh_data,
            )
        )
        dialog.exec()

    def _open_loading_allocation(self, programacao: dict):
        self._open_loading_allocation_for_transport(programacao, None)

    def _open_loading_allocation_for_transport(self, programacao: dict, transport: dict | None):
        try:
            dialog = LoadingAllocationDialog(
                self.controller,
                programacao,
                parent=self,
                transport=transport,
            )
            dialog.exec()
        except Exception as error:  # noqa: BLE001 - apresentado ao usuario
            QMessageBox.critical(self, "Montagem de carga", str(error))
            return
        self.refresh(sync_remote=False)

    def _release_loading_for_schedule(self, programacao: dict, transport: dict, on_success=None):
        from app.ui.pages.cargas_disponiveis_page import prompt_release_for_scheduling

        details = prompt_release_for_scheduling(self, self.controller)
        if details is None:
            return
        initial, transportadora = details
        try:
            updated = self.controller.release_loading_transport_for_scheduling(
                transport,
                initial,
                transportadora=transportadora,
            )
        except Exception as error:  # noqa: BLE001
            QMessageBox.critical(self, "Disponibilizar", str(error))
            return
        QMessageBox.information(
            self,
            "Disponibilizar",
            (
                f"Carga {updated.get('NumeroTransporte') or updated.get('TransporteId')} "
                "disponibilizada.\n"
                "Na Agenda Home, abra Pendentes de agendamento para escolher a janela."
            ),
        )
        if callable(on_success):
            on_success()
        self.refresh(sync_remote=False)

    def _unrelease_loading_for_schedule(self, programacao: dict, transport: dict, on_success=None):
        number = (
            transport.get("NumeroTransporte")
            or transport.get("TransporteId")
            or "esta carga"
        )
        answer = QMessageBox.question(
            self,
            "Indisponibilizar",
            (
                f"Remover a carga {number} da fila de agendamento?\n"
                "Ela voltara para Separada fisicamente."
            ),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        try:
            self.controller.unrelease_loading_transport_from_scheduling(transport)
        except Exception as error:  # noqa: BLE001
            QMessageBox.critical(self, "Indisponibilizar", str(error))
            return
        QMessageBox.information(
            self,
            "Indisponibilizar",
            "Carga indisponibilizada. Ela aguarda nova disponibilizacao.",
        )
        if callable(on_success):
            on_success()
        self.refresh(sync_remote=False)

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

    def _add_related_record(self, table_name: str, parent_record: dict, on_success=None):
        table = self.controller.get_table(table_name)
        if table is None:
            QMessageBox.information(
                self,
                "Adicionar filho",
                f"Tabela '{table_name}' nao encontrada.",
            )
            return
        initial = self.controller.related_initial_values(table_name, parent_record)
        dialog = TerminalRecordDialog(
            table,
            initial_values=initial,
            parent=self,
            prepare_new_row=self.controller.prepare_new_row,
            formula_engine=self.controller.formula_engine,
            ref_options_loader=self.controller.ref_options,
        )
        if dialog.exec() != QDialog.Accepted:
            return
        if self._worker is not None and self._worker.isRunning():
            return

        self._worker = AppSheetWorker(
            lambda: self.controller.add_rows(table_name, [dialog.values()]),
            parent=self,
        )

        def completed(_result):
            self.refresh(sync_remote=False)
            if callable(on_success):
                on_success()

        self._worker.succeeded.connect(completed)
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _edit_related_record(self, table_name: str, record: dict, on_success=None):
        table = self.controller.get_table(table_name)
        if table is None:
            QMessageBox.information(
                self,
                "Editar filho",
                f"Tabela '{table_name}' nao encontrada.",
            )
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
        if self._worker is not None and self._worker.isRunning():
            return
        self._worker = AppSheetWorker(
            lambda: self.controller.edit_rows(table_name, [dialog.values()]),
            parent=self,
        )

        def completed(_result):
            self.refresh(sync_remote=False)
            if callable(on_success):
                on_success()

        self._worker.succeeded.connect(completed)
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _delete_related_record(self, table_name: str, record: dict, on_success=None):
        answer = QMessageBox.question(
            self,
            "Excluir filho",
            f"Excluir o registro selecionado de '{table_name}'?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        if self._worker is not None and self._worker.isRunning():
            return

        def operation():
            if table_name == "Transportes":
                return self.controller.delete_transport(record)
            return self.controller.delete_rows(table_name, [record])

        self._worker = AppSheetWorker(operation, parent=self)

        def completed(_result):
            self.refresh(sync_remote=False)
            if callable(on_success):
                on_success()

        self._worker.succeeded.connect(completed)
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _delete_programacao(self, record: dict):
        title = (
            record.get("Nome Cliente")
            or record.get("Cliente")
            or record.get("Chave")
            or "esta programação"
        )
        answer = QMessageBox.question(
            self,
            "Excluir programação",
            (
                f"Excluir {title} e todos os seus filhos?\n\n"
                "Esta ação remove materiais, transportes da programação e eventos "
                "vinculados aos transportes."
            ),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        if self._worker is not None and self._worker.isRunning():
            return
        self._worker = AppSheetWorker(
            lambda: self.controller.delete_programacao(record),
            parent=self,
        )
        self._worker.succeeded.connect(lambda _result: self.refresh(sync_remote=False))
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
