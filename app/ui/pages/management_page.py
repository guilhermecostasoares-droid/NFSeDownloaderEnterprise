from pathlib import Path

import pandas as pd
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.services.management_export_service import (
    download_export_row,
    format_date,
    management_export_row,
)
from app.ui.components.data_table import DataTable


class ManagementRecordDialog(QDialog):
    def __init__(self, record, parent=None):
        super().__init__(parent)
        self.record = record
        self.setWindowTitle("Editar registro da gestao")
        self.resize(760, 620)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.customer_invoice = self._line(self.record.customer_invoice)
        self.customer_invoice_issue_date = self._line(format_date(self.record.customer_invoice_issue_date))
        self.nfse_number = self._line(self.record.nfse_number)
        self.nfse_access_key = self._line(self.record.nfse_access_key)
        self.issue_date = self._line(format_date(self.record.issue_date))
        self.verification_code = self._line(self.record.verification_code)
        self.customer_document = self._line(self.record.customer_document)
        self.customer_name = self._line(self.record.customer_name)
        self.municipal_service = self._line(self.record.municipal_service)
        self.national_service = self._line(self.record.national_service)
        self.service_value = self._line(f"{self.record.service_value:.2f}")
        self.net_value = self._line(f"{self.record.net_value:.2f}")
        self.iss_value = self._line(f"{self.record.iss_value:.2f}")
        self.transport_code = self._line(self.record.transport_code)
        self.center = self._line(self.record.center)
        self.vehicle_plate = self._line(self.record.vehicle_plate)
        self.model = self._line(self.record.model)
        self.management_group = self._line(self.record.management_group)
        self.management_tag = self._line(self.record.management_tag)
        self.xml_path = self._line(self.record.xml_path)
        self.pdf_path = self._line(self.record.pdf_path)
        self.upload_status = self._line(self.record.upload_status)
        self.description = QPlainTextEdit(self.record.description)
        self.description.setMinimumHeight(90)
        self.issue_details = QPlainTextEdit(self.record.issue_details)
        self.issue_details.setMinimumHeight(70)

        form.addRow("NF cliente", self.customer_invoice)
        form.addRow("Data NF cliente", self.customer_invoice_issue_date)
        form.addRow("NFS-e", self.nfse_number)
        form.addRow("Chave NFS-e", self.nfse_access_key)
        form.addRow("Data emissao NFS-e", self.issue_date)
        form.addRow("Codigo verificacao", self.verification_code)
        form.addRow("CNPJ Tomador", self.customer_document)
        form.addRow("Tomador", self.customer_name)
        form.addRow("Servico", self.municipal_service)
        form.addRow("Servico Nacional", self.national_service)
        form.addRow("Valor", self.service_value)
        form.addRow("Valor liquido", self.net_value)
        form.addRow("ISS", self.iss_value)
        form.addRow("Transporte", self.transport_code)
        form.addRow("Centro", self.center)
        form.addRow("Placa", self.vehicle_plate)
        form.addRow("Modelo", self.model)
        form.addRow("Grupo", self.management_group)
        form.addRow("Tag", self.management_tag)
        form.addRow("XML Path", self.xml_path)
        form.addRow("PDF Path", self.pdf_path)
        form.addRow("Upload", self.upload_status)
        form.addRow("Descricao NFS-e", self.description)
        form.addRow("Detalhes", self.issue_details)
        layout.addLayout(form)

        actions = QHBoxLayout()
        actions.addStretch()
        cancel = QPushButton("Cancelar")
        save = QPushButton("Salvar")
        cancel.clicked.connect(self.reject)
        save.clicked.connect(self._accept_if_valid)
        actions.addWidget(cancel)
        actions.addWidget(save)
        layout.addLayout(actions)

    @staticmethod
    def _line(value):
        return QLineEdit(str(value or ""))

    def values(self):
        return {
            "customer_invoice": self.customer_invoice.text().strip(),
            "customer_invoice_issue_date": self._parse_date(self.customer_invoice_issue_date.text()),
            "nfse_number": self.nfse_number.text().strip(),
            "nfse_access_key": self.nfse_access_key.text().strip(),
            "issue_date": self._parse_date(self.issue_date.text()),
            "verification_code": self.verification_code.text().strip(),
            "customer_document": self.customer_document.text().strip(),
            "customer_name": self.customer_name.text().strip(),
            "municipal_service": self.municipal_service.text().strip(),
            "national_service": self.national_service.text().strip(),
            "service_value": self._money(self.service_value.text()),
            "net_value": self._money(self.net_value.text()),
            "iss_value": self._money(self.iss_value.text()),
            "transport_code": self.transport_code.text().strip(),
            "center": self.center.text().strip(),
            "vehicle_plate": self.vehicle_plate.text().strip().upper(),
            "model": self.model.text().strip(),
            "management_group": self.management_group.text().strip(),
            "management_tag": self.management_tag.text().strip(),
            "xml_path": self.xml_path.text().strip(),
            "pdf_path": self.pdf_path.text().strip(),
            "upload_status": self.upload_status.text().strip(),
            "description": self.description.toPlainText().strip(),
            "issue_details": self.issue_details.toPlainText().strip(),
        }

    def _accept_if_valid(self):
        try:
            self.values()
            self.accept()
        except Exception as error:
            QMessageBox.warning(self, "Editar", str(error))

    @staticmethod
    def _parse_date(value):
        text = str(value or "").strip()
        if not text:
            return None
        try:
            return pd.to_datetime(text, dayfirst=True).date()
        except Exception as error:
            raise ValueError(f"Data invalida: {text}. Use dd/mm/aaaa.") from error

    @staticmethod
    def _money(value):
        text = str(value or "").strip().replace("R$", "").replace(" ", "")
        if not text:
            return 0.0
        if "," in text and "." in text:
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", ".")
        try:
            return round(float(text), 2)
        except ValueError as error:
            raise ValueError(f"Valor invalido: {value}") from error


