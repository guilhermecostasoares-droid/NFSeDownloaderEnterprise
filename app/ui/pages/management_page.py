from pathlib import Path

import pandas as pd
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QAction, QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTextEdit,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from app.services.invoice_request_builder import (
    issue_eligibility_summary,
    records_to_invoice_requests,
)
from app.services.invoice_status_resolver import resolve_issue_display
from app.services.management_export_service import (
    download_export_row,
    management_export_row,
)
from app.services.management_search_parser import parse_search_terms
from app.services.management_status_filter import STATUS_FILTER_LABELS, STATUS_FILTER_OPTIONS
from app.ui.components.data_table import DataTable
from app.ui.components.status_multi_select import StatusMultiSelect
from app.ui.pages.management_entrada_import_dialog import ManagementEntradaImportDialog
from app.ui.pages.management_import_dialog import ManagementImportDialog
from app.ui.pages.management_issue_dialog import ManagementIssueDialog
from app.ui.pages.management_record_dialog import ManagementRecordDialog
from app.ui.workers.appsheet_worker import AppSheetWorker

TABLE_HEADERS = [
    "NF cliente",
    "Data NF",
    "NFS-e",
    "Emissão",
    "Tomador",
    "Valor",
    "Transporte",
    "Emissão",
    "Pagamento",
    "XML",
    "PDF",
    "Upload",
]

SORT_OPTIONS = [
    (0, "NF cliente"),
    (1, "Data NF"),
    (2, "NFS-e"),
    (3, "Emissão"),
    (4, "Tomador"),
    (5, "Valor"),
    (6, "Transporte"),
    (7, "Emissão"),
    (8, "Pagamento"),
]


