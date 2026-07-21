"""Visão de agenda — Carregamentos e Descargas lado a lado."""

from __future__ import annotations

import json
from datetime import date, timedelta

from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCalendarWidget,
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
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from app.services.appsheet.schedule_service import SCHEDULE_SOURCES, ScheduleEvent
from app.services.sefaz_nfe_distribution_service import (
    distribution_settings,
    environment_certificate_password,
)
from app.ui.components.schedule_calendar import SchedulePanel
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
        self._loaded_once = False
        self._embedded = embedded
        self._after_worker_callback = None
        self.setObjectName("TerminalSchedulePage")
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
        layout.setSpacing(14)

        toolbar_host = QFrame()
        toolbar_host.setObjectName("ScheduleToolbar")
        toolbar = QHBoxLayout(toolbar_host)
        toolbar.setContentsMargins(16, 12, 16, 12)
        toolbar.setSpacing(10)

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
        style_label = QLabel("Exibição:")
        style_label.setStyleSheet("color:#64748b; font-weight:600;")
        toolbar.addWidget(style_label)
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
        self.refresh_button.setToolTip("Recarrega a agenda do cache local")
        self.sync_button = QPushButton("Atualizar SQLite")
        self.sync_button.setObjectName("AppSheetPrimaryButton")
        self.sync_button.setToolTip(
            "Recalcula a agenda usando somente a base SQLite local"
        )
        self.add_discharge_button = QPushButton("Adicionar descarga")
        self.add_discharge_button.setObjectName("AppSheetPrimaryButton")
        self.add_discharge_button.setToolTip(
            "Cria uma descarga pelo numero do transporte e inicia a inclusao da NF-e"
        )
        toolbar.addWidget(self.add_discharge_button)
        toolbar.addWidget(self.refresh_button)
        toolbar.addWidget(self.sync_button)
        if self._embedded:
            self.sync_button.hide()
        layout.addWidget(toolbar_host)

        splitter = QSplitter(Qt.Horizontal)
        splitter.setObjectName("ScheduleSplitter")
        self.carregamentos_panel = SchedulePanel("Carregamentos")
        self.descargas_panel = SchedulePanel("Descargas")
        splitter.addWidget(self.carregamentos_panel)
        splitter.addWidget(self.descargas_panel)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([700, 700])
        layout.addWidget(splitter, 1)

        legend = QFrame()
        legend.setObjectName("ScheduleLegend")
        legend_layout = QHBoxLayout(legend)
        legend_layout.setContentsMargins(16, 10, 16, 10)
        legend_layout.setSpacing(8)
        legend_title = QLabel("Status por cor")
        legend_title.setObjectName("ScheduleLegendTitle")
        legend_layout.addWidget(legend_title)
        for label, color in (
            ("Aguardando motorista", "#eab308"),
            ("Em carga/descarga", "#3b82f6"),
            ("Disponível", "#22c55e"),
            ("Aguardando", "#f59e0b"),
            ("Aguardando registro", "#ef4444"),
            ("Devolução simbólica", "#c026d3"),
            ("Finalizado", "#94a3b8"),
        ):
            swatch = QLabel(label)
            swatch.setObjectName("ScheduleLegendSwatch")
            swatch.setAlignment(Qt.AlignCenter)
            swatch.setStyleSheet(
                f"background:{color}; color:#0f172a; border-radius:8px; "
                "padding:5px 10px; font-weight:600; font-size:11px;"
            )
            legend_layout.addWidget(swatch)
        legend_layout.addStretch()
        layout.addWidget(legend)

    def _connect_events(self):
        self.mode_group.idClicked.connect(self._on_mode_changed)
        self.style_group.idClicked.connect(self._on_event_style_changed)
        self.prev_button.clicked.connect(self._go_previous)
        self.next_button.clicked.connect(self._go_next)
        self.today_button.clicked.connect(self._go_today)
        self.refresh_button.clicked.connect(lambda: self.refresh(sync_remote=False))
        self.sync_button.clicked.connect(lambda: self.refresh(sync_remote=True))
        self.add_discharge_button.clicked.connect(self._add_discharge_flow)
        self.carregamentos_panel.event_clicked.connect(self._open_event)
        self.descargas_panel.event_clicked.connect(self._open_event)
        self.carregamentos_panel.day_clicked.connect(self._open_day_from_month)
        self.descargas_panel.day_clicked.connect(self._open_day_from_month)

    def _on_event_style_changed(self, style_id: int):
        self._event_style = "start_only" if style_id == 1 else "duration"
        self.carregamentos_panel.set_event_style(self._event_style)
        self.descargas_panel.set_event_style(self._event_style)

    def _show_filter_prompt(self):
        self.carregamentos_panel.set_day(self._current_day, [])
        self.descargas_panel.set_day(self._current_day, [])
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
        status = "Atualizando SQLite..." if needs_sync else "Lendo SQLite local..."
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

        self.carregamentos_panel.set_event_style(self._event_style)
        self.descargas_panel.set_event_style(self._event_style)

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
                "na base. Navegue para 02/07 ou 08/07, ou clique em Atualizar SQLite."
            )
        elif not self.controller.has_local_data("Transportes"):
            self.date_label.setToolTip("Sem dados locais. Clique em Atualizar SQLite.")
        else:
            self.date_label.setToolTip("Agenda carregada do cache local.")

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
        table = self.controller.get_table(event.table_name)
        if table is None:
            return
        record = self.controller.display_record(event.table_name, event.raw)

        def related_loader(reference, source_record):
            return self.controller.find_related(reference, source_record)

        dialog = TerminalTransportSelectedDialog(
            table,
            record,
            related_loader=related_loader,
            parent=self,
        )
        dialog.open_details_requested.connect(
            lambda r=event.raw, t=event.table_name: self._open_details(t, r)
        )
        dialog.edit_requested.connect(
            lambda r=record, t=event.table_name, d=dialog: self._edit_record(
                t, r, on_success=d.refresh_data
            )
        )
        dialog.add_invoice_requested.connect(
            lambda r=record, d=dialog: self._add_transport_invoice(
                r, on_success=d.refresh_data
            )
        )
        dialog.refresh_requested.connect(
            lambda r=record, d=dialog: self._refresh_transport_dialog(r, d)
        )
        dialog.sap_action_requested.connect(
            lambda action, r=record, d=dialog: self._run_sap_action(r, d, action)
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
            lambda table, invoice, r=record, d=dialog: self._refresh_invoice_row(
                r,
                d,
                table,
                invoice,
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
        dialog.exec()

    def _add_discharge_flow(self):
        if self._worker is not None and self._worker.isRunning():
            return
        seed = self._ask_discharge_seed()
        if not seed:
            return
        self._worker = AppSheetWorker(
            lambda: self.controller.create_discharge_transport(
                seed["transport_number"],
                seed["trailer_plate"],
                seed.get("trailer2_plate", ""),
            ),
            parent=self,
        )
        self._worker.succeeded.connect(self._on_discharge_created)
        self._worker.failed.connect(self._on_schedule_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _ask_discharge_seed(self) -> dict | None:
        dialog = QDialog(self)
        dialog.setWindowTitle("Adicionar descarga")
        layout = QVBoxLayout(dialog)
        form = QFormLayout()
        transport = QLineEdit()
        transport.setPlaceholderText("Ex.: 6101731874")
        trailer = QLineEdit()
        trailer.setPlaceholderText("Placa obrigatoria para consulta SAP")
        trailer2 = QLineEdit()
        trailer2.setPlaceholderText("Opcional")
        form.addRow("Numero do transporte", transport)
        form.addRow("Carreta principal", trailer)
        form.addRow("Carreta 2", trailer2)
        layout.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        number = "".join(char for char in transport.text() if char.isdigit())
        plate = self._normalize_plate(trailer.text())
        if not number:
            QMessageBox.warning(self, "Descarga", "Informe o numero do transporte.")
            return None
        if not plate:
            QMessageBox.warning(
                self,
                "Descarga",
                "Informe a placa da carreta principal para consulta no SAP Fiori.",
            )
            return None
        return {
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

    def _start_first_discharge_invoice(self, transport: dict):
        self.refresh(sync_remote=False)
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
        detail.exec()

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
        current = self.controller.service.find_transport(transport)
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
        window = self._select_schedule_window("Descarga", transport)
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
        self, transport: dict, dialog: TerminalTransportSelectedDialog
    ):
        if self._worker is not None and self._worker.isRunning():
            return

        def operation():
            if str(transport.get("TipoOperacao") or "").strip().casefold() == "descarga":
                return self.controller.consult_transport_invoices_on_sap(transport)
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

    def _refresh_invoice_row(
        self,
        transport: dict,
        dialog: TerminalTransportSelectedDialog,
        _table_name: str,
        invoice: dict,
    ):
        if self._worker is not None and self._worker.isRunning():
            return
        self._worker = AppSheetWorker(
            lambda: self.controller.refresh_transport_invoice(transport, invoice),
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
            "Imagens (*.jpg *.jpeg *.png *.webp *.bmp)",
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
        detail.exec()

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
            return self.controller.edit_rows(table_name, [dialog.values()])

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