class ManagementPage(QWidget):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.current_records = []
        self._build_ui()
        self._connect_events()
        self.refresh()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        title = QLabel("Gestao de NFS-e")
        title.setStyleSheet("font-size:22px; font-weight:bold;")
        layout.addWidget(title)

        help_text = QLabel(
            "Base interna de gestao das notas fiscais de servico. "
            "Aqui ficam as NFs de cliente, NFS-e emitidas, arquivos XML/PDF e status de upload."
        )
        help_text.setWordWrap(True)
        layout.addWidget(help_text)

        actions = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Pesquisar por NF cliente, NFS-e, transporte ou tomador")
        self.actions_button = QPushButton("Acoes da gestao")
        self.actions_button.setMenu(self._management_actions_menu())
        self.cancel_button = QPushButton("Cancelar")
        self.cancel_button.setEnabled(False)
        self.refresh_button = QPushButton("Atualizar")
        actions.addWidget(self.search_edit, 1)
        actions.addWidget(self.actions_button)
        actions.addWidget(self.cancel_button)
        actions.addWidget(self.refresh_button)
        layout.addLayout(actions)

        filters = QGridLayout()
        filters.setHorizontalSpacing(8)
        filters.setVerticalSpacing(6)
        self.nfse_start_edit = QLineEdit()
        self.nfse_start_edit.setPlaceholderText("NFS-e inicial")
        self.nfse_end_edit = QLineEdit()
        self.nfse_end_edit.setPlaceholderText("NFS-e final")
        self.issue_date_start_edit = QLineEdit()
        self.issue_date_start_edit.setPlaceholderText("Emissao NFS-e inicial")
        self.issue_date_end_edit = QLineEdit()
        self.issue_date_end_edit.setPlaceholderText("Emissao NFS-e final")
        self.customer_invoice_start_edit = QLineEdit()
        self.customer_invoice_start_edit.setPlaceholderText("NF cliente inicial")
        self.customer_invoice_end_edit = QLineEdit()
        self.customer_invoice_end_edit.setPlaceholderText("NF cliente final")
        self.customer_date_start_edit = QLineEdit()
        self.customer_date_start_edit.setPlaceholderText("Emissao NF cliente inicial")
        self.customer_date_end_edit = QLineEdit()
        self.customer_date_end_edit.setPlaceholderText("Emissao NF cliente final")
        self.apply_filters_button = QPushButton("Filtrar")
        self.clear_filters_button = QPushButton("Limpar filtros")

        filters.addWidget(QLabel("Intervalo NFS-e"), 0, 0)
        filters.addWidget(self.nfse_start_edit, 0, 1)
        filters.addWidget(self.nfse_end_edit, 0, 2)
        filters.addWidget(QLabel("Data emissao NFS-e"), 0, 3)
        filters.addWidget(self.issue_date_start_edit, 0, 4)
        filters.addWidget(self.issue_date_end_edit, 0, 5)
        filters.addWidget(QLabel("Intervalo NF cliente"), 1, 0)
        filters.addWidget(self.customer_invoice_start_edit, 1, 1)
        filters.addWidget(self.customer_invoice_end_edit, 1, 2)
        filters.addWidget(QLabel("Data emissao NF cliente"), 1, 3)
        filters.addWidget(self.customer_date_start_edit, 1, 4)
        filters.addWidget(self.customer_date_end_edit, 1, 5)
        filters.addWidget(self.apply_filters_button, 0, 6)
        filters.addWidget(self.clear_filters_button, 1, 6)
        layout.addLayout(filters)

        self.status_label = QLabel("Carregando base interna.")
        layout.addWidget(self.status_label)

        self.table = DataTable(
            [
                "Acoes",
                "NF cliente",
                "Data NF cliente",
                "NFS-e",
                "Chave NFS-e",
                "Data emissao",
                "Cod. verificacao",
                "CNPJ Tomador",
                "Tomador",
                "Servico",
                "Servico Nacional",
                "Valor",
                "Valor liquido",
                "Transporte",
                "Centro",
                "Placa",
                "Modelo",
                "Grupo",
                "Tag",
                "Emissao",
                "XML",
                "PDF",
                "Upload",
                "Atualizado em",
                "Detalhes",
            ]
        )
        layout.addWidget(self.table)

    def _connect_events(self):
        self.cancel_button.clicked.connect(self.controller.cancel)
        self.refresh_button.clicked.connect(self.refresh)
        self.apply_filters_button.clicked.connect(self.refresh)
        self.clear_filters_button.clicked.connect(self.clear_filters)
        self.search_edit.returnPressed.connect(self.refresh)
        for edit in self._filter_edits():
            edit.returnPressed.connect(self.refresh)
        self.search_edit.textChanged.connect(self._refresh_if_cleared)
        self.controller.progress.connect(self._on_progress)
        self.controller.login_required.connect(self._show_login_message)
        self.controller.item_completed.connect(self._on_item_completed)
        self.controller.log.connect(self._on_log)
        self.controller.completed.connect(self._on_completed)
        self.controller.failed.connect(self._on_failed)
        self.controller.cancelled.connect(self._on_cancelled)
        self.controller.running_changed.connect(self._set_running)

    def _management_actions_menu(self):
        menu = QMenu(self)
        self._add_action(menu, "Importar planilha", self.import_spreadsheet)
        self._add_action(menu, "Atualizar por XMLs", self.sync_xml_folder)
        self._add_action(menu, "Varrer portal nacional", self.start_portal_scan)
        menu.addSeparator()
        self._add_action(menu, "Atualizar data NF da linha selecionada", self.update_selected_customer_invoice_date)
        self._add_action(menu, "Atualizar datas NF filtradas", self.update_filtered_customer_invoice_dates)
        menu.addSeparator()
        self._add_action(menu, "Verificar upload logistica", self.check_logistics_upload)
        self._add_action(menu, "Enviar pendentes logistica", self.upload_pending_logistics)
        menu.addSeparator()
        self._add_action(menu, "Exportar", self.export)
        self._add_action(menu, "Exportar modelo nota municipal transportadora", self.export_municipal_transport_template)
        return menu

    @staticmethod
    def _add_action(menu, text, callback):
        action = QAction(text, menu)
        action.triggered.connect(lambda _checked=False: callback())
        menu.addAction(action)
        return action

    def _refresh_if_cleared(self, text):
        if not text.strip():
            self.refresh()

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
        return any(edit.text().strip() for edit in self._filter_edits())

    def clear_filters(self):
        for edit in self._filter_edits():
            edit.clear()
        self.refresh()

    def _current_filters(self):
        return {
            "nfse_number_start": self.nfse_start_edit.text().strip(),
            "nfse_number_end": self.nfse_end_edit.text().strip(),
            "issue_date_start": self._date_filter(self.issue_date_start_edit.text()),
            "issue_date_end": self._date_filter(self.issue_date_end_edit.text()),
            "customer_invoice_start": self.customer_invoice_start_edit.text().strip(),
            "customer_invoice_end": self.customer_invoice_end_edit.text().strip(),
            "customer_invoice_issue_date_start": self._date_filter(self.customer_date_start_edit.text()),
            "customer_invoice_issue_date_end": self._date_filter(self.customer_date_end_edit.text()),
        }

    @staticmethod
    def _date_filter(value):
        text = value.strip()
        if not text:
            return ""
        try:
            return pd.to_datetime(text, dayfirst=True).date()
        except Exception as error:
            raise ValueError(f"Data invalida no filtro: {text}. Use dd/mm/aaaa.") from error

    def import_spreadsheet(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Importar planilha para a gestao",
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
                "Importacao concluida",
                f"{imported} registro(s) importado(s) para a gestao.",
            )
        except Exception as error:
            QMessageBox.critical(self, "Falha na importacao", str(error))

    def refresh(self):
        try:
            filters = self._current_filters()
            records = self.controller.list_records(self.search_edit.text().strip(), filters)
        except Exception as error:
            QMessageBox.warning(self, "Filtros da gestao", str(error))
            return
        self.current_records = records
        rows = []
        for record in records:
            updated_at = (
                record.updated_at.strftime("%d/%m/%Y %H:%M:%S")
                if record.updated_at
                else ""
            )
            rows.append(
                [
                    "",
                    record.customer_invoice,
                    record.customer_invoice_issue_date.strftime("%d/%m/%Y") if record.customer_invoice_issue_date else "",
                    record.nfse_number,
                    record.nfse_access_key,
                    record.issue_date.strftime("%d/%m/%Y") if record.issue_date else "",
                    record.verification_code,
                    record.customer_document,
                    record.customer_name,
                    record.municipal_service,
                    record.national_service,
                    f"{record.service_value:.2f}",
                    f"{record.net_value:.2f}",
                    record.transport_code,
                    record.center,
                    record.vehicle_plate,
                    record.model,
                    record.management_group,
                    record.management_tag,
                    record.issue_status,
                    "Sim" if record.xml_path else "Nao",
                    "Sim" if record.pdf_path else "Nao",
                    record.upload_status,
                    updated_at,
                    record.issue_details,
                ]
            )
        self.table.set_data(rows)
        self._install_edit_buttons()
        suffix = " com filtros aplicados" if self._has_filters() else ""
        self.status_label.setText(f"{len(records)} registro(s) na gestao interna{suffix}.")

    def _install_edit_buttons(self):
        for row, record in enumerate(self.current_records):
            button = QPushButton("Acoes")
            button.setProperty("record_id", record.id)
            button.setMenu(self._row_actions_menu(record.id))
            self.table.setCellWidget(row, 0, button)

    def _row_actions_menu(self, record_id):
        menu = QMenu(self)
        self._add_action(menu, "Editar linha", lambda _checked=False, record_id=record_id: self.edit_record(record_id))
        self._add_action(
            menu,
            "Atualizar data NF cliente pela descricao",
            lambda _checked=False, record_id=record_id: self.update_row_customer_invoice_date(record_id),
        )
        return menu

    def _record_by_id(self, record_id):
        return next((item for item in self.current_records if item.id == record_id), None)

    def edit_record(self, record_id):
        record = next((item for item in self.current_records if item.id == record_id), None)
        if record is None:
            QMessageBox.warning(self, "Editar", "Registro nao encontrado na lista atual.")
            return
        dialog = ManagementRecordDialog(record, self)
        if dialog.exec() != QDialog.Accepted:
            return
        try:
            self.controller.update_record(record.id, dialog.values())
            self.refresh()
            QMessageBox.information(self, "Editar", "Registro atualizado.")
        except Exception as error:
            QMessageBox.critical(self, "Editar", str(error))

    def update_row_customer_invoice_date(self, record_id):
        record = self._record_by_id(record_id)
        if record is None:
            QMessageBox.warning(self, "Data NF cliente", "Registro nao encontrado na lista atual.")
            return
        self._update_customer_invoice_date_for_record(record)

    def _selected_record(self):
        row = self.table.selected_row()
        if row is None:
            return None
        button = self.table.cellWidget(row, 0)
        record_id = button.property("record_id") if button else None
        return next((item for item in self.current_records if item.id == record_id), None)

    def update_selected_customer_invoice_date(self):
        record = self._selected_record()
        if record is None:
            QMessageBox.information(self, "Data NF cliente", "Selecione uma linha da gestao.")
            return
        self._update_customer_invoice_date_for_record(record)

    def _update_customer_invoice_date_for_record(self, record):
        if self.controller.update_customer_invoice_date_from_description(record):
            self.refresh()
            QMessageBox.information(
                self,
                "Data NF cliente",
                "Data da NF cliente atualizada pela descricao da NFS-e.",
            )
        else:
            QMessageBox.warning(
                self,
                "Data NF cliente",
                "Nao encontrei uma data apos o termo 'DATADA DE;' na descricao da NFS-e.",
            )

    def update_filtered_customer_invoice_dates(self):
        if not self.current_records:
            QMessageBox.information(self, "Data NF cliente", "Nao ha registros no intervalo filtrado.")
            return
        stats = self.controller.update_filtered_customer_invoice_dates(self.current_records)
        self.refresh()
        QMessageBox.information(
            self,
            "Data NF cliente",
            (
                f"{stats['updated']} registro(s) atualizado(s). "
                f"{stats['skipped']} registro(s) sem data localizada na descricao."
            ),
        )

    def sync_xml_folder(self):
        try:
            stats = self.controller.sync_xml_folder()
            self.refresh()
            QMessageBox.information(
                self,
                "Atualizacao por XMLs",
                (
                    f"{stats['imported']} XML(s) importado(s). "
                    f"{stats['errors']} arquivo(s) ignorado(s)."
                ),
            )
        except Exception as error:
            QMessageBox.critical(self, "Atualizacao por XMLs", str(error))

    def start_portal_scan(self):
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
        password, ok = QInputDialog.getText(
            self,
            "Senha do certificado",
            "Digite a senha do certificado A1:",
            QLineEdit.Password,
        )
        if not ok:
            return
        try:
            self.controller.start_portal_scan(certificate_path, password)
        except Exception as error:
            QMessageBox.critical(self, "Varrer portal nacional", str(error))

    def check_logistics_upload(self):
        if not self.current_records:
            QMessageBox.information(self, "Verificar upload", "Nao ha registros no intervalo filtrado.")
            return
        try:
            self.controller.start_logistics_status_check(self.current_records)
        except Exception as error:
            QMessageBox.critical(self, "Verificar upload", str(error))

    def upload_pending_logistics(self):
        if not self.current_records:
            QMessageBox.information(self, "Enviar pendentes", "Nao ha registros no intervalo filtrado.")
            return
        try:
            self.controller.start_logistics_upload(self.current_records)
        except Exception as error:
            QMessageBox.critical(self, "Enviar pendentes", str(error))

    def _on_progress(self, current, total, message):
        self.status_label.setText(f"Processando gestao: {message} ({current}/{total}).")

    def _show_login_message(self, url):
        QMessageBox.information(
            self,
            "Entre no Portal Logistica",
            "Conclua o login na janela do navegador que foi aberta.\n\n"
            "O programa continuara automaticamente depois da autenticacao.",
        )

    def _on_item_completed(self, result):
        status = result.get("upload_status", "")
        details = result.get("details", "")
        customer_invoice = result.get("customer_invoice", "")
        self.status_label.setText(
            f"NF cliente {customer_invoice}: upload {status}. {details}"
        )

    def _on_log(self, level, message):
        if level in {"INFO", "SUCCESS", "WARNING"}:
            self.status_label.setText(message)

    def _on_completed(self, stats):
        self.refresh()
        action = stats.get("action", "")
        if action == "check":
            title = "Verificar upload"
            message = (
                f"{stats.get('updated', 0)} registro(s) atualizado(s); "
                f"{stats.get('errors', 0)} erro(s)."
            )
        elif action == "upload":
            title = "Enviar pendentes"
            message = (
                f"{stats.get('uploaded', 0)} upload(s) confirmado(s); "
                f"{stats.get('skipped', 0)} ignorado(s); "
                f"{stats.get('errors', 0)} erro(s)."
            )
        else:
            title = "Varrer portal nacional"
            message = f"{stats.get('imported', 0)} XML(s) importado(s) do portal nacional."
        QMessageBox.information(
            self,
            title,
            message,
        )

    def _on_failed(self, message):
        QMessageBox.critical(self, "Gestao", message)

    def _on_cancelled(self):
        self.status_label.setText("Varredura cancelada.")

    def _set_running(self, running):
        self.actions_button.setEnabled(not running)
        self.cancel_button.setEnabled(running)

    def export(self):
        if not self.current_records:
            QMessageBox.information(self, "Exportar base", "Nao ha dados para exportar.")
            return
        model, ok = QInputDialog.getItem(
            self,
            "Exportar",
            "Escolha o modelo de exportacao:",
            [
                "Base de gestao completa",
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
            "Exportar base de gestao",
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
            QMessageBox.information(self, "Exportar base", f"Base exportada:\n{path}")
        except Exception as error:
            QMessageBox.critical(self, "Exportar base", str(error))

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
            QMessageBox.information(self, "Exportar modelo para download", f"Modelo exportado:\n{path}")
        except Exception as error:
            QMessageBox.critical(self, "Exportar modelo para download", str(error))

    def export_municipal_transport_template(self):
        if not self.current_records:
            QMessageBox.information(self, "Exportar modelo municipal", "Nao ha dados para exportar.")
            return
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Exportar modelo nota municipal transportadora",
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
            QMessageBox.information(
                self,
                "Exportar modelo municipal",
                f"Planilha exportada:\n{path}",
            )
        except Exception as error:
            QMessageBox.critical(self, "Exportar modelo municipal", str(error))

