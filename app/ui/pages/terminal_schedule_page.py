"""Visão de agenda — Carregamentos e Descargas lado a lado."""

from __future__ import annotations

import json
from datetime import date, timedelta

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCalendarWidget,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.services.appsheet.schedule_service import SCHEDULE_SOURCES, ScheduleEvent
from app.services.sefaz_nfe_distribution_service import (
    distribution_settings,
    environment_certificate_password,
)
from app.ui.components.schedule_calendar import SchedulePanel
from app.ui.pages.cargas_disponiveis_page import CargasDisponiveisPage
from app.ui.pages.loading_allocation_dialog import LoadingAllocationDialog
from app.ui.pages.terminal_detail_dialog import TerminalDetailDialog
from app.ui.pages.terminal_record_dialog import TerminalRecordDialog
from app.ui.pages.terminal_transport_selected_dialog import (
    TerminalTransportSelectedDialog,
)
from app.ui.workers.appsheet_worker import AppSheetWorker


class TerminalSchedulePage(QWidget):
    def __init__(self, controller, *, embedded: bool = False):
        super().__init__()
        self.controller = controller
        self._worker = None
        self._current_day = date.today()
        self._view_mode = "day"
        self._event_style = "duration"
        self._agenda_scope = "scheduled"  # scheduled | pending
        self._loaded_once = False
        self._embedded = embedded
        self._after_worker_callback = None
        self.setObjectName("TerminalSchedulePage")
        self._build_ui()
        self._connect_events()
        self._update_date_label()
        self._show_filter_prompt()
        self._sync_scope_visibility()

    def showEvent(self, event):
        super().showEvent(event)
        if not self._loaded_once:
            self._loaded_once = True
            self._show_filter_prompt()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)

        toolbar_host = QFrame()
        toolbar_host.setObjectName("ScheduleToolbar")
        toolbar = QHBoxLayout(toolbar_host)
        toolbar.setContentsMargins(16, 12, 16, 12)
        toolbar.setSpacing(10)

        self.scope_group = QButtonGroup(self)
        self.scheduled_scope_button = QPushButton("Cargas agendadas")
        self.scheduled_scope_button.setObjectName("ScheduleModeButton")
        self.scheduled_scope_button.setCheckable(True)
        self.scheduled_scope_button.setChecked(True)
        self.pending_scope_button = QPushButton("Pendentes de agendamento")
        self.pending_scope_button.setObjectName("ScheduleModeButton")
        self.pending_scope_button.setCheckable(True)
        self.scope_group.addButton(self.scheduled_scope_button, 0)
        self.scope_group.addButton(self.pending_scope_button, 1)
        toolbar.addWidget(self.scheduled_scope_button)
        toolbar.addWidget(self.pending_scope_button)
        toolbar.addSpacing(12)

        self.mode_group = QButtonGroup(self)
        self.day_button = QPushButton("DIA")
        self.day_button.setObjectName("ScheduleModeButton")
        self.day_button.setCheckable(True)
        self.day_button.setChecked(True)
        self.week_button = QPushButton("Semana")
        self.week_button.setObjectName("ScheduleModeButton")
        self.week_button.setCheckable(True)
        self.month_button = QPushButton("Mês")
        self.month_button.setObjectName("ScheduleModeButton")
        self.month_button.setCheckable(True)
        self.mode_group.addButton(self.day_button, 0)
        self.mode_group.addButton(self.week_button, 1)
        self.mode_group.addButton(self.month_button, 2)
        for button in (self.day_button, self.week_button, self.month_button):
            toolbar.addWidget(button)

        toolbar.addSpacing(12)
        self.style_label = QLabel("Exibição:")
        self.style_label.setStyleSheet("color:#64748b; font-weight:600;")
        toolbar.addWidget(self.style_label)
        self.style_group = QButtonGroup(self)
        self.duration_button = QPushButton("Duração")
        self.duration_button.setObjectName("ScheduleModeButton")
        self.duration_button.setCheckable(True)
        self.duration_button.setChecked(True)
        self.duration_button.setToolTip(
            "Blocos do horário de início até o fim da operação"
        )
        self.start_only_button = QPushButton("Só horário")
        self.start_only_button.setObjectName("ScheduleModeButton")
        self.start_only_button.setCheckable(True)
        self.start_only_button.setToolTip(
            "Linha apenas no horário agendado do transporte"
        )
        self.style_group.addButton(self.duration_button, 0)
        self.style_group.addButton(self.start_only_button, 1)
        toolbar.addWidget(self.duration_button)
        toolbar.addWidget(self.start_only_button)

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
        self.refresh_button.setToolTip("Recarrega a agenda do backend ativo")
        self.sync_button = QPushButton("Atualizar Neon")
        self.sync_button.setObjectName("AppSheetPrimaryButton")
        self.sync_button.setToolTip(
            "Recalcula a agenda usando somente a base Neon"
        )
        self.add_discharge_button = QPushButton("Adicionar")
        self.add_discharge_button.setObjectName("AppSheetPrimaryButton")
        self.add_discharge_button.setToolTip(
            "Cria um transporte e permite definir se sera descarga ou carregamento"
        )
        toolbar.addWidget(self.add_discharge_button)
        toolbar.addWidget(self.refresh_button)
        toolbar.addWidget(self.sync_button)
        if self._embedded:
            self.sync_button.hide()
        layout.addWidget(toolbar_host)

        self.content_stack = QStackedWidget()
        self.agenda_panel = SchedulePanel("Agenda operacional")
        self.carregamentos_panel = self.agenda_panel
        self.descargas_panel = self.agenda_panel
        self.content_stack.addWidget(self.agenda_panel)

        self.pending_page = CargasDisponiveisPage(
            self.controller, embedded=True, parent=self
        )
        self.content_stack.addWidget(self.pending_page)
        layout.addWidget(self.content_stack, 1)

        self.legend = QFrame()
        self.legend.setObjectName("ScheduleLegend")
        legend_layout = QHBoxLayout(self.legend)
        legend_layout.setContentsMargins(16, 10, 16, 10)
        legend_layout.setSpacing(8)
        legend_title = QLabel("Status por cor")
        legend_title.setObjectName("ScheduleLegendTitle")
        legend_layout.addWidget(legend_title)
        for label, color in (
            ("Aguardando motorista", "#B45309"),
            ("Em carga/descarga", "#155E75"),
            ("Disponível", "#22C55E"),
            ("Aguardando", "#B45309"),
            ("Aguardando registro", "#ef4444"),
            ("Devolução simbólica", "#c026d3"),
            ("Finalizado", "#94a3b8"),
        ):
            swatch = QLabel(label)
            swatch.setObjectName("ScheduleLegendSwatch")
            swatch.setAlignment(Qt.AlignCenter)
            swatch.setStyleSheet(
                f"background:{color}; color:#18212F; border-radius:8px; "
                "padding:5px 10px; font-weight:600; font-size:11px;"
            )
            legend_layout.addWidget(swatch)
        legend_layout.addStretch()
        layout.addWidget(self.legend)

    def _connect_events(self):
        self.scope_group.idClicked.connect(self._on_scope_changed)
        self.mode_group.idClicked.connect(self._on_mode_changed)
        self.style_group.idClicked.connect(self._on_event_style_changed)
        self.prev_button.clicked.connect(self._go_previous)
        self.next_button.clicked.connect(self._go_next)
        self.today_button.clicked.connect(self._go_today)
        self.refresh_button.clicked.connect(lambda: self.refresh(sync_remote=False))
        self.sync_button.clicked.connect(lambda: self.refresh(sync_remote=True))
        self.add_discharge_button.clicked.connect(self._add_transport_flow)
        self.agenda_panel.event_clicked.connect(self._open_event)
        self.agenda_panel.day_clicked.connect(self._open_day_from_month)
        self.pending_page.changed.connect(self._on_pending_changed)

    def _on_scope_changed(self, scope_id: int):
        self._agenda_scope = "pending" if scope_id == 1 else "scheduled"
        self._sync_scope_visibility()
        self.refresh(sync_remote=False)

    def _sync_scope_visibility(self):
        pending = self._agenda_scope == "pending"
        self.content_stack.setCurrentIndex(1 if pending else 0)
        self.legend.setVisible(not pending)
        for widget in (
            self.day_button,
            self.week_button,
            self.month_button,
            self.style_label,
            self.duration_button,
            self.start_only_button,
            self.prev_button,
            self.today_button,
            self.next_button,
            self.date_label,
            self.add_discharge_button,
        ):
            widget.setVisible(not pending)
        self.refresh_button.setToolTip(
            "Recarrega a fila de cargas pendentes"
            if pending
            else "Recarrega a agenda do backend ativo"
        )

    def _on_pending_changed(self):
        # Mantem o contador/tooltip da toolbar coerente ao filtrar a fila.
        if self._agenda_scope == "pending":
            self.date_label.setText("Pendentes de agendamento")

    def _on_event_style_changed(self, style_id: int):
        self._event_style = "start_only" if style_id == 1 else "duration"
        self.agenda_panel.set_event_style(self._event_style)

    def _show_filter_prompt(self):
        if self._agenda_scope == "pending":
            return
        self.agenda_panel.set_day(self._current_day, [])
        self.date_label.setToolTip(
            "Selecione o período e clique em Atualizar para carregar a agenda."
        )

    def _on_mode_changed(self, mode_id: int):
        if mode_id == 0:
            self._view_mode = "day"
        elif mode_id == 1:
            self._view_mode = "week"
        else:
            self._view_mode = "month"
        self._update_date_label()
        self.refresh()

    def _go_previous(self):
        if self._view_mode == "month":
            year = self._current_day.year
            month = self._current_day.month - 1
            if month < 1:
                month = 12
                year -= 1
            self._current_day = date(year, month, 1)
        elif self._view_mode == "week":
            self._current_day -= timedelta(days=7)
        else:
            self._current_day -= timedelta(days=1)
        self._update_date_label()
        self.refresh()

    def _go_next(self):
        if self._view_mode == "month":
            year = self._current_day.year
            month = self._current_day.month + 1
            if month > 12:
                month = 1
                year += 1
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

    def _update_date_label(self):
        if self._view_mode == "week":
            week_start = self._week_start(self._current_day)
            week_end = week_start + timedelta(days=6)
            text = f"{week_start.strftime('%d/%m/%Y')} — {week_end.strftime('%d/%m/%Y')}"
        elif self._view_mode == "month":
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
            text = f"{months[self._current_day.month - 1]} de {self._current_day.year}"
        else:
            weekday = [
                "segunda-feira",
                "terça-feira",
                "quarta-feira",
                "quinta-feira",
                "sexta-feira",
                "sábado",
                "domingo",
            ][self._current_day.weekday()]
            text = f"{weekday}, {self._current_day.strftime('%d/%m/%Y')}"
        self.date_label.setText(text)

    @staticmethod
    def _week_start(day: date) -> date:
        return day - timedelta(days=day.weekday())

    def refresh(self, *, sync_remote: bool = False):
        if not self.controller.is_configured():
            return
        if self._agenda_scope == "pending":
            self.pending_page.refresh()
            return
        if self._worker is not None and self._worker.isRunning():
            return

        self._update_date_label()
        mode = self._view_mode
        current_day = self._current_day
        # Nunca recalcular automaticamente na abertura do app; a leitura local
        # precisa continuar imediata para o usuario.
        needs_sync = bool(sync_remote)

        def operation():
            return self.controller.fetch_schedule(
                mode,
                current_day,
                sync_remote=needs_sync,
            )

        self.refresh_button.setEnabled(False)
        self.sync_button.setEnabled(False)
        status = "Atualizando Neon..." if needs_sync else "Consultando agenda..."
        self.date_label.setToolTip(status)
        self._worker = AppSheetWorker(operation, parent=self)
        self._worker.succeeded.connect(self._on_schedule_loaded)
        self._worker.failed.connect(self._on_schedule_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _on_worker_finished(self):
        worker = self.sender()
        if worker is not None:
            worker.deleteLater()
        if self._worker is worker:
            self._worker = None
        self.refresh_button.setEnabled(True)
        self.sync_button.setEnabled(True)
        callback = self._after_worker_callback
        self._after_worker_callback = None
        if callable(callback):
            callback()

    def _open_day_from_month(self, day: date):
        self._current_day = day
        self.day_button.setChecked(True)
        self._view_mode = "day"
        self._update_date_label()
        self.refresh()

    def _on_schedule_loaded(self, payload: dict):
        self.refresh_button.setEnabled(True)
        self.sync_button.setEnabled(True)
        mode = payload.get("mode", "day")
        current_day = payload.get("day")
        if mode == "week":
            week_days = payload.get("week_days", [])
            for source in SCHEDULE_SOURCES:
                source_key = source.operation_type or source.table
                events_by_day = payload["events_by_source"].get(source_key, {})
                self._panel_for_source(source_key).set_week(week_days, events_by_day)
        elif mode == "month":
            month_start = payload.get("month_start") or (
                current_day.replace(day=1) if current_day else date.today().replace(day=1)
            )
            for source in SCHEDULE_SOURCES:
                source_key = source.operation_type or source.table
                events_by_day = payload["events_by_source"].get(source_key, {})
                self._panel_for_source(source_key).set_month(month_start, events_by_day)
        else:
            for source in SCHEDULE_SOURCES:
                source_key = source.operation_type or source.table
                events = payload["events_by_source"].get(source_key, [])
                self._panel_for_source(source_key).set_day(current_day, events)

        self.agenda_panel.set_event_style(self._event_style)

        if mode == "month":
            descarga_count = sum(
                len(v) for v in payload["events_by_source"].get("Descarga", {}).values()
            )
            carga_count = sum(
                len(v) for v in payload["events_by_source"].get("Carregamento", {}).values()
            )
        elif mode == "week":
            descarga_count = sum(
                len(v) for v in payload["events_by_source"].get("Descarga", {}).values()
            )
            carga_count = sum(
                len(v) for v in payload["events_by_source"].get("Carregamento", {}).values()
            )
        else:
            descarga_count = len(payload["events_by_source"].get("Descarga", []))
            carga_count = len(payload["events_by_source"].get("Carregamento", []))
        if mode == "day" and descarga_count == 0 and carga_count > 0:
            self.date_label.setToolTip(
                "Há carregamentos neste dia, mas nenhuma descarga em CampoLivre2 "
                "na base. Navegue para 02/07 ou 08/07, ou clique em Atualizar Neon."
            )
        elif not self.controller.has_local_data("Transportes"):
            self.date_label.setToolTip("Sem dados carregados. Clique em Atualizar Neon.")
        else:
            self.date_label.setToolTip("Agenda carregada do backend ativo.")

    def _panel_for_source(self, table_name: str) -> SchedulePanel:
        if table_name == "Carregamento":
            return self.carregamentos_panel
        return self.descargas_panel

    def _on_schedule_failed(self, message: str):
        self.refresh_button.setEnabled(True)
        self.sync_button.setEnabled(True)
        if "Payload enviado ao SAP:" in str(message) or "Resposta bruta SAP:" in str(message):
            summary = str(message).split("\n\n", 1)[0]
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Critical)
            box.setWindowTitle("Retorno SAP/Fiori")
            box.setText(summary)
            box.setDetailedText(str(message))
            box.exec()
            return
        QMessageBox.critical(self, "Agenda", message)

    def _open_event(self, event: ScheduleEvent):
        table = self.controller.get_table(event.table_name)
        if table is None:
            return
        if self._worker is not None and self._worker.isRunning():
            return
        self._show_selected(event)
        return

        self.date_label.setToolTip("Preparando NFs / lotes / romaneio...")
        self.refresh_button.setEnabled(False)
        self.sync_button.setEnabled(False)

        def operation():
            # Sync leve só do que falta no cache (sequencial, limite reduzido)
            self.controller.ensure_related_tables(event.table_name)
            return event

        self._worker = AppSheetWorker(operation, parent=self)
        self._worker.succeeded.connect(lambda _result, ev=event: self._show_selected(ev))
        self._worker.failed.connect(
            lambda message, ev=event: self._show_selected_after_error(ev, message)
        )
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _show_selected_after_error(self, event: ScheduleEvent, message: str):
        # Ainda abre com o cache disponível; avisa o usuário.
        self.date_label.setToolTip(str(message or ""))
        self._show_selected(event)

    def _show_selected(self, event: ScheduleEvent):
        table_name = event.table_name
        raw_record = event.raw
        if event.table_name == "Agendamentos":
            transport = self.controller.service.find_transport(event.raw, enrich=False)
            if transport:
                table_name = "Transportes"
                raw_record = transport
        table = self.controller.get_table(table_name)
        if table is None:
            return
        record = dict(raw_record)

        def related_loader(reference, source_record):
            return self.controller.find_related(reference, source_record)

        dialog = TerminalTransportSelectedDialog(
            table,
            record,
            related_loader=related_loader,
            parent=self,
        )
        dialog.open_details_requested.connect(
            lambda r=raw_record, t=table_name: self._open_details(t, r)
        )
        dialog.edit_requested.connect(
            lambda r=record, t=table_name, d=dialog: self._edit_record(
                t, r, on_success=d.refresh_data
            )
        )
        dialog.add_invoice_requested.connect(
            lambda r=record, d=dialog: self._add_transport_invoice(
                r, on_success=d.refresh_data
            )
        )
        dialog.refresh_requested.connect(
            lambda source, r=record, d=dialog: self._refresh_transport_dialog(r, d, source)
        )
        dialog.sap_action_requested.connect(
            lambda action, r=record, d=dialog: self._run_sap_action(r, d, action)
        )
        dialog.import_sap_lotes_requested.connect(
            lambda r=record, d=dialog: self._import_sap_lotes_spreadsheet(r, d)
        )
        dialog.delete_transport_requested.connect(
            lambda r=record, d=dialog: self._delete_transport(r, d)
        )
        dialog.add_photo_requested.connect(
            lambda r=record, d=dialog: self._add_transport_photo(r, d)
        )
        dialog.delete_photo_requested.connect(
            lambda photo, d=dialog: self._delete_transport_photo(photo, d)
        )
        dialog.export_checklist_pdf_requested.connect(
            lambda r=record: self._export_transport_checklist_pdf(r)
        )
        dialog.refresh_invoice_requested.connect(
            lambda table, invoice, source, r=record, d=dialog: self._refresh_invoice_row(
                r,
                d,
                table,
                invoice,
                source,
            )
        )
        dialog.refresh_lot_requested.connect(
            lambda table, lot, r=record, d=dialog: self._refresh_lot_row(
                r,
                d,
                table,
                lot,
            )
        )
        dialog.row_activated.connect(self._open_related_row)
        dialog.schedule_stage_requested.connect(
            lambda agendamento, stage, d=dialog: self._register_schedule_stage(
                agendamento,
                stage,
                detail_table="Transportes",
                on_success=d.refresh_data,
            )
        )
        dialog.exec()

    def _add_transport_flow(self):
        if self._worker is not None and self._worker.isRunning():
            return
        seed = self._ask_transport_seed()
        if not seed:
            return
        if seed["operation"] == "Descarga":
            def operation():
                return self.controller.create_discharge_transport(
                    seed["transport_number"],
                    seed["trailer_plate"],
                    seed.get("trailer2_plate", ""),
                )

            self._worker = AppSheetWorker(operation, parent=self)
            self._worker.succeeded.connect(self._on_discharge_created)
        else:
            self._worker = AppSheetWorker(
                lambda: self.controller.create_transport(
                    "Carregamento",
                    seed["transport_number"],
                ),
                parent=self,
            )
            self._worker.succeeded.connect(self._on_loading_created)
        self._worker.failed.connect(self._on_schedule_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _ask_transport_seed(self) -> dict | None:
        dialog = QDialog(self)
        dialog.setWindowTitle("Adicionar transporte")
        layout = QVBoxLayout(dialog)
        form = QFormLayout()
        operation = QComboBox()
        operation.addItems(("Descarga", "Carregamento"))
        transport = QLineEdit()
        transport.setPlaceholderText("Ex.: 6101731874")
        trailer = QLineEdit()
        trailer.setPlaceholderText("Obrigatoria somente para descarga")
        trailer2 = QLineEdit()
        trailer2.setPlaceholderText("Opcional")
        form.addRow("Operacao", operation)
        form.addRow("Numero do transporte", transport)
        form.addRow("Carreta principal", trailer)
        form.addRow("Carreta 2", trailer2)
        layout.addLayout(form)

        def update_vehicle_fields():
            is_discharge = operation.currentText() == "Descarga"
            trailer.setEnabled(is_discharge)
            trailer2.setEnabled(is_discharge)
            trailer.setPlaceholderText(
                "Placa obrigatoria para consulta SAP"
                if is_discharge
                else "Nao necessario para carregamento"
            )

        operation.currentTextChanged.connect(lambda _text: update_vehicle_fields())
        update_vehicle_fields()

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        number = "".join(char for char in transport.text() if char.isdigit())
        plate = self._normalize_plate(trailer.text())
        if not number:
            QMessageBox.warning(self, "Transporte", "Informe o numero do transporte.")
            return None
        operation_value = operation.currentText()
        if operation_value == "Descarga" and not plate:
            QMessageBox.warning(
                self,
                "Descarga",
                "Informe a placa da carreta principal para consulta no SAP Fiori.",
            )
            return None
        return {
            "operation": operation_value,
            "transport_number": number,
            "trailer_plate": plate,
            "trailer2_plate": self._normalize_plate(trailer2.text()),
        }

    @staticmethod
    def _normalize_plate(value: str) -> str:
        return str(value or "").strip().upper().replace("-", "").replace(" ", "")

    def _on_discharge_created(self, transport: dict):
        self._after_worker_callback = (
            lambda t=dict(transport or {}): self._start_first_discharge_invoice(t)
        )

    def _on_loading_created(self, _transport: dict):
        self._after_worker_callback = self._show_loading_created_message

    def _show_loading_created_message(self):
        self.refresh(sync_remote=False)
        QMessageBox.information(
            self,
            "Carregamento",
            "Transporte de carregamento criado. Selecione uma janela para agenda-lo.",
        )

    def _start_first_discharge_invoice(self, transport: dict):
        QMessageBox.information(
            self,
            "Descarga",
            "Transporte de descarga criado. Agora informe a primeira NF-e.",
        )
        self._add_transport_invoice(
            transport,
            on_success=lambda: self._after_discharge_invoice_added(
                transport,
                first_invoice=True,
            ),
        )

    def _open_details(self, table_name: str, record: dict):
        table = self.controller.get_table(table_name)
        if table is None:
            return

        def related_loader(reference, source_record):
            return self.controller.find_related(reference, source_record)

        detail = TerminalDetailDialog(
            table,
            record,
            related_loader=related_loader,
            parent=self,
        )
        detail.edit_requested.connect(
            lambda r=record, t=table_name, d=detail: self._edit_record(
                t, r, on_success=d.refresh_data
            )
        )
        detail.add_invoice_requested.connect(
            lambda r=record, d=detail: self._add_transport_invoice(
                r, on_success=d.refresh_data
            )
        )
        detail.refresh_requested.connect(
            lambda r=record, d=detail: self._refresh_transport_dialog(r, d)
        )
        detail.add_photo_requested.connect(
            lambda r=record, d=detail: self._add_transport_photo(r, d)
        )
        detail.delete_photo_requested.connect(
            lambda photo, d=detail: self._delete_transport_photo(photo, d)
        )
        detail.add_related_requested.connect(
            lambda ref, source, d=detail: self._add_related_record(
                ref.target_table,
                source,
                on_success=d.refresh_data,
            )
        )
        detail.edit_related_requested.connect(
            lambda target_table, row, d=detail: self._edit_related_record(
                target_table,
                row,
                on_success=d.refresh_data,
            )
        )
        detail.delete_related_requested.connect(
            lambda target_table, row, d=detail: self._delete_related_record(
                target_table,
                row,
                on_success=d.refresh_data,
            )
        )
        detail.related_detail_requested.connect(self._open_related_row)
        detail.schedule_stage_requested.connect(
            lambda agendamento, stage, d=detail, t=table_name: self._register_schedule_stage(
                agendamento,
                stage,
                detail_table=t,
                on_success=d.refresh_data,
            )
        )
        if table_name in {"Programações"}:
            detail.loading_allocation_requested.connect(self._open_loading_allocation)
            detail.alter_loading_requested.connect(self._open_loading_allocation_for_transport)
            detail.release_loading_schedule_requested.connect(
                lambda prog, transport, d=detail: self._release_loading_for_schedule(
                    prog, transport, on_success=d.refresh_data
                )
            )
            detail.unrelease_loading_schedule_requested.connect(
                lambda prog, transport, d=detail: self._unrelease_loading_for_schedule(
                    prog, transport, on_success=d.refresh_data
                )
            )
            detail.delete_requested.connect(
                lambda r=record, d=detail: self._delete_programacao_record(
                    r,
                    on_success=d.refresh_data,
                )
            )
        detail.exec()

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

    def _delete_programacao_record(self, record: dict, on_success=None):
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
                "Esta ação remove materiais, transportes da programação e eventos vinculados aos transportes."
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

        def completed(_result):
            self.refresh(sync_remote=False)
            if callable(on_success):
                on_success()

        self._worker.succeeded.connect(completed)
        self._worker.failed.connect(self._on_schedule_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _add_transport_invoice(self, transport: dict, on_success=None):
        sap_settings = self.controller.config.get("sap_terminal_api", {}) or {}
        sap_homologation = (
            bool(sap_settings.get("enabled", False))
            and str(sap_settings.get("environment") or "homologacao").strip().casefold()
            == "homologacao"
            and str(transport.get("TipoOperacao") or "").strip().casefold() == "descarga"
        )
        key, accepted = QInputDialog.getText(
            self,
            "Inserir NF-e",
            "Informe o numero da NF-e:"
            if sap_homologation
            else "Leia ou informe a chave de acesso da NF-e:",
        )
        if not accepted:
            return
        key = "".join(char for char in key if char.isdigit())
        if sap_homologation:
            if not key:
                QMessageBox.warning(self, "NF-e", "Informe o numero da NF-e.")
                return
        elif len(key) != 44:
            QMessageBox.warning(self, "NF-e", "A chave deve conter 44 digitos.")
            return
        certificate_password = environment_certificate_password(self.controller.config)
        sefaz = distribution_settings(self.controller.config)
        certificate_path = sefaz.get("certificate_path") or self.controller.config.get(
            "certificate_path", ""
        )
        if (
            not sap_homologation
            and bool(sefaz.get("enabled", True))
            and certificate_path
            and not certificate_password
        ):
            certificate_password, accepted = QInputDialog.getText(
                self,
                "Certificado digital",
                "Digite a senha do certificado A1 para baixar o XML na SEFAZ:",
                QLineEdit.EchoMode.Password,
            )
            if not accepted:
                return
        if self._worker is not None and self._worker.isRunning():
            return

        def operation():
            return self.controller.import_transport_invoice(
                transport, key, certificate_password
            )

        self._worker = AppSheetWorker(operation, parent=self)
        def completed(_result):
            def after_finished():
                if callable(on_success):
                    on_success()
                else:
                    self.refresh(sync_remote=False)

            self._after_worker_callback = after_finished

        self._worker.succeeded.connect(completed)
        self._worker.failed.connect(self._on_schedule_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _after_discharge_invoice_added(self, transport: dict, *, first_invoice: bool):
        current = self.controller.service.find_transport(transport, enrich=False)
        if first_invoice:
            self._ask_discharge_schedule_window(current)
        answer = QMessageBox.question(
            self,
            "NF-e da descarga",
            "Ha outra nota fiscal para adicionar nesta descarga?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer == QMessageBox.Yes:
            self._add_transport_invoice(
                current,
                on_success=lambda: self._after_discharge_invoice_added(
                    current,
                    first_invoice=False,
                ),
            )

    def _ask_discharge_schedule_window(self, transport: dict):
        from app.ui.pages.cargas_disponiveis_page import select_schedule_window

        window = select_schedule_window(self, self.controller, "Descarga", transport)
        if not window:
            return
        try:
            self.controller.schedule_transport_window(
                transport,
                window,
                operation="Descarga",
            )
        except Exception as error:
            QMessageBox.warning(self, "Janela de descarga", str(error))
            return
        self.refresh(sync_remote=False)

    def _select_schedule_window(self, operation: str, transport: dict) -> dict | None:
        dialog = QDialog(self)
        dialog.setWindowTitle(f"Agenda de {operation.lower()}")
        dialog.resize(520, 520)

        layout = QVBoxLayout(dialog)
        title = QLabel("Escolha o dia e uma janela disponivel.")
        title.setObjectName("SectionHint")
        layout.addWidget(title)

        calendar = QCalendarWidget()
        calendar.setMinimumDate(QDate.currentDate())
        layout.addWidget(calendar)

        slots_label = QLabel("Janelas disponiveis")
        slots_label.setObjectName("SectionHint")
        layout.addWidget(slots_label)

        slots_list = QListWidget()
        layout.addWidget(slots_list)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        layout.addWidget(buttons)

        def selected_day() -> date:
            qdate = calendar.selectedDate()
            return date(qdate.year(), qdate.month(), qdate.day())

        def reload_slots():
            slots_list.clear()
            try:
                windows = self.controller.available_windows(
                    operation,
                    selected_day(),
                    transport=transport,
                )
            except Exception as error:
                item = QListWidgetItem(f"Erro ao carregar janelas: {error}")
                item.setFlags(item.flags() & ~Qt.ItemIsEnabled)
                slots_list.addItem(item)
                return
            if not windows:
                item = QListWidgetItem("Nenhuma janela disponivel neste dia.")
                item.setFlags(item.flags() & ~Qt.ItemIsEnabled)
                slots_list.addItem(item)
                return
            for window in windows:
                item = QListWidgetItem(str(window.get("Label") or window.get("Hora") or "Janela"))
                item.setData(Qt.UserRole, window)
                slots_list.addItem(item)
            slots_list.setCurrentRow(0)

        def accept_if_selected():
            item = slots_list.currentItem()
            if not item or not item.data(Qt.UserRole):
                QMessageBox.information(
                    dialog,
                    f"Agenda de {operation.lower()}",
                    "Selecione uma janela disponivel.",
                )
                return
            dialog.accept()

        calendar.selectionChanged.connect(reload_slots)
        buttons.accepted.connect(accept_if_selected)
        buttons.rejected.connect(dialog.reject)
        reload_slots()

        if dialog.exec() != QDialog.Accepted:
            return None
        current = slots_list.currentItem()
        return current.data(Qt.UserRole) if current else None

    def _refresh_transport_dialog(
        self,
        transport: dict,
        dialog: TerminalTransportSelectedDialog,
        source: str = "sap",
    ):
        if self._worker is not None and self._worker.isRunning():
            return

        def operation():
            if source == "sap":
                return self.controller.consult_transport_invoices_on_sap(transport)
            if source == "xml":
                return self.controller.refresh_transport_invoices_from_xml(transport)
            if str(transport.get("TipoOperacao") or "").strip().casefold() == "descarga":
                sap_result = self.controller.consult_transport_invoices_on_sap(transport)
                try:
                    xml_result = self.controller.refresh_transport_invoices_from_xml(transport)
                except Exception as error:  # noqa: BLE001 - SAP ja retornou; mostra o detalhe
                    xml_result = {
                        "xml_updated": False,
                        "xml_updated_count": 0,
                        "sap_errors": [{"invoice": "XML", "message": str(error)}],
                    }
                sap_result["xml_updated"] = xml_result.get("xml_updated", False)
                sap_result["xml_updated_count"] = xml_result.get("xml_updated_count", 0)
                sap_result["sap_errors"] = (
                    list(sap_result.get("sap_errors") or [])
                    + list(xml_result.get("sap_errors") or [])
                )
                sap_result["sap_action"] = "Atualizacao SAP e XML"
                return sap_result
            return {"transport": self.controller.sync_transport_detail(transport)}

        self._worker = AppSheetWorker(
            operation, parent=self
        )
        self._worker.succeeded.connect(
            lambda result: self._on_transport_refresh_succeeded(result, dialog)
        )
        self._worker.failed.connect(self._on_schedule_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _run_sap_action(
        self,
        transport: dict,
        dialog: TerminalTransportSelectedDialog,
        action: str,
    ):
        if self._worker is not None and self._worker.isRunning():
            return
        if action == "receipt":
            answer = QMessageBox.question(
                self,
                "Recebimento SAP",
                "Enviar recebimento dos lotes deste transporte para o SAP/Fiori?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return

        def operation():
            if action == "receipt":
                return self.controller.receive_transport_lots_on_sap(transport)
            return self.controller.consult_transport_invoices_on_sap(transport)

        self._worker = AppSheetWorker(operation, parent=self)
        self._worker.succeeded.connect(
            lambda result: self._on_transport_refresh_succeeded(result, dialog)
        )
        self._worker.failed.connect(self._on_schedule_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _import_sap_lotes_spreadsheet(
        self,
        transport: dict,
        dialog: TerminalTransportSelectedDialog,
    ):
        if self._worker is not None and self._worker.isRunning():
            return
        path, _selected = QFileDialog.getOpenFileName(
            self,
            "Importar planilha SAP (Registros)",
            "",
            "Planilhas Excel (*.xlsx *.xlsm);;Todos os arquivos (*.*)",
        )
        if not path:
            return

        def operation():
            return self.controller.import_sap_lotes_spreadsheet(
                path,
                transport=transport,
            )

        self._worker = AppSheetWorker(operation, parent=self)
        self._worker.succeeded.connect(
            lambda result: self._on_sap_lotes_import_succeeded(result, dialog)
        )
        self._worker.failed.connect(self._on_schedule_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _on_sap_lotes_import_succeeded(
        self,
        result,
        dialog: TerminalTransportSelectedDialog,
    ):
        payload = result if isinstance(result, dict) else {}
        transport = payload.get("transport")
        if isinstance(transport, dict):
            dialog.refresh_data(transport)
        else:
            dialog.refresh_data()
        summary = (
            f"Linhas lidas: {payload.get('rows_read', 0)}\n"
            f"Lotes novos: {payload.get('lotes_added', 0)}\n"
            f"Lotes atualizados: {payload.get('lotes_updated', 0)}\n"
            f"Notas Fiscais novas: {payload.get('nfs_added', 0)}\n"
            f"Notas Fiscais atualizadas: {payload.get('nfs_updated', 0)}\n"
            f"Historico NF do lote novos: {payload.get('lote_nf_links_added', 0)}\n"
            f"Historico NF do lote atualizados: {payload.get('lote_nf_links_updated', 0)}\n"
            f"Vinculos Transportes do Lote novos: {payload.get('links_added', 0)}\n"
            f"Vinculos atualizados: {payload.get('links_updated', 0)}\n"
            f"Transportes de descarga encontrados: {payload.get('transports_matched', 0)}"
        )
        QMessageBox.information(
            self,
            "Importacao SAP",
            "Planilha importada para Lotes Operacionais.\n\n" + summary,
        )

    def _refresh_invoice_row(
        self,
        transport: dict,
        dialog: TerminalTransportSelectedDialog,
        _table_name: str,
        invoice: dict,
        source: str = "both",
    ):
        if self._worker is not None and self._worker.isRunning():
            return
        self._worker = AppSheetWorker(
            lambda: self.controller.refresh_transport_invoice(
                transport,
                invoice,
                source=source,
            ),
            parent=self,
        )
        self._worker.succeeded.connect(
            lambda result: self._on_transport_refresh_succeeded(result, dialog)
        )
        self._worker.failed.connect(self._on_schedule_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _refresh_lot_row(
        self,
        transport: dict,
        dialog: TerminalTransportSelectedDialog,
        _table_name: str,
        lot: dict,
    ):
        if self._worker is not None and self._worker.isRunning():
            return
        self._worker = AppSheetWorker(
            lambda: self.controller.refresh_transport_lot(transport, lot),
            parent=self,
        )
        self._worker.succeeded.connect(
            lambda result: self._on_transport_refresh_succeeded(result, dialog)
        )
        self._worker.failed.connect(self._on_schedule_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _on_transport_refresh_succeeded(
        self,
        result,
        dialog: TerminalTransportSelectedDialog,
    ):
        dialog.refresh_data(
            result.get("transport") if isinstance(result, dict) else result
        )
        self._show_sap_response_popup(result)

    def _show_sap_response_popup(self, result) -> None:
        if not isinstance(result, dict) or "sap_rows" not in result:
            return
        rows = result.get("sap_rows") or []
        invoices = result.get("invoices") or []
        errors = result.get("sap_errors") or []
        ok_count = sum(1 for row in rows if getattr(row, "ok", False))
        error_count = (len(rows) - ok_count) + len(errors)
        lot_count = sum(
            1
            for row in rows
            if str((getattr(row, "data", None) or {}).get("Lote") or "").strip()
        )
        summary = (
            f"NFs tentadas: {len(invoices)}\n"
            f"Linhas retornadas: {len(rows)}\n"
            f"OK: {ok_count}\n"
            f"NOK/erros: {error_count}\n"
            f"Lotes retornados: {lot_count}"
        )
        if result.get("xml_updated"):
            summary += f"\nXML atualizado: {result.get('xml_updated_count') or 1}"
        details = self._format_sap_response_details(rows, errors)
        message = QMessageBox(self)
        message.setIcon(QMessageBox.Information)
        action = str(result.get("sap_action") or "Acao SAP")
        message.setWindowTitle("Retorno SAP/Fiori")
        message.setText(f"{action} concluida.")
        message.setInformativeText(summary)
        if details:
            message.setDetailedText(details)
        message.exec()

    @staticmethod
    def _format_sap_response_details(rows, errors=None) -> str:
        errors = errors or []
        if not rows and not errors:
            return "SAP respondeu sem linhas."
        lines = []
        for error in errors:
            invoice = str(error.get("invoice") or "-")
            lines.append(f"NF {invoice} - erro na consulta SAP")
            lines.append(str(error.get("message") or ""))
        for index, row in enumerate(rows, start=1):
            data = getattr(row, "data", None) or {}
            status = getattr(row, "status", "") or data.get("Status") or ""
            error = getattr(row, "error", "") or data.get("Erro") or ""
            lines.append(f"#{index} Status={status or '-'} Erro={error or '-'}")
            lines.append(json.dumps(data, ensure_ascii=False, indent=2))
        return "\n".join(lines)

    def _add_transport_photo(
        self, transport: dict, dialog: TerminalTransportSelectedDialog
    ):
        path, _selected_filter = QFileDialog.getOpenFileName(
            self,
            "Adicionar registro fotográfico",
            "",
            "Arquivos de imagem (*.jpg *.jpeg *.png *.webp *.bmp)",
        )
        if not path:
            return
        description, accepted = QInputDialog.getText(
            self,
            "Registro fotográfico",
            "Descrição da imagem (opcional):",
        )
        if not accepted or (self._worker is not None and self._worker.isRunning()):
            return
        self._worker = AppSheetWorker(
            lambda: self.controller.add_transport_photo(transport, path, description),
            parent=self,
        )
        self._worker.succeeded.connect(lambda _result: dialog.refresh_data())
        self._worker.failed.connect(self._on_schedule_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _delete_transport_photo(
        self, photo: dict, dialog: TerminalTransportSelectedDialog
    ):
        answer = QMessageBox.question(
            self,
            "Excluir registro fotográfico",
            "Excluir o registro fotográfico selecionado?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes or (
            self._worker is not None and self._worker.isRunning()
        ):
            return
        self._worker = AppSheetWorker(
            lambda: self.controller.delete_transport_photo(photo), parent=self
        )
        self._worker.succeeded.connect(lambda _result: dialog.refresh_data())
        self._worker.failed.connect(self._on_schedule_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _export_transport_checklist_pdf(self, transport: dict):
        if self._worker is not None and self._worker.isRunning():
            return
        self._worker = AppSheetWorker(
            lambda: self.controller.export_transport_checklist_pdf(transport),
            parent=self,
        )
        self._worker.succeeded.connect(
            lambda path: QMessageBox.information(
                self,
                "Checklist PDF",
                f"PDF gerado:\n{path}",
            )
        )
        self._worker.failed.connect(self._on_schedule_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _delete_transport(
        self,
        transport: dict,
        dialog: TerminalTransportSelectedDialog,
    ):
        if self._worker is not None and self._worker.isRunning():
            return
        number = str(
            transport.get("NumeroTransporte")
            or transport.get("Transporte")
            or transport.get("TransporteId")
            or ""
        ).strip()
        message = (
            f"Excluir o transporte {number} da agenda?"
            if number
            else "Excluir este transporte da agenda?"
        )
        answer = QMessageBox.question(
            self,
            "Excluir transporte",
            message,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return

        self._worker = AppSheetWorker(
            lambda: self.controller.delete_transport(transport),
            parent=self,
        )

        def completed(_result):
            dialog.accept()
            self.refresh(sync_remote=False)

        self._worker.succeeded.connect(completed)
        self._worker.failed.connect(self._on_schedule_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _open_related_row(self, target_table: str, row: dict):
        table = self.controller.get_table(target_table)
        if table is None:
            return

        def related_loader(reference, source_record):
            return self.controller.find_related(reference, source_record)

        detail = TerminalDetailDialog(
            table,
            row,
            related_loader=related_loader,
            parent=self,
        )
        detail.edit_requested.connect(
            lambda r=row, t=target_table, d=detail: self._edit_record(
                t,
                r,
                on_success=d.refresh_data,
            )
        )
        detail.add_related_requested.connect(
            lambda ref, source, d=detail: self._add_related_record(
                ref.target_table,
                source,
                on_success=d.refresh_data,
            )
        )
        detail.edit_related_requested.connect(
            lambda child_table, child_row, d=detail: self._edit_related_record(
                child_table,
                child_row,
                on_success=d.refresh_data,
            )
        )
        detail.delete_related_requested.connect(
            lambda child_table, child_row, d=detail: self._delete_related_record(
                child_table,
                child_row,
                on_success=d.refresh_data,
            )
        )
        detail.related_detail_requested.connect(self._open_related_row)
        detail.schedule_stage_requested.connect(
            lambda agendamento, stage, d=detail, t=target_table: self._register_schedule_stage(
                agendamento,
                stage,
                detail_table=t,
                on_success=d.refresh_data,
            )
        )
        detail.exec()

    def _register_schedule_stage(
        self,
        agendamento: dict,
        stage: str,
        *,
        detail_table: str = "",
        on_success=None,
    ):
        if self._worker is not None and self._worker.isRunning():
            return
        self._worker = AppSheetWorker(
            lambda: self.controller.register_appointment_stage(agendamento, stage),
            parent=self,
        )

        def completed(result):
            if callable(on_success):
                if (
                    detail_table == "Agendamentos"
                    and isinstance(result, dict)
                    and result.get("agendamento")
                ):
                    on_success(result.get("agendamento"))
                else:
                    on_success()
            QMessageBox.information(self, "Agendamento", "Etapa registrada.")

        self._worker.succeeded.connect(completed)
        self._worker.failed.connect(self._on_schedule_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _add_related_record(self, table_name: str, parent_record: dict, on_success=None):
        table = self.controller.get_table(table_name)
        if table is None:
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
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        if self._worker is not None and self._worker.isRunning():
            return

        self._worker = AppSheetWorker(
            lambda: self.controller.add_rows(table_name, [dialog.values()]),
            parent=self,
        )
        self._worker.succeeded.connect(
            lambda _result: on_success() if callable(on_success) else None
        )
        self._worker.failed.connect(self._on_schedule_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _edit_related_record(self, table_name: str, record: dict, on_success=None):
        self._edit_record(table_name, record, on_success=on_success)

    def _delete_related_record(self, table_name: str, record: dict, on_success=None):
        answer = QMessageBox.question(
            self,
            "Excluir registro",
            f"Excluir o registro selecionado de '{table_name}'?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        if self._worker is not None and self._worker.isRunning():
            return
        self._worker = AppSheetWorker(
            lambda: self.controller.delete_rows(table_name, [record]),
            parent=self,
        )

        def completed(_result):
            self.refresh(sync_remote=False)
            if callable(on_success):
                on_success()

        self._worker.succeeded.connect(completed)
        self._worker.failed.connect(self._on_schedule_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _edit_record(self, table_name: str, record: dict, on_success=None):
        table = self.controller.get_table(table_name)
        if table is None:
            return
        dialog = TerminalRecordDialog(
            table,
            record=record,
            parent=self,
            formula_engine=self.controller.formula_engine,
            ref_options_loader=self.controller.ref_options,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        def operation():
            values = dialog.values()
            result = self.controller.edit_rows(table_name, [values])
            if (
                table_name == "Transportes"
                and str(values.get("TipoOperacao") or "").strip().casefold() == "descarga"
            ):
                self.controller.link_sap_imported_lots_to_transport(values)
            return result

        if self._worker is not None and self._worker.isRunning():
            return
        self._worker = AppSheetWorker(operation, parent=self)
        def completed(_result):
            self.refresh(sync_remote=False)
            if callable(on_success):
                on_success()

        self._worker.succeeded.connect(completed)
        self._worker.failed.connect(self._on_schedule_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()
