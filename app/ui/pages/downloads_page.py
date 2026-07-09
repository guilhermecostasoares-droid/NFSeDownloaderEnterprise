from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.ui.components.data_table import DataTable


class DownloadsPage(QWidget):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.row_by_number = {}
        self._build_ui()
        self._connect_events()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        title = QLabel("Baixar NFS-e por planilha")
        title.setStyleSheet("font-size:22px; font-weight:bold;")
        layout.addWidget(title)

        help_text = QLabel(
            "Importe uma planilha com “Número NFS-e” e “Data de emissão”. "
            "O programa usa seu certificado A1 para consultar a API oficial, baixa "
            "os arquivos encontrados e marca as demais notas como pendentes. "
            "Se a opção de upload for marcada, o sistema separa os arquivos prontos "
            "para anexar no portal logístico."
        )
        help_text.setWordWrap(True)
        layout.addWidget(help_text)

        actions = QHBoxLayout()
        self.import_button = QPushButton("Importar planilha")
        self.template_button = QPushButton("Abrir modelo de planilha")
        self.start_button = QPushButton("Sincronizar e baixar")
        self.cancel_button = QPushButton("Cancelar")
        self.folder_button = QPushButton("Abrir pasta de downloads")
        self.start_button.setEnabled(False)
        self.cancel_button.setEnabled(False)
        actions.addWidget(self.import_button)
        actions.addWidget(self.template_button)
        actions.addWidget(self.start_button)
        actions.addWidget(self.cancel_button)
        actions.addStretch()
        actions.addWidget(self.folder_button)
        layout.addLayout(actions)

        certificate = QHBoxLayout()
        self.certificate_edit = QLineEdit()
        self.certificate_edit.setPlaceholderText("Arquivo do certificado A1 (.pfx ou .p12)")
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
        layout.addLayout(certificate)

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
        layout.addLayout(options)

        self.file_label = QLabel("Nenhuma planilha importada.")
        self.file_label.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(self.file_label)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        layout.addWidget(self.progress)

        self.status_label = QLabel("Aguardando planilha.")
        layout.addWidget(self.status_label)

        self.table = DataTable(
            [
                "Número NFS-e",
                "Data de emissão",
                "NF cliente",
                "Data NF cliente",
                "Linha",
                "XML",
                "PDF",
                "Upload",
                "Status",
                "Detalhes",
            ]
        )
        layout.addWidget(self.table)

    def _connect_events(self):
        self.import_button.clicked.connect(self._choose_file)
        self.template_button.clicked.connect(self._open_template)
        self.certificate_button.clicked.connect(self._choose_certificate)
        self.start_button.clicked.connect(self._start)
        self.cancel_button.clicked.connect(self.controller.cancel)
        self.folder_button.clicked.connect(self._open_folder)
        self.controller.imported.connect(self._show_invoices)
        self.controller.login_required.connect(self._show_login_message)
        self.controller.progress.connect(self._show_progress)
        self.controller.item_completed.connect(self._show_result)
        self.controller.log.connect(self._show_log)
        self.controller.failed.connect(self._show_error)
        self.controller.completed.connect(self._completed)
        self.controller.cancelled.connect(self._cancelled)
        self.controller.running_changed.connect(self._set_running)

    def _choose_file(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Importar planilha de NFS-e",
            "",
            "Planilhas (*.xlsx *.xlsm *.csv *.tsv *.xls)",
        )
        if not file_path:
            return
        try:
            self.controller.import_spreadsheet(file_path)
        except Exception as error:
            QMessageBox.critical(self, "Planilha inválida", str(error))

    def _show_invoices(self, invoices, file_path):
        self.file_label.setText(f"{Path(file_path).name} — {len(invoices)} nota(s)")
        self.table.setSortingEnabled(False)
        self.table.clear_rows()
        self.row_by_number.clear()
        for invoice in invoices:
            row = self.table.rowCount()
            self.table.add_row(
                [
                    invoice.number,
                    invoice.issue_date.strftime("%d/%m/%Y"),
                    invoice.customer_invoice,
                    (
                        invoice.customer_invoice_issue_date.strftime("%d/%m/%Y")
                        if invoice.customer_invoice_issue_date
                        else ""
                    ),
                    invoice.source_row,
                    "—",
                    "—",
                    "—",
                    "Pendente",
                    "",
                ]
            )
            self.row_by_number[invoice.number] = row
        self.table.setSortingEnabled(True)
        self.start_button.setEnabled(True)
        self.status_label.setText("Planilha pronta para processar.")
        self.progress.setValue(0)

    def _start(self):
        try:
            self.table.setSortingEnabled(False)
            for row in range(self.table.rowCount()):
                self.table.item(row, 7).setText("—")
                self.table.item(row, 8).setText("Pendente")
                self.table.item(row, 9).setText("")
            self.controller.start(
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

    def _show_login_message(self, url):
        is_sap = "portallogistica" in str(url).lower()
        portal_name = "Portal Logística" if is_sap else "Portal Nacional"
        self.status_label.setText("Aguardando seu login no navegador...")
        QMessageBox.information(
            self,
            f"Entre no {portal_name}",
            "Conclua o login na janela do navegador que foi aberta.\n\n"
            "O programa continuará automaticamente depois da autenticação.",
        )

    def _show_progress(self, current, total, number):
        percent = int((current / total) * 100) if total else 0
        self.progress.setValue(percent)
        self.status_label.setText(
            f"Processando NFS-e {number} — {current} de {total} concluída(s)."
        )

    def _show_result(self, result):
        row = self._find_row(result["number"])
        if row is None:
            return
        self.table.item(row, 5).setText("Sim" if result["xml"] else "Não")
        self.table.item(row, 6).setText("Sim" if result["pdf"] else "Não")
        self.table.item(row, 7).setText(result.get("upload_status", "—"))
        self.table.item(row, 8).setText(result["status"])
        self.table.item(row, 9).setText(result["details"])

    def _find_row(self, number):
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            if item and item.text() == number:
                return row
        return None

    def _show_error(self, message):
        self.status_label.setText(message)
        QMessageBox.critical(self, "Falha na automação", message)

    def _show_log(self, level, message):
        if level in {"INFO", "SUCCESS", "WARNING"}:
            self.status_label.setText(message)

    def _completed(self):
        self.status_label.setText("Fila finalizada.")
        self.progress.setValue(100)

    def _cancelled(self):
        self.status_label.setText("Fila cancelada.")

    def _set_running(self, running):
        self.import_button.setEnabled(not running)
        self.start_button.setEnabled(not running and bool(self.controller.invoices))
        self.cancel_button.setEnabled(running)
        self.certificate_button.setEnabled(not running)
        self.password_edit.setEnabled(not running)
        self.upload_check.setEnabled(not running)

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

    def _open_template(self):
        template = (
            Path(__file__).resolve().parents[2]
            / "resources"
            / "templates"
            / "modelo_importacao_nfse.xlsx"
        )
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(template)))

    def shutdown(self):
        if self.controller.is_running():
            self.controller.cancel()
            self.controller.worker.wait(40000)