class ManagementPage(QWidget):
    def __init__(self, controller, download_controller, issue_controller=None):
        super().__init__()
        self.controller = controller
        self.download_controller = download_controller
        self.issue_controller = issue_controller
        self.current_records = []
        self._pending_pdf_archive_folder = None
        self._pending_pdf_archive_record_ids = set()
        self._dimension_filters = {}
        self._shared_sync_worker = None
        self._refresh_worker = None
        self.setObjectName("ManagementPage")
        self._build_ui()
        self._connect_events()
        self.filters_toggle.setChecked(True)
        self._show_filter_prompt()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        header = QHBoxLayout()
        title_block = QVBoxLayout()
        title_block.setSpacing(4)
        title = QLabel("Gestão de NFS-e")
        title.setObjectName("ManagementTitle")
        title.setStyleSheet("font-size: 22px; font-weight: 700; color: #18212F;")
        subtitle = QLabel(
            "Base interna de controle — importe, filtre por status e intervalos, "
            "atualize pagamentos pela planilha de pendentes, baixe NFS-e, "
            "sincronize XMLs e acompanhe uploads."
        )
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet("color: #5c6778; font-size: 13px;")
        title_block.addWidget(title)
        title_block.addWidget(subtitle)
        header.addLayout(title_block, 1)

        self.count_badge = QLabel("0 registros")
        self.count_badge.setObjectName("ManagementCountBadge")
        self.count_badge.setAlignment(Qt.AlignCenter)
        self.count_badge.setStyleSheet(
            "background: #E0F2FE; color: #155E75; font-weight: 600; "
            "padding: 8px 16px; border-radius: 20px; min-width: 100px;"
        )
        header.addWidget(self.count_badge, 0, Qt.AlignTop)
        layout.addLayout(header)

        toolbar = QHBoxLayout()
        toolbar.setSpacing(8)
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(
            "Buscar ou cole uma lista (NF cliente, NFS-e, transporte, tomador)…"
        )
        self.search_edit.setMinimumHeight(38)
        self.search_edit.setClearButtonEnabled(True)

        self.filters_toggle = QPushButton("Filtros")
        self.filters_toggle.setCheckable(True)
        self.filters_toggle.setMinimumHeight(38)
        self.filters_toggle.setToolTip("Mostrar ou ocultar filtros avançados")

        self.import_button = QPushButton("Importar")
        self.import_button.setMinimumHeight(38)

        self.export_button = QPushButton("Exportar")
        self.export_button.setMinimumHeight(38)

        self.issue_button = QPushButton("Emitir")
        self.issue_button.setMinimumHeight(38)
        self.issue_button.setToolTip(
            "Emitir NFS-e das notas elegíveis no filtro atual"
        )

        self.sync_button = QToolButton()
        self.sync_button.setText("Sincronizar")
        self.sync_button.setPopupMode(QToolButton.InstantPopup)
        self.sync_button.setMinimumHeight(38)
        self.sync_button.setMenu(self._sync_actions_menu())

        self.automation_button = QToolButton()
        self.automation_button.setText("Automação")
        self.automation_button.setPopupMode(QToolButton.InstantPopup)
        self.automation_button.setMinimumHeight(38)
        self.automation_button.setMenu(self._automation_actions_menu())

        self.tools_button = QToolButton()
        self.tools_button.setText("Ferramentas")
        self.tools_button.setPopupMode(QToolButton.InstantPopup)
        self.tools_button.setMinimumHeight(38)
        self.tools_button.setMenu(self._tools_actions_menu())

        self.refresh_button = QPushButton("Atualizar")
        self.refresh_button.setMinimumHeight(38)

        self.cancel_button = QPushButton("Cancelar")
        self.cancel_button.setMinimumHeight(38)
        self.cancel_button.setEnabled(False)

        for button in (
            self.filters_toggle,
            self.import_button,
            self.export_button,
            self.issue_button,
            self.sync_button,
            self.automation_button,
            self.tools_button,
            self.refresh_button,
            self.cancel_button,
        ):
            button.setCursor(Qt.PointingHandCursor)

        toolbar.addWidget(self.search_edit, 1)
        toolbar.addWidget(self.filters_toggle)
        toolbar.addWidget(self.import_button)
        toolbar.addWidget(self.export_button)
        toolbar.addWidget(self.issue_button)
        toolbar.addWidget(self.sync_button)
        toolbar.addWidget(self.automation_button)
        toolbar.addWidget(self.tools_button)
        toolbar.addWidget(self.refresh_button)
        toolbar.addWidget(self.cancel_button)
        layout.addLayout(toolbar)

        self.download_panel = QFrame()
        self.download_panel.setObjectName("DownloadPanel")
        self.download_panel.setVisible(False)
        download_layout = QVBoxLayout(self.download_panel)
        download_layout.setContentsMargins(16, 12, 16, 12)
        download_layout.setSpacing(8)

        certificate = QHBoxLayout()
        self.certificate_edit = QLineEdit()
        self.certificate_edit.setPlaceholderText("Certificado A1 (.pfx ou .p12)")
        self.certificate_edit.setReadOnly(True)
        saved_certificate = self.controller.container.config.get("certificate_path", "")
        if saved_certificate and Path(saved_certificate).is_file():
            self.certificate_edit.setText(saved_certificate)
        self.certificate_button = QPushButton("Escolher certificado")
        self.password_edit = QLineEdit()
        self.password_edit.setPlaceholderText("Senha do certificado")
        self.password_edit.setEchoMode(QLineEdit.EchoMode.Password)
        self.password_edit.setMaximumWidth(240)
        certificate.addWidget(self.certificate_edit, 1)
        certificate.addWidget(self.certificate_button)
        certificate.addWidget(self.password_edit)
        download_layout.addLayout(certificate)

        options = QHBoxLayout()
        self.xml_check = QCheckBox("Baixar XML")
        self.pdf_check = QCheckBox("Baixar PDF (DANFSe)")
        self.upload_check = QCheckBox("Anexar arquivos no portal logístico após baixar")
        self.overwrite_check = QCheckBox("Substituir arquivos existentes")
        self.xml_check.setChecked(True)
        self.pdf_check.setChecked(True)
        options.addWidget(self.xml_check)
        options.addWidget(self.pdf_check)
        options.addWidget(self.upload_check)
        options.addWidget(self.overwrite_check)
        options.addStretch()
        download_layout.addLayout(options)

        folder_row = QHBoxLayout()
        folder_row.addStretch()
        self.folder_button = QPushButton("Abrir pasta de downloads")
        folder_row.addWidget(self.folder_button)
        download_layout.addLayout(folder_row)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        download_layout.addWidget(self.progress)
        layout.addWidget(self.download_panel)

        self.filters_panel = QFrame()
        self.filters_panel.setObjectName("FilterPanel")
        self.filters_panel.setVisible(False)
        filters = QGridLayout(self.filters_panel)
        filters.setContentsMargins(16, 16, 16, 16)
        filters.setHorizontalSpacing(12)
        filters.setVerticalSpacing(8)

        self.nfse_start_edit = self._filter_field("NFS-e inicial")
        self.nfse_end_edit = self._filter_field("NFS-e final")
        self.issue_date_start_edit = self._filter_field("Emissão NFS-e (de)")
        self.issue_date_end_edit = self._filter_field("Emissão NFS-e (até)")
        self.customer_invoice_start_edit = self._filter_field("NF cliente (de)")
        self.customer_invoice_end_edit = self._filter_field("NF cliente (até)")
        self.customer_date_start_edit = self._filter_field("Emissão NF cliente (de)")
        self.customer_date_end_edit = self._filter_field("Emissão NF cliente (até)")

        filters.addWidget(self._filter_label("Intervalo NFS-e"), 0, 0)
        filters.addWidget(self.nfse_start_edit, 0, 1)
        filters.addWidget(self.nfse_end_edit, 0, 2)
        filters.addWidget(self._filter_label("Emissão NFS-e"), 0, 3)
        filters.addWidget(self.issue_date_start_edit, 0, 4)
        filters.addWidget(self.issue_date_end_edit, 0, 5)

        filters.addWidget(self._filter_label("Intervalo NF cliente"), 1, 0)
        filters.addWidget(self.customer_invoice_start_edit, 1, 1)
        filters.addWidget(self.customer_invoice_end_edit, 1, 2)
        filters.addWidget(self._filter_label("Emissão NF cliente"), 1, 3)
        filters.addWidget(self.customer_date_start_edit, 1, 4)
        filters.addWidget(self.customer_date_end_edit, 1, 5)

        filters.addWidget(self._filter_label("Status"), 2, 0)
        self.status_filter = StatusMultiSelect(
            STATUS_FILTER_OPTIONS,
            labels=STATUS_FILTER_LABELS,
        )
        filters.addWidget(self.status_filter, 2, 1, 1, 2)

        filter_actions = QHBoxLayout()
        filter_actions.addStretch()
        self.apply_filters_button = QPushButton("Aplicar filtros")
        self.clear_filters_button = QPushButton("Limpar")
        self.apply_filters_button.setMinimumHeight(34)
        self.clear_filters_button.setMinimumHeight(34)
        filter_actions.addWidget(self.clear_filters_button)
        filter_actions.addWidget(self.apply_filters_button)
        filters.addLayout(filter_actions, 3, 0, 1, 6)
        layout.addWidget(self.filters_panel)

        self.status_label = QLabel("Carregando…")
        self.status_label.setStyleSheet("color: #5c6778; font-size: 12px;")
        layout.addWidget(self.status_label)

        sort_bar = QHBoxLayout()
        sort_bar.setSpacing(8)
        sort_label = QLabel("Ordenar por")
        sort_label.setStyleSheet("font-weight: 600; color: #18212F;")
        self.sort_column_combo = QComboBox()
        self.sort_column_combo.setMinimumHeight(34)
        for column_index, label in SORT_OPTIONS:
            self.sort_column_combo.addItem(label, column_index)
        self.sort_order_combo = QComboBox()
        self.sort_order_combo.setMinimumHeight(34)
        self.sort_order_combo.addItem("Crescente", "asc")
        self.sort_order_combo.addItem("Decrescente", "desc")
        self.sort_order_combo.setCurrentIndex(1)
        sort_bar.addWidget(sort_label)
        sort_bar.addWidget(self.sort_column_combo)
        sort_bar.addWidget(self.sort_order_combo)
        sort_bar.addStretch()
        layout.addLayout(sort_bar)

        self.table = DataTable(TABLE_HEADERS)
        self.table.setContextMenuPolicy(Qt.CustomContextMenu)
        header = self.table.horizontalHeader()
        header.setSortIndicatorShown(True)
        header.setSectionsClickable(True)
        for column in range(self.table.columnCount() - 1):
            header.setSectionResizeMode(column, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(self.table.columnCount() - 1, QHeaderView.Stretch)
        layout.addWidget(self.table, 1)

        footer = QHBoxLayout()
        footer.setSpacing(12)
        hint = QLabel("Dica: clique duplo ou botão direito na linha para editar o registro completo.")
        hint.setStyleSheet("color: #8a94a6; font-size: 11px;")
        self.summary_label = QLabel("0 nota(s) · Total: R$ 0,00")
        self.summary_label.setObjectName("ManagementSummary")
        self.summary_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        footer.addWidget(hint, 1)
        footer.addWidget(self.summary_label, 0, Qt.AlignRight)
        layout.addLayout(footer)

        log_header = QHBoxLayout()
        log_header.setSpacing(8)
        log_title = QLabel("Log de operações")
        log_title.setStyleSheet("font-weight: 600; color: #18212F; font-size: 12px;")
        self.clear_log_button = QPushButton("Limpar")
        self.clear_log_button.setMaximumWidth(80)
        self.clear_log_button.setMinimumHeight(28)
        log_header.addWidget(log_title)
        log_header.addStretch()
        log_header.addWidget(self.clear_log_button)
        layout.addLayout(log_header)

        self.log_view = QTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumHeight(140)
        self.log_view.setMinimumHeight(100)
        self.log_view.setPlaceholderText(
            "Mensagens de emissão, download e webservice aparecem aqui…"
        )
        self.log_view.setStyleSheet(
            "QTextEdit {"
            "  background: #0f1720; color: #d7dee8; border: 1px solid #2a3544;"
            "  border-radius: 8px; font-family: Consolas, 'Courier New', monospace;"
            "  font-size: 11px; padding: 6px;"
            "}"
        )
        layout.addWidget(self.log_view)

    @staticmethod
    def _format_currency(value):
        return (
            f"R$ {float(value or 0):,.2f}"
            .replace(",", "v")
            .replace(".", ",")
            .replace("v", ".")
        )

    @staticmethod
    def _digits_for_sort(value):
        digits = "".join(char for char in str(value or "") if char.isdigit())
        if not digits:
            return None
        return int(digits)

    @staticmethod
    def _date_for_sort(value):
        return value.toordinal() if value else None

    def _display_row_for_record(self, record):
        return [
            record.customer_invoice,
            record.customer_invoice_issue_date.strftime("%d/%m/%Y")
            if record.customer_invoice_issue_date
            else "",
            record.nfse_number,
            record.issue_date.strftime("%d/%m/%Y") if record.issue_date else "",
            record.customer_name or record.customer_document,
            self._format_currency(record.service_value),
            record.transport_code,
            resolve_issue_display(
                nfse_number=record.nfse_number,
                service_value=record.service_value,
                issue_status=record.issue_status,
            ),
            record.payment_status or "—",
            "Sim" if record.xml_path else "—",
            "Sim" if record.pdf_path else "—",
            record.upload_status or "—",
        ]

    def _sort_row_for_record(self, record):
        customer = (record.customer_name or record.customer_document or "").strip().lower()
        return [
            self._digits_for_sort(record.customer_invoice),
            self._date_for_sort(record.customer_invoice_issue_date),
            self._digits_for_sort(record.nfse_number),
            self._date_for_sort(record.issue_date),
            customer,
            float(record.service_value or 0),
            (record.transport_code or "").strip().lower(),
            resolve_issue_display(
                nfse_number=record.nfse_number,
                service_value=record.service_value,
                issue_status=record.issue_status,
            ).strip().lower(),
            (record.payment_status or "").strip().lower(),
            1 if record.xml_path else 0,
            1 if record.pdf_path else 0,
            (record.upload_status or "").strip().lower(),
        ]

    def _update_summary(self, records):
        total_value = sum(float(record.service_value or 0) for record in records)
        count = len(records)
        label = "nota" if count == 1 else "notas"
        self.summary_label.setText(
            f"{count} {label} · Total: {self._format_currency(total_value)}"
        )

    def _apply_table_sort(self):
        column = self.sort_column_combo.currentData()
        if column is None:
            return
        ascending = self.sort_order_combo.currentData() == "asc"
        self.table.sort_by_column(column, ascending=ascending)
        order = Qt.SortOrder.AscendingOrder if ascending else Qt.SortOrder.DescendingOrder
        self.table.horizontalHeader().setSortIndicator(column, order)

    def _on_table_header_clicked(self, column):
        for index in range(self.sort_column_combo.count()):
            if self.sort_column_combo.itemData(index) == column:
                self.sort_column_combo.blockSignals(True)
                self.sort_column_combo.setCurrentIndex(index)
                self.sort_column_combo.blockSignals(False)
                break

        order = self.table.horizontalHeader().sortIndicatorOrder()
        self.sort_order_combo.blockSignals(True)
        self.sort_order_combo.setCurrentIndex(0 if order == Qt.SortOrder.AscendingOrder else 1)
        self.sort_order_combo.blockSignals(False)

    @staticmethod
    def _filter_label(text):
        label = QLabel(text)
        label.setStyleSheet("font-weight: 600; color: #18212F;")
        return label

    @staticmethod
    def _filter_field(placeholder):
        field = QLineEdit()
        field.setPlaceholderText(placeholder)
        field.setMinimumHeight(34)
        return field

    def _connect_events(self):
        self.filters_toggle.toggled.connect(self.filters_panel.setVisible)
        self.cancel_button.clicked.connect(self._cancel_operation)
        self.refresh_button.clicked.connect(self.refresh)
        self.import_button.clicked.connect(self.show_import_dialog)
        self.export_button.clicked.connect(self.export)
        self.issue_button.clicked.connect(self.show_issue_dialog)
        self.clear_log_button.clicked.connect(self.log_view.clear)
        self.sync_button.menu().aboutToShow.connect(self._show_download_panel)
        self.automation_button.menu().aboutToShow.connect(self._show_download_panel)
        self.certificate_button.clicked.connect(self._choose_certificate)
        self.folder_button.clicked.connect(self._open_folder)
        self.status_filter.selection_changed.connect(self.refresh)
        self.apply_filters_button.clicked.connect(self.refresh)
        self.clear_filters_button.clicked.connect(self.clear_filters)
        self.search_edit.returnPressed.connect(self.refresh)
        for edit in self._filter_edits():
            edit.returnPressed.connect(self.refresh)
        self.search_edit.textChanged.connect(self._refresh_if_cleared)
        self.table.doubleClicked.connect(self._edit_selected_record)
        self.table.customContextMenuRequested.connect(self._show_context_menu)
        self.sort_column_combo.currentIndexChanged.connect(self._apply_table_sort)
        self.sort_order_combo.currentIndexChanged.connect(self._apply_table_sort)
        self.table.horizontalHeader().sectionClicked.connect(self._on_table_header_clicked)

        self.controller.progress.connect(self._on_progress)
        self.controller.login_required.connect(self._show_login_message)
        self.controller.item_completed.connect(self._on_item_completed)
        self.controller.log.connect(self._on_log)
        self.controller.completed.connect(self._on_completed)
        self.controller.failed.connect(self._on_failed)
        self.controller.cancelled.connect(self._on_cancelled)
        self.controller.running_changed.connect(self._update_running_state)

        self.download_controller.login_required.connect(self._show_download_login_message)
        self.download_controller.progress.connect(self._on_download_progress)
        self.download_controller.item_completed.connect(self._on_download_item_completed)
        self.download_controller.log.connect(self._on_download_log)
        self.download_controller.completed.connect(self._on_download_completed)
        self.download_controller.failed.connect(self._on_download_failed)
        self.download_controller.cancelled.connect(self._on_download_cancelled)
        self.download_controller.running_changed.connect(self._update_running_state)

        if self.issue_controller is not None:
            self.issue_controller.login_required.connect(self._show_issue_login_message)
            self.issue_controller.progress.connect(self._on_issue_progress)
            self.issue_controller.item_completed.connect(self._on_issue_item_completed)
            self.issue_controller.log.connect(self._on_issue_log)
            self.issue_controller.completed.connect(self._on_issue_completed)
            self.issue_controller.failed.connect(self._on_issue_failed)
            self.issue_controller.cancelled.connect(self._on_issue_cancelled)
            self.issue_controller.running_changed.connect(self._update_running_state)

    def _sync_actions_menu(self):
        menu = QMenu(self)
        self._add_action(menu, "Sincronizar XMLs", self.sync_xml_folder)
        self._add_action(menu, "Varrer portal nacional", self.start_portal_scan)
        return menu

    def _automation_actions_menu(self):
        menu = QMenu(self)
        self._add_action(menu, "Sincronizar e baixar", self.start_download_filtered)
        menu.addSeparator()
        self._add_action(menu, "Verificar upload logística", self.check_logistics_upload)
        self._add_action(menu, "Enviar pendentes logística", self.upload_pending_logistics)
        return menu

    def _tools_actions_menu(self):
        menu = QMenu(self)
        self._add_action(
            menu,
            "Atualizar data NF da linha selecionada",
            self.update_selected_customer_invoice_date,
        )
        self._add_action(
            menu,
            "Atualizar datas NF do filtro",
            self.update_filtered_customer_invoice_dates,
        )
        menu.addSeparator()
        self._add_action(
            menu,
            "Preencher campos vazios pelo XML (selecionada)",
            self.fill_selected_blank_fields_from_xml,
        )
        self._add_action(
            menu,
            "Preencher campos vazios pelo XML (filtro)",
            self.fill_filtered_blank_fields_from_xml,
        )
        return menu

    def _show_download_panel(self):
        self.download_panel.setVisible(True)

    def show_import_dialog(self):
        dialog = ManagementImportDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        import_key = dialog.selected_key()
        handlers = {
            "planilha": self.import_spreadsheet,
            "sap": self.import_upload_spreadsheet,
            "entradas": self.import_entrada_spreadsheets,
            "pagamentos": self.import_payment_spreadsheet,
        }
        handler = handlers.get(import_key)
        if handler is not None:
            handler()

    def show_issue_dialog(self):
        if self.issue_controller is None:
            QMessageBox.warning(self, "Emitir", "Controlador de emissão indisponível.")
            return
        if (
            self.issue_controller.is_running()
            or self.download_controller.is_running()
            or self.controller.is_running()
        ):
            QMessageBox.warning(
                self,
                "Emitir",
                "Aguarde a conclusão da operação em andamento.",
            )
            return
        if not self.current_records:
            QMessageBox.information(
                self,
                "Emitir",
                "Nenhum registro no filtro atual.",
            )
            return

        summary = issue_eligibility_summary(self.current_records)
        if summary["eligible"] <= 0:
            QMessageBox.information(
                self,
                "Emitir",
                "Nenhuma nota elegível para emissão no filtro atual.\n\n"
                f"Total no filtro: {summary['total']}\n"
                f"Já emitidas: {summary['already_emitted']}\n"
                f"Sem custo SAP: {summary['without_sap_cost']}\n"
                f"Dados incompletos: {summary['incomplete']}\n\n"
                "Filtre por Emissão Pendente e importe o SAP para "
                "preencher tomador, serviços, valor e descrição.",
            )
            return

        dialog = ManagementIssueDialog(eligible_count=summary["eligible"], parent=self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return

        from app.ui.pages.management_issue_dialog import CHANNEL_LABELS

        channel = dialog.selected_key()
        channel_label = CHANNEL_LABELS.get(channel, channel)
        confirm = QMessageBox.question(
            self,
            "Confirmar emissão de NFS-e",
            "Esta operação pode emitir notas fiscais reais.\n\n"
            f"Canal: {channel_label}.\n"
            f"Notas na fila: {summary['eligible']}.\n\n"
            "Deseja iniciar a emissão?",
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return

        kwargs = {}
        if channel in {"national_webservice", "municipal_webservice"}:
            self._show_download_panel()
            certificate_path = self.certificate_edit.text().strip()
            password = self.password_edit.text()
            if not certificate_path:
                certificate_path = self.controller.container.config.get(
                    "certificate_path", ""
                )
            if not certificate_path:
                certificate_path, _ = QFileDialog.getOpenFileName(
                    self,
                    "Selecionar certificado A1",
                    "",
                    "Certificado A1 (*.pfx *.p12)",
                )
                if not certificate_path:
                    return
                self.certificate_edit.setText(certificate_path)
            if not password:
                password, ok = QInputDialog.getText(
                    self,
                    "Senha do certificado",
                    "Digite a senha do certificado A1:",
                    QLineEdit.EchoMode.Password,
                )
                if not ok:
                    return
            kwargs = {
                "certificate_path": certificate_path,
                "certificate_password": password,
            }

        try:
            count = self.issue_controller.start_from_records(
                self.current_records,
                channel=channel,
                **kwargs,
            )
            if channel in {"national_webservice", "municipal_webservice"}:
                self.password_edit.clear()
            self.progress.setVisible(True)
            self.progress.setValue(0)
            self.status_label.setText(
                f"Iniciando emissão de {count} nota(s) via {channel_label}…"
            )
        except NotImplementedError as error:
            QMessageBox.information(self, "Emissão", str(error))
        except Exception as error:
            QMessageBox.warning(self, "Não foi possível iniciar", str(error))

    @staticmethod
    def _add_action(menu, text, callback):
        action = QAction(text, menu)
        action.triggered.connect(lambda _checked=False: callback())
        menu.addAction(action)
        return action

    def _refresh_if_cleared(self, text):
        if not text.strip():
            if self._has_filters():
                self.refresh()
            else:
                self._show_filter_prompt()

    def _filter_edits(self):
        return [
            self.nfse_start_edit,
            self.nfse_end_edit,
            self.issue_date_start_edit,
            self.issue_date_end_edit,
            self.customer_invoice_start_edit,
            self.customer_invoice_end_edit,
            self.customer_date_start_edit,
            self.customer_date_end_edit,
        ]

    def _has_filters(self):
        status_active = bool(self.status_filter.selected_keys())
        dimension_active = bool(self._dimension_filters)
        return status_active or dimension_active or any(
            edit.text().strip() for edit in self._filter_edits()
        )

    def _has_query_criteria(self, term=""):
        return bool(str(term or "").strip()) or self._has_filters()

    def _status_filter_summary(self):
        keys = self.status_filter.selected_keys()
        if not keys:
            return ""
        labels = [STATUS_FILTER_LABELS.get(key, key) for key in keys]
        return ", ".join(labels)

    def clear_filters(self, silent=False):
        for edit in self._filter_edits():
            edit.clear()
        self.status_filter.clear_selection(emit=False)
        self._dimension_filters = {}
        if not silent:
            self.refresh()

    def apply_dashboard_filters(self, filters=None):
        filters = dict(filters or {})
        self.clear_filters(silent=True)
        self.search_edit.clear()

        status = filters.get("status", "todos")
        if isinstance(status, str):
            selected_status = [] if status in {None, "", "todos"} else [status]
        else:
            selected_status = [
                item for item in status
                if item and str(item).strip().lower() != "todos"
            ]
        self.status_filter.set_selected_keys(selected_status)

        self._dimension_filters = {
            key: filters[key]
            for key in ("model", "management_group", "management_tag")
            if filters.get(key)
        }

        if self._has_filters():
            self.filters_toggle.setChecked(True)

        self.refresh()

    def _current_filters(self):
        filters = {
            "nfse_number_start": self.nfse_start_edit.text().strip(),
            "nfse_number_end": self.nfse_end_edit.text().strip(),
            "issue_date_start": self._date_filter(self.issue_date_start_edit.text()),
            "issue_date_end": self._date_filter(self.issue_date_end_edit.text()),
            "customer_invoice_start": self.customer_invoice_start_edit.text().strip(),
            "customer_invoice_end": self.customer_invoice_end_edit.text().strip(),
            "customer_invoice_issue_date_start": self._date_filter(
                self.customer_date_start_edit.text()
            ),
            "customer_invoice_issue_date_end": self._date_filter(
                self.customer_date_end_edit.text()
            ),
            "status": self.status_filter.selected_keys() or "todos",
        }
        filters.update(self._dimension_filters)
        return filters

    @staticmethod
    def _date_filter(value):
        text = value.strip()
        if not text:
            return ""
        try:
            return pd.to_datetime(text, dayfirst=True).date()
        except Exception as error:
            raise ValueError(f"Data inválida no filtro: {text}. Use dd/mm/aaaa.") from error

    def import_spreadsheet(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Importar planilha para a gestão",
            "",
            "Planilhas (*.xlsx *.xlsm *.csv *.tsv *.xls)",
        )
        if not file_path:
            return
        try:
            imported = self.controller.import_spreadsheet(file_path)
            self.refresh()
            QMessageBox.information(
                self,
                "Importação concluída",
                f"{imported} registro(s) importado(s).",
            )
        except Exception as error:
            QMessageBox.critical(self, "Falha na importação", str(error))

    def import_payment_spreadsheet(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Importar planilha de pagamentos pendentes",
            "",
            "Planilhas (*.xlsx *.xlsm *.csv *.tsv *.xls)",
        )
        if not file_path:
            return
        try:
            stats = self.controller.import_payment_spreadsheet(file_path)
            self.refresh()
            QMessageBox.information(
                self,
                "Pagamentos atualizados",
                (
                    f"{stats['pending_in_spreadsheet']} NFS-e na planilha.\n"
                    f"{stats['marked_pending']} marcada(s) como pendente.\n"
                    f"{stats['marked_paid']} marcada(s) como paga(s).\n"
                    f"{stats['without_nfse']} registro(s) sem NFS-e (não alterados)."
                ),
            )
        except Exception as error:
            QMessageBox.critical(self, "Falha na importação de pagamentos", str(error))

    def import_entrada_spreadsheets(self):
        dialog = ManagementEntradaImportDialog(
            self.controller.container.config,
            self,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            stats = self.controller.import_entrada_spreadsheets(**dialog.values())
            dialog.save_preferences()
            self.refresh()
            QMessageBox.information(
                self,
                "Recebimentos importados",
                (
                    f"{stats['descargas_filtered']} descarga(s) no filtro "
                    f"({stats['descarga_ids']} ID(s)).\n"
                    f"{stats['entradas_matched']} entrada(s) vinculada(s).\n"
                    f"{stats['imported']} registro(s) novo(s).\n"
                    f"{stats['updated']} registro(s) atualizado(s).\n"
                    f"{stats['descargas_without_entrada']} descarga(s) sem entrada.\n"
                    f"{stats['entradas_unmatched_descarga']} entrada(s) fora do filtro.\n"
                    f"{stats['skipped_without_nf']} linha(s) sem NF cliente.\n"
                    f"{stats['skipped_duplicates']} duplicata(s) ignorada(s).\n"
                    f"{stats['excluded_faturamento_ag']} entrada(s) excluída(s) "
                    f"(Faturamento AG).\n"
                    f"{stats['deleted_excluded']} registro(s) removido(s) da base."
                ),
            )
        except Exception as error:
            QMessageBox.critical(self, "Falha na importação de entradas", str(error))

    def import_upload_spreadsheet(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Importar SAP",
            "",
            "Planilhas (*.xlsx *.xlsm *.csv *.tsv *.xls)",
        )
        if not file_path:
            return
        try:
            stats = self.controller.import_upload_spreadsheet(file_path)
            self.refresh()
            QMessageBox.information(
                self,
                "Importar SAP",
                (
                    f"{stats.get('rows_in_spreadsheet', 0)} linha(s) na planilha.\n"
                    f"{stats.get('parsed_rows', 0)} linha(s) válida(s) processada(s).\n"
                    f"{stats.get('upload_completed_rows', 0)} com NFSe preenchida.\n"
                    f"{stats.get('matched', 0)} NF cliente encontrada(s) na gestão.\n"
                    f"{stats.get('fields_updated', 0)} registro(s) atualizado(s) com dados SAP.\n"
                    f"{stats.get('already_completed', 0)} já estavam concluídos (sem alteração).\n"
                    f"{stats.get('not_found', 0)} NF cliente não encontrada(s) no banco.\n"
                    f"{stats.get('tomador_not_found', 0)} centro(s) sem relacionamento cadastrado.\n"
                    f"{stats.get('skipped_without_nfse', 0)} linha(s) sem NFSe (somente campos).\n\n"
                    "A tabela foi atualizada. Verifique Tomador, Valor e Data NF."
                ),
            )
        except Exception as error:
            QMessageBox.critical(self, "Falha na importação SAP", str(error))

    def refresh(self):
        if self._refresh_worker is not None and self._refresh_worker.isRunning():
            self.status_label.setText("Atualizando gestao de NFS-e...")
            return

        try:
            filters = self._current_filters()
            term = self.search_edit.text().strip()
        except Exception as error:
            QMessageBox.warning(self, "Filtros", str(error))
            return

        if not self._has_query_criteria(term):
            self._show_filter_prompt()
            return

        self.status_label.setText("Carregando gestao de NFS-e...")
        self.count_badge.setText("Carregando")

        def operation():
            return self.controller.list_records(term, filters, limit=500)

        self._refresh_worker = AppSheetWorker(operation, parent=self)
        self._refresh_worker.succeeded.connect(
            lambda records, f=filters, t=term: self._render_records(records, f, t)
        )
        self._refresh_worker.failed.connect(self._on_refresh_failed)
        self._refresh_worker.finished_safe.connect(self._on_refresh_finished)
        self._refresh_worker.start()

    def _show_filter_prompt(self):
        self.current_records = []
        self.table.set_data([])
        self._update_summary([])
        self.count_badge.setText("0 registros")
        self.status_label.setText(
            "Selecione um filtro ou informe uma busca para carregar somente o intervalo desejado."
        )

    def _render_records(self, records, _filters, term):
        self.current_records = records
        rows = []
        sort_rows = []
        record_ids = []
        for record in records:
            rows.append(self._display_row_for_record(record))
            sort_rows.append(self._sort_row_for_record(record))
            record_ids.append(record.id)
        self.table.set_data(rows, sort_rows=sort_rows, record_ids=record_ids)
        self._apply_table_sort()
        self._update_summary(records)

        suffix = " - filtros ativos" if self._has_filters() else ""
        search_terms = parse_search_terms(term)
        if len(search_terms) == 1:
            suffix += f" - busca: {search_terms[0]}"
        elif search_terms:
            label = "termo" if len(search_terms) == 1 else "termos"
            suffix += f" - busca: {len(search_terms)} {label}"
        status_summary = self._status_filter_summary()
        if status_summary:
            suffix += f" - status: {status_summary}"
        if self._dimension_filters.get("model"):
            suffix += f" - modelo: {self._dimension_filters['model']}"
        if self._dimension_filters.get("management_group"):
            suffix += f" - grupo: {self._dimension_filters['management_group']}"
        if self._dimension_filters.get("management_tag"):
            suffix += f" - tag: {self._dimension_filters['management_tag']}"
        self.count_badge.setText(f"{len(records)} registro(s)")
        self.status_label.setText(f"Exibindo ate {len(records)} registro(s){suffix}.")

        if self._has_filters() and not self.filters_toggle.isChecked():
            self.filters_toggle.setChecked(True)

    def _on_refresh_failed(self, message):
        QMessageBox.warning(self, "Gestao de NFS-e", message)
        self.status_label.setText("Falha ao carregar registros.")

    def _on_refresh_finished(self):
        worker = self._refresh_worker
        if worker is not None:
            worker.deleteLater()
        self._refresh_worker = None

    def _selected_record(self):
        row = self.table.selected_row()
        record_id = self.table.record_id_at_row(row)
        if record_id is None:
            return None
        return self._record_by_id(record_id)

    def _show_context_menu(self, position):
        row = self.table.indexAt(position).row()
        record_id = self.table.record_id_at_row(row)
        if record_id is None:
            return
        self.table.selectRow(row)
        record = self._record_by_id(record_id)
        if record is None:
            return
        menu = QMenu(self)
        self._add_action(
            menu,
            "Editar registro",
            lambda: self.edit_record(record.id),
        )
        self._add_action(
            menu,
            "Atualizar data NF cliente pela descrição",
            lambda: self.update_row_customer_invoice_date(record.id),
        )
        self._add_action(
            menu,
            "Preencher campos vazios pelo XML",
            lambda: self.fill_row_blank_fields_from_xml(record.id),
        )
        menu.exec(self.table.viewport().mapToGlobal(position))

    def _edit_selected_record(self):
        record = self._selected_record()
        if record is not None:
            self.edit_record(record.id)

    def _record_by_id(self, record_id):
        return next((item for item in self.current_records if item.id == record_id), None)

    def edit_record(self, record_id):
        record = self._record_by_id(record_id)
        if record is None:
            QMessageBox.warning(self, "Editar", "Registro não encontrado na lista atual.")
            return
        dialog = ManagementRecordDialog(record, self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.controller.update_record(record.id, dialog.values())
            self.refresh()
            QMessageBox.information(self, "Editar", "Registro atualizado com sucesso.")
        except Exception as error:
            QMessageBox.critical(self, "Editar", str(error))

    def update_row_customer_invoice_date(self, record_id):
        record = self._record_by_id(record_id)
        if record is None:
            QMessageBox.warning(self, "Data NF cliente", "Registro não encontrado.")
            return
        self._update_customer_invoice_date_for_record(record)

    def update_selected_customer_invoice_date(self):
        record = self._selected_record()
        if record is None:
            QMessageBox.information(
                self,
                "Data NF cliente",
                "Selecione uma linha na tabela.",
            )
            return
        self._update_customer_invoice_date_for_record(record)

    def _update_customer_invoice_date_for_record(self, record):
        if self.controller.update_customer_invoice_date_from_description(record):
            self.refresh()
            QMessageBox.information(
                self,
                "Data NF cliente",
                "Data atualizada a partir da descrição da NFS-e.",
            )
        else:
            QMessageBox.warning(
                self,
                "Data NF cliente",
                "Não foi possível localizar a data após “DATADA DE;” na descrição.",
            )

    def update_filtered_customer_invoice_dates(self):
        if not self.current_records:
            QMessageBox.information(self, "Data NF cliente", "Nenhum registro no filtro atual.")
            return
        stats = self.controller.update_filtered_customer_invoice_dates(self.current_records)
        self.refresh()
        QMessageBox.information(
            self,
            "Data NF cliente",
            (
                f"{stats['updated']} registro(s) atualizado(s). "
                f"{stats['skipped']} sem data na descrição."
            ),
        )

    def fill_row_blank_fields_from_xml(self, record_id):
        record = self._record_by_id(record_id)
        if record is None:
            QMessageBox.warning(self, "Preencher pelo XML", "Registro não encontrado.")
            return
        self._fill_blank_fields_from_xml_for_record(record)

    def fill_selected_blank_fields_from_xml(self):
        record = self._selected_record()
        if record is None:
            QMessageBox.information(
                self,
                "Preencher pelo XML",
                "Selecione uma linha na tabela.",
            )
            return
        self._fill_blank_fields_from_xml_for_record(record)

    def _fill_blank_fields_from_xml_for_record(self, record):
        if self.controller.resolve_xml_path(record) is None:
            QMessageBox.warning(
                self,
                "Preencher pelo XML",
                "XML da NFS-e não encontrado. Informe o caminho ou sincronize a pasta de XMLs.",
            )
            return
        if self.controller.fill_blank_fields_from_xml(record):
            self.refresh()
            QMessageBox.information(
                self,
                "Preencher pelo XML",
                "Campos em branco preenchidos a partir do XML do portal nacional.",
            )
        else:
            QMessageBox.information(
                self,
                "Preencher pelo XML",
                "Nenhum campo em branco pôde ser preenchido com os dados do XML.",
            )

    def fill_filtered_blank_fields_from_xml(self):
        if not self.current_records:
            QMessageBox.information(
                self,
                "Preencher pelo XML",
                "Nenhum registro no filtro atual.",
            )
            return
        stats = self.controller.fill_filtered_blank_fields_from_xml(self.current_records)
        self.refresh()
        QMessageBox.information(
            self,
            "Preencher pelo XML",
            (
                f"{stats['updated']} registro(s) atualizado(s). "
                f"{stats['skipped_no_xml']} sem XML. "
                f"{stats['skipped_no_blank']} sem campos vazios úteis. "
                f"{stats['errors']} com erro."
            ),
        )

    def sync_xml_folder(self):
        try:
            stats = self.controller.sync_xml_folder()
            self.refresh()
            QMessageBox.information(
                self,
                "Sincronizar XMLs",
                f"{stats['imported']} XML(s) importado(s). {stats['errors']} ignorado(s).",
            )
        except Exception as error:
            QMessageBox.critical(self, "Sincronizar XMLs", str(error))

    def sync_shared_sheets(self):
        self._start_shared_sync(
            "Sincronizando base compartilhada...",
            "Base compartilhada",
            self.controller.sync_shared_sheets,
        )

    def publish_all_to_shared_sheets(self):
        self._start_shared_sync(
            "Sincronizacao remota desativada...",
            "Publicar base local",
            self.controller.publish_all_to_shared_sheets,
        )

    def _start_shared_sync(self, status, title, operation):
        if self._shared_sync_worker is not None and self._shared_sync_worker.isRunning():
            QMessageBox.information(
                self,
                "Sincronização",
                "Já existe uma sincronização da base compartilhada em andamento.",
            )
            return
        if not self.controller.container.nfse_shared_sync_service.is_configured():
            QMessageBox.warning(
                self,
                title,
                "Base compartilhada não configurada em settings.json.",
            )
            return

        self.status_label.setText(status)
        self.progress.setVisible(True)
        self.progress.setRange(0, 0)

        worker = AppSheetWorker(operation, parent=self)
        worker.succeeded.connect(
            lambda stats, sync_title=title: self._on_shared_sync_done(sync_title, stats)
        )
        worker.failed.connect(
            lambda message, sync_title=title: self._on_shared_sync_failed(sync_title, message)
        )
        worker.finished_safe.connect(self._on_shared_sync_finished)
        self._shared_sync_worker = worker
        worker.start()
        self._update_running_state(False)

    def _on_shared_sync_done(self, title, stats):
        self.refresh()
        self.status_label.setText(
            f"Sync OK: {stats.get('imported', 0)} recebido(s), "
            f"{stats.get('pushed', 0)} enviado(s), "
            f"{stats.get('pending', 0)} pendente(s)."
        )
        message = (
            f"{stats.get('imported', 0)} registro(s) recebidos.\n"
            f"{stats.get('pushed', 0)} alteração(ões) enviada(s).\n"
            f"{stats.get('pending', 0)} pendente(s) na fila local."
        )
        if "queued" in stats:
            message = f"{stats.get('queued', 0)} registro(s) colocados na fila.\n" + message
        QMessageBox.information(self, title, message)

    def _on_shared_sync_failed(self, title, message):
        self.status_label.setText("Falha na sincronização da base compartilhada.")
        QMessageBox.critical(self, title, message)

    def _on_shared_sync_finished(self):
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self._shared_sync_worker = None
        self._update_running_state(False)

    def start_download_filtered(self):
        self._show_download_panel()
        if not self.current_records:
            QMessageBox.information(
                self,
                "Sincronizar e baixar",
                "Nenhum registro no filtro atual. Ajuste busca, intervalos ou status.",
            )
            return
        invoices = records_to_invoice_requests(self.current_records)
        skipped = len(self.current_records) - len(invoices)
        if not invoices:
            QMessageBox.warning(
                self,
                "Sincronizar e baixar",
                "Nenhum registro do filtro possui NFS-e e data de emissão para baixar.",
            )
            return
        status_summary = self._status_filter_summary()
        filter_hint = f"\nFiltro de status: {status_summary}." if status_summary else ""
        if skipped:
            confirm = QMessageBox.question(
                self,
                "Sincronizar e baixar",
                (
                    f"{len(invoices)} registro(s) do filtro atual serão processados. "
                    f"{skipped} registro(s) sem NFS-e ou data de emissão serão ignorados."
                    f"{filter_hint}\n\nDeseja continuar?"
                ),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if confirm != QMessageBox.StandardButton.Yes:
                return
        elif filter_hint:
            confirm = QMessageBox.question(
                self,
                "Sincronizar e baixar",
                (
                    f"{len(invoices)} registro(s) do filtro atual serão processados."
                    f"{filter_hint}\n\nDeseja continuar?"
                ),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            )
            if confirm != QMessageBox.StandardButton.Yes:
                return
        self._start_download(invoices, "Gestão — filtro atual")

    def _start_download(self, invoices, source_label):
        if self.controller.is_running():
            QMessageBox.warning(
                self,
                "Sincronizar e baixar",
                "Aguarde a conclusão da operação de gestão em andamento.",
            )
            return
        try:
            self.download_controller.load_invoices(
                invoices,
                str(Path(source_label).resolve())
                if Path(source_label).is_file()
                else str(source_label),
            )
            self.progress.setValue(0)
            self.download_controller.start(
                certificate_path=self.certificate_edit.text().strip(),
                certificate_password=self.password_edit.text(),
                download_xml=self.xml_check.isChecked(),
                download_pdf=self.pdf_check.isChecked(),
                upload_to_portal=self.upload_check.isChecked(),
                overwrite=self.overwrite_check.isChecked(),
            )
            self.password_edit.clear()
        except Exception as error:
            QMessageBox.warning(self, "Não foi possível iniciar", str(error))

    def _choose_certificate(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Selecionar certificado digital A1",
            str(Path.home()),
            "Certificado digital (*.pfx *.p12);;Todos os arquivos (*)",
        )
        if file_path:
            self.certificate_edit.setText(file_path)
            self.password_edit.setFocus()

    def _open_folder(self):
        folder = Path(
            self.controller.container.config.get("download_folder", "downloads")
        ).resolve()
        folder.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def _cancel_operation(self):
        if self.download_controller.is_running():
            self.download_controller.cancel()
        if self.controller.is_running():
            self.controller.cancel()
        if self.issue_controller is not None and self.issue_controller.is_running():
            self.issue_controller.cancel()

    def _on_issue_progress(self, current, total, customer_invoice):
        percent = int((current / total) * 100) if total else 0
        self.progress.setVisible(True)
        self.progress.setValue(percent)
        self.status_label.setText(
            f"Emitindo NF cliente {customer_invoice} — {current} de {total}."
        )

    def _show_issue_login_message(self, url):
        self.status_label.setText("Aguardando o portal municipal ficar pronto...")
        QMessageBox.information(
            self,
            "Portal municipal",
            "Conclua o login no navegador aberto, se necessário.\n\n"
            "O programa continuará automaticamente quando a tela de emissão estiver pronta.",
        )

    def _append_activity_log(self, level: str, message: str):
        from datetime import datetime

        stamp = datetime.now().strftime("%H:%M:%S")
        level_key = str(level or "INFO").upper()
        marker = {
            "ERROR": "✖",
            "WARNING": "⚠",
            "SUCCESS": "✔",
            "INFO": "ℹ",
        }.get(level_key, "•")
        color = {
            "ERROR": "#ff8e8e",
            "WARNING": "#ffd27a",
            "SUCCESS": "#7ddea0",
            "INFO": "#9ec5ff",
        }.get(level_key, "#d7dee8")
        safe = (
            str(message or "")
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
        )
        self.log_view.append(
            f'<span style="color:#8a94a6">{stamp}</span> '
            f'<span style="color:{color}">{marker} [{level_key}]</span> {safe}'
        )
        scrollbar = self.log_view.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def _on_issue_log(self, level, message):
        self._append_activity_log(level, message)
        if level in {"INFO", "SUCCESS", "WARNING"}:
            self.status_label.setText(message)

    def _on_issue_item_completed(self, result):
        customer_invoice = result.get("customer_invoice", "")
        status = result.get("status", "")
        nfse_number = result.get("nfse_number", "")
        details = result.get("details", "")
        if status == "Emitida":
            suffix = f" NFS-e {nfse_number}" if nfse_number else ""
            text = f"NF cliente {customer_invoice}: Emitida.{suffix}"
            self.status_label.setText(text)
            self._append_activity_log("SUCCESS", text)
        else:
            text = f"NF cliente {customer_invoice}: {status} — {details}"
            self.status_label.setText(text)
            self._append_activity_log("ERROR", text)

    def _on_issue_failed(self, message):
        self.status_label.setText(message)
        self._append_activity_log("ERROR", message)
        QMessageBox.critical(self, "Falha na emissão", message)

    def _on_issue_completed(self):
        self.refresh()
        self.progress.setValue(100)
        self.status_label.setText("Fila de emissão finalizada.")
        self._append_activity_log("SUCCESS", "Fila de emissão finalizada.")
        QMessageBox.information(
            self,
            "Emitir NFS-e",
            "Fila de emissão finalizada. A tabela foi atualizada.",
        )

    def _on_issue_cancelled(self):
        self.refresh()
        self.status_label.setText("Fila de emissão cancelada.")
        self._append_activity_log("WARNING", "Fila de emissão cancelada.")

    def _on_download_progress(self, current, total, number):
        percent = int((current / total) * 100) if total else 0
        self.progress.setValue(percent)
        self.status_label.setText(
            f"Baixando NFS-e {number} — {current} de {total} concluída(s)."
        )

    def _show_download_login_message(self, url):
        is_sap = "portallogistica" in str(url).lower()
        portal_name = "Portal Logística" if is_sap else "Portal Nacional"
        self.status_label.setText("Aguardando seu login no navegador...")
        QMessageBox.information(
            self,
            f"Entre no {portal_name}",
            "Conclua o login na janela do navegador que foi aberta.\n\n"
            "O programa continuará automaticamente depois da autenticação.",
        )

    def _on_download_item_completed(self, _result):
        pass

    def _on_download_log(self, level, message):
        self._append_activity_log(level, message)
        if level in {"INFO", "SUCCESS", "WARNING"}:
            self.status_label.setText(message)

    def _on_log(self, level, message):
        self._append_activity_log(level, message)
        if level in {"INFO", "SUCCESS", "WARNING"}:
            self.status_label.setText(message)

    def _on_download_completed(self):
        self.refresh()
        self.progress.setValue(100)
        self.status_label.setText("Fila de download finalizada.")
        if self._pending_pdf_archive_folder:
            self._finish_pending_pdf_archive()

    def _on_download_failed(self, message):
        self._clear_pending_pdf_archive()
        self.status_label.setText(message)
        QMessageBox.critical(self, "Falha no download", message)

    def _on_download_cancelled(self):
        self._clear_pending_pdf_archive()
        self.status_label.setText("Fila de download cancelada.")

    def shutdown(self):
        if self.download_controller.is_running():
            self.download_controller.cancel()
            self.download_controller.worker.wait(40000)
        if self.issue_controller is not None and self.issue_controller.is_running():
            self.issue_controller.cancel()
            if self.issue_controller.worker is not None:
                self.issue_controller.worker.wait(40000)

    def start_portal_scan(self):
        self._show_download_panel()
        if self.download_controller.is_running():
            QMessageBox.warning(
                self,
                "Varrer portal",
                "Aguarde a conclusão do download em andamento.",
            )
            return
        certificate_path = self.certificate_edit.text().strip()
        password = self.password_edit.text()
        if not certificate_path:
            certificate_path = self.controller.container.config.get("certificate_path", "")
        if not certificate_path:
            certificate_path, _ = QFileDialog.getOpenFileName(
                self,
                "Selecionar certificado A1",
                "",
                "Certificado A1 (*.pfx *.p12)",
            )
            if not certificate_path:
                return
            self.certificate_edit.setText(certificate_path)
        if not password:
            password, ok = QInputDialog.getText(
                self,
                "Senha do certificado",
                "Digite a senha do certificado A1:",
                QLineEdit.EchoMode.Password,
            )
            if not ok:
                return
        try:
            self.controller.start_portal_scan(certificate_path, password)
            self.password_edit.clear()
        except Exception as error:
            QMessageBox.critical(self, "Varrer portal", str(error))

    def check_logistics_upload(self):
        self._show_download_panel()
        if self.download_controller.is_running():
            QMessageBox.warning(
                self,
                "Verificar upload",
                "Aguarde a conclusão do download em andamento.",
            )
            return
        if not self.current_records:
            QMessageBox.information(self, "Verificar upload", "Nenhum registro no filtro atual.")
            return
        try:
            self.controller.start_logistics_status_check(self.current_records)
        except Exception as error:
            QMessageBox.critical(self, "Verificar upload", str(error))

    def upload_pending_logistics(self):
        self._show_download_panel()
        if self.download_controller.is_running():
            QMessageBox.warning(
                self,
                "Enviar pendentes",
                "Aguarde a conclusão do download em andamento.",
            )
            return
        if not self.current_records:
            QMessageBox.information(self, "Enviar pendentes", "Nenhum registro no filtro atual.")
            return
        try:
            self.controller.start_logistics_upload(self.current_records)
        except Exception as error:
            QMessageBox.critical(self, "Enviar pendentes", str(error))

    def _on_progress(self, current, total, message):
        self.status_label.setText(f"Processando: {message} ({current}/{total})")

    def _show_login_message(self, url):
        QMessageBox.information(
            self,
            "Portal Logística",
            "Conclua o login no navegador aberto. "
            "O processo continuará automaticamente após a autenticação.",
        )

    def _on_item_completed(self, result):
        customer_invoice = result.get("customer_invoice", "")
        status = result.get("upload_status", "")
        self.status_label.setText(f"NF cliente {customer_invoice}: upload {status}.")

    def _on_log(self, level, message):
        if level in {"INFO", "SUCCESS", "WARNING"}:
            self.status_label.setText(message)

    def _on_completed(self, stats):
        self.refresh()
        action = stats.get("action", "")
        if action == "check":
            title = "Verificar upload"
            message = (
                f"{stats.get('updated', 0)} atualizado(s); "
                f"{stats.get('errors', 0)} erro(s)."
            )
        elif action == "upload":
            title = "Enviar pendentes"
            message = (
                f"{stats.get('uploaded', 0)} confirmado(s); "
                f"{stats.get('skipped', 0)} ignorado(s); "
                f"{stats.get('errors', 0)} erro(s)."
            )
        else:
            title = "Varrer portal"
            message = f"{stats.get('imported', 0)} XML(s) importado(s)."
        QMessageBox.information(self, title, message)

    def _on_failed(self, message):
        QMessageBox.critical(self, "Gestão", message)

    def _on_cancelled(self):
        self.status_label.setText("Operação cancelada.")

    def _update_running_state(self, _running):
        busy = (
            self.controller.is_running()
            or self.download_controller.is_running()
            or (
                self._shared_sync_worker is not None
                and self._shared_sync_worker.isRunning()
            )
            or (
                self.issue_controller is not None
                and self.issue_controller.is_running()
            )
        )
        for widget in (
            self.import_button,
            self.export_button,
            self.issue_button,
            self.sync_button,
            self.automation_button,
            self.tools_button,
            self.refresh_button,
            self.filters_toggle,
            self.folder_button,
            self.certificate_button,
            self.status_filter,
            self.sort_column_combo,
            self.sort_order_combo,
        ):
            widget.setEnabled(not busy)
        self.password_edit.setEnabled(not busy)
        self.xml_check.setEnabled(not busy)
        self.pdf_check.setEnabled(not busy)
        self.upload_check.setEnabled(not busy)
        self.overwrite_check.setEnabled(not busy)
        self.cancel_button.setEnabled(busy)

    def export(self):
        if not self.current_records:
            QMessageBox.information(self, "Exportar", "Não há dados para exportar.")
            return
        model, ok = QInputDialog.getItem(
            self,
            "Exportar",
            "Escolha o modelo:",
            [
                "Base de gestão completa",
                "Modelo para download",
                "Modelo nota municipal transportadora",
            ],
            0,
            False,
        )
        if not ok:
            return
        if model == "Modelo para download":
            self._export_download_model()
        elif model == "Modelo nota municipal transportadora":
            self.export_municipal_transport_template()
        else:
            self._export_management_base()

    def _export_management_base(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar base de gestão",
            "gestao_nfse.xlsx",
            "Planilha Excel (*.xlsx);;CSV (*.csv)",
        )
        if not file_path:
            return
        rows = [management_export_row(record) for record in self.current_records]
        try:
            path = Path(file_path)
            dataframe = pd.DataFrame(rows)
            if path.suffix.lower() == ".csv":
                dataframe.to_csv(path, index=False, sep=";", encoding="utf-8-sig")
            else:
                if path.suffix.lower() != ".xlsx":
                    path = path.with_suffix(".xlsx")
                dataframe.to_excel(path, index=False)
            QMessageBox.information(self, "Exportar", f"Arquivo salvo em:\n{path}")
        except Exception as error:
            QMessageBox.critical(self, "Exportar", str(error))

    def _export_download_model(self):
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar modelo para download",
            "modelo_download_nfse.xlsx",
            "Planilha Excel (*.xlsx);;CSV (*.csv)",
        )
        if not file_path:
            return
        rows = [download_export_row(record) for record in self.current_records]
        try:
            path = Path(file_path)
            dataframe = pd.DataFrame(rows)
            if path.suffix.lower() == ".csv":
                dataframe.to_csv(path, index=False, sep=";", encoding="utf-8-sig")
            else:
                if path.suffix.lower() != ".xlsx":
                    path = path.with_suffix(".xlsx")
                dataframe.to_excel(path, index=False)
            QMessageBox.information(self, "Exportar", f"Arquivo salvo em:\n{path}")
        except Exception as error:
            QMessageBox.critical(self, "Exportar", str(error))

    def export_municipal_transport_template(self):
        if not self.current_records:
            QMessageBox.information(self, "Exportar", "Não há dados para exportar.")
            return
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar modelo municipal",
            "nota_municipal_transportadora.xlsx",
            "Planilha Excel (*.xlsx)",
        )
        if not file_path:
            return
        try:
            path = self.controller.export_municipal_transport_template(
                self.current_records,
                file_path,
            )
            QMessageBox.information(self, "Exportar", f"Arquivo salvo em:\n{path}")
        except Exception as error:
            QMessageBox.critical(self, "Exportar", str(error))
            return
        self._offer_pdf_archive_for_filtered_records()

    def _offer_pdf_archive_for_filtered_records(self):
        confirm = QMessageBox.question(
            self,
            "Arquivar PDFs",
            (
                "Deseja arquivar os PDFs das notas filtradas em outra pasta?\n\n"
                "O Expedire copiará os PDFs já baixados para a pasta escolhida."
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if confirm != QMessageBox.StandardButton.Yes:
            return

        folder = QFileDialog.getExistingDirectory(
            self,
            "Selecione a pasta destino dos PDFs",
        )
        if not folder:
            return

        try:
            result = self.controller.archive_filtered_pdfs(
                self.current_records,
                folder,
            )
        except Exception as error:
            QMessageBox.critical(self, "Arquivar PDFs", str(error))
            return

        copied = result.get("copied", 0)
        missing_records = list(result.get("missing_records") or [])
        errors = list(result.get("errors") or [])
        destination = result.get("destination", folder)

        summary = f"{copied} PDF(s) copiado(s) para:\n{destination}"
        if errors:
            summary += "\n\nFalhas:\n" + "\n".join(errors[:8])
            if len(errors) > 8:
                summary += f"\n... e mais {len(errors) - 8} erro(s)."

        if not missing_records:
            QMessageBox.information(self, "Arquivar PDFs", summary)
            return

        QMessageBox.information(self, "Arquivar PDFs", summary)
        download_confirm = QMessageBox.question(
            self,
            "Baixar PDFs e XMLs faltantes",
            (
                f"{len(missing_records)} nota(s) do filtro ainda não possuem PDF baixado.\n\n"
                "Deseja baixar os PDFs e os XMLs dessas notas agora?"
            ),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        )
        if download_confirm != QMessageBox.StandardButton.Yes:
            return

        invoices = records_to_invoice_requests(missing_records)
        if not invoices:
            QMessageBox.warning(
                self,
                "Baixar PDFs e XMLs faltantes",
                (
                    "Nenhuma das notas sem PDF possui NFS-e e data de emissão "
                    "para iniciar o download."
                ),
            )
            return

        self._pending_pdf_archive_folder = destination
        self._pending_pdf_archive_record_ids = {
            getattr(record, "id", None) for record in missing_records
            if getattr(record, "id", None) is not None
        }
        self._start_download_for_archive(invoices)

    def _start_download_for_archive(self, invoices):
        if self.controller.is_running():
            QMessageBox.warning(
                self,
                "Baixar PDFs e XMLs faltantes",
                "Aguarde a conclusão da operação de gestão em andamento.",
            )
            self._clear_pending_pdf_archive()
            return
        try:
            self.download_controller.load_invoices(
                invoices,
                "Gestão — arquivar PDFs (faltantes)",
            )
            self.progress.setValue(0)
            self.download_controller.start(
                certificate_path=self.certificate_edit.text().strip(),
                certificate_password=self.password_edit.text(),
                download_xml=True,
                download_pdf=True,
                upload_to_portal=False,
                overwrite=self.overwrite_check.isChecked(),
            )
            self.password_edit.clear()
            self.status_label.setText(
                "Baixando PDFs/XMLs faltantes para arquivamento..."
            )
        except Exception as error:
            self._clear_pending_pdf_archive()
            QMessageBox.warning(self, "Não foi possível iniciar", str(error))

    def _clear_pending_pdf_archive(self):
        self._pending_pdf_archive_folder = None
        self._pending_pdf_archive_record_ids = set()

    def _finish_pending_pdf_archive(self):
        folder = self._pending_pdf_archive_folder
        record_ids = set(self._pending_pdf_archive_record_ids or ())
        self._clear_pending_pdf_archive()
        if not folder:
            return

        records = [
            record
            for record in self.current_records
            if getattr(record, "id", None) in record_ids
        ]
        if not records:
            records = self.current_records

        try:
            result = self.controller.archive_filtered_pdfs(records, folder)
        except Exception as error:
            QMessageBox.warning(
                self,
                "Arquivar PDFs",
                f"Download finalizado, mas a cópia dos PDFs falhou:\n{error}",
            )
            return

        copied = result.get("copied", 0)
        still_missing = result.get("missing", 0)
        destination = result.get("destination", folder)
        message = (
            f"Download finalizado.\n"
            f"{copied} PDF(s) adicional(is) copiado(s) para:\n{destination}"
        )
        if still_missing:
            message += (
                f"\n\nAinda faltam {still_missing} PDF(s) após o download."
            )
        QMessageBox.information(self, "Arquivar PDFs", message)
