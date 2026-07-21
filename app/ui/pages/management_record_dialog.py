import pandas as pd
from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.services.management_export_service import format_date


class ManagementRecordDialog(QDialog):
    def __init__(self, record, parent=None):
        super().__init__(parent)
        self.record = record
        self.setWindowTitle(f"Registro — NF cliente {record.customer_invoice or '—'}")
        self.resize(720, 560)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(16)

        tabs = QTabWidget()
        tabs.addTab(self._build_identification_tab(), "Identificação")
        tabs.addTab(self._build_customer_tab(), "Tomador e serviço")
        tabs.addTab(self._build_financial_tab(), "Valores")
        tabs.addTab(self._build_operational_tab(), "Operação")
        tabs.addTab(self._build_files_tab(), "Arquivos e observações")
        layout.addWidget(tabs)

        actions = QHBoxLayout()
        fill_xml = QPushButton("Preencher vazios pelo XML")
        fill_xml.clicked.connect(self._fill_blanks_from_xml)
        actions.addWidget(fill_xml)
        actions.addStretch()
        cancel = QPushButton("Cancelar")
        save = QPushButton("Salvar alterações")
        save.setDefault(True)
        cancel.clicked.connect(self.reject)
        save.clicked.connect(self._accept_if_valid)
        actions.addWidget(cancel)
        actions.addWidget(save)
        layout.addLayout(actions)

    def _build_identification_tab(self):
        widget = QWidget()
        form = QFormLayout(widget)
        form.setContentsMargins(12, 12, 12, 12)
        form.setSpacing(10)

        self.customer_invoice = self._line(self.record.customer_invoice)
        self.customer_invoice_issue_date = self._line(
            format_date(self.record.customer_invoice_issue_date)
        )
        self.nfse_number = self._line(self.record.nfse_number)
        self.nfse_access_key = self._line(self.record.nfse_access_key)
        self.issue_date = self._line(format_date(self.record.issue_date))
        self.verification_code = self._line(self.record.verification_code)

        form.addRow("NF cliente", self.customer_invoice)
        form.addRow("Data NF cliente", self.customer_invoice_issue_date)
        form.addRow("Número NFS-e", self.nfse_number)
        form.addRow("Chave NFS-e", self.nfse_access_key)
        form.addRow("Data emissão NFS-e", self.issue_date)
        form.addRow("Código verificação", self.verification_code)
        return widget

    def _build_customer_tab(self):
        widget = QWidget()
        form = QFormLayout(widget)
        form.setContentsMargins(12, 12, 12, 12)

        self.customer_document = self._line(self.record.customer_document)
        self.customer_name = self._line(self.record.customer_name)
        self.municipal_service = self._line(self.record.municipal_service)
        self.national_service = self._line(self.record.national_service)

        form.addRow("CNPJ tomador", self.customer_document)
        form.addRow("Tomador", self.customer_name)
        form.addRow("Serviço municipal", self.municipal_service)
        form.addRow("Serviço nacional", self.national_service)
        return widget

    def _build_financial_tab(self):
        widget = QWidget()
        form = QFormLayout(widget)
        form.setContentsMargins(12, 12, 12, 12)

        self.service_value = self._line(f"{self.record.service_value:.2f}")
        self.net_value = self._line(f"{self.record.net_value:.2f}")
        self.iss_value = self._line(f"{self.record.iss_value:.2f}")

        form.addRow("Valor serviço", self.service_value)
        form.addRow("Valor líquido", self.net_value)
        form.addRow("ISS", self.iss_value)
        return widget

    def _build_operational_tab(self):
        widget = QWidget()
        form = QFormLayout(widget)
        form.setContentsMargins(12, 12, 12, 12)

        self.transport_code = self._line(self.record.transport_code)
        self.center = self._line(self.record.center)
        self.vehicle_plate = self._line(self.record.vehicle_plate)
        self.model = self._line(self.record.model)
        self.management_group = self._line(self.record.management_group)
        self.management_tag = self._line(self.record.management_tag)

        form.addRow("Transporte", self.transport_code)
        form.addRow("Centro", self.center)
        form.addRow("Placa", self.vehicle_plate)
        form.addRow("Modelo", self.model)
        form.addRow("Grupo", self.management_group)
        form.addRow("Tag", self.management_tag)
        return widget

    def _build_files_tab(self):
        widget = QWidget()
        form = QFormLayout(widget)
        form.setContentsMargins(12, 12, 12, 12)

        self.xml_path = self._line(self.record.xml_path)
        self.pdf_path = self._line(self.record.pdf_path)
        self.upload_status = self._line(self.record.upload_status)
        self.description = QPlainTextEdit(self.record.description)
        self.description.setMinimumHeight(80)
        self.issue_details = QPlainTextEdit(self.record.issue_details)
        self.issue_details.setMinimumHeight(70)

        form.addRow("Caminho XML", self.xml_path)
        form.addRow("Caminho PDF", self.pdf_path)
        form.addRow("Status upload", self.upload_status)
        form.addRow("Descrição NFS-e", self.description)
        form.addRow("Detalhes", self.issue_details)
        return widget

    @staticmethod
    def _line(value):
        field = QLineEdit(str(value or ""))
        field.setMinimumHeight(34)
        return field

    def values(self):
        return {
            "customer_invoice": self.customer_invoice.text().strip(),
            "customer_invoice_issue_date": self._parse_date(
                self.customer_invoice_issue_date.text()
            ),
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

    def _fill_blanks_from_xml(self):
        from PySide6.QtWidgets import QMessageBox

        from app.services.nfse_xml_management_service import NfseXmlManagementService

        xml_path = self._resolve_dialog_xml_path()
        if xml_path is None:
            QMessageBox.warning(
                self,
                "Preencher pelo XML",
                "XML da NFS-e não encontrado. Informe o caminho XML ou sincronize a pasta.",
            )
            return
        try:
            parsed = NfseXmlManagementService().parse_file(xml_path).as_record()
        except Exception as error:
            QMessageBox.critical(self, "Preencher pelo XML", str(error))
            return

        applied = 0
        applied += self._fill_line(self.customer_invoice, parsed.get("customer_invoice"))
        applied += self._fill_line(
            self.customer_invoice_issue_date,
            format_date(parsed.get("customer_invoice_issue_date")),
        )
        applied += self._fill_line(self.nfse_number, parsed.get("nfse_number"))
        applied += self._fill_line(self.nfse_access_key, parsed.get("nfse_access_key"))
        applied += self._fill_line(self.issue_date, format_date(parsed.get("issue_date")))
        applied += self._fill_line(self.verification_code, parsed.get("verification_code"))
        applied += self._fill_line(self.customer_document, parsed.get("customer_document"))
        applied += self._fill_line(self.customer_name, parsed.get("customer_name"))
        applied += self._fill_line(self.municipal_service, parsed.get("municipal_service"))
        applied += self._fill_line(self.national_service, parsed.get("national_service"))
        applied += self._fill_money(self.service_value, parsed.get("service_value"))
        applied += self._fill_money(self.net_value, parsed.get("net_value"))
        applied += self._fill_money(self.iss_value, parsed.get("iss_value"))
        applied += self._fill_line(self.transport_code, parsed.get("transport_code"))
        applied += self._fill_line(self.center, parsed.get("center"))
        applied += self._fill_line(self.vehicle_plate, parsed.get("vehicle_plate"))
        applied += self._fill_line(self.model, parsed.get("model"))
        applied += self._fill_line(self.management_group, parsed.get("management_group"))
        applied += self._fill_line(self.management_tag, parsed.get("management_tag"))
        applied += self._fill_line(self.xml_path, str(xml_path))
        applied += self._fill_plain(self.description, parsed.get("description"))

        if applied:
            QMessageBox.information(
                self,
                "Preencher pelo XML",
                f"{applied} campo(s) em branco preenchido(s). Clique em Salvar alterações para gravar.",
            )
        else:
            QMessageBox.information(
                self,
                "Preencher pelo XML",
                "Nenhum campo em branco pôde ser preenchido com os dados do XML.",
            )

    def _resolve_dialog_xml_path(self):
        from pathlib import Path

        current = Path(self.xml_path.text().strip())
        if current.is_file():
            return current.resolve()

        number = self.nfse_number.text().strip()
        access_key = self.nfse_access_key.text().strip()
        parent = self.parent()
        folder = None
        if parent is not None and hasattr(parent, "controller"):
            folder = Path(
                parent.controller.container.config.get("xml_folder", "downloads/xml")
                or "downloads/xml"
            ).resolve()
        if folder is None or not folder.is_dir():
            return None
        candidates = []
        if number:
            candidates.append(folder / f"NFSe_{number}.xml")
        if access_key:
            candidates.append(folder / f"NFSe_{access_key}.xml")
        for candidate in candidates:
            if candidate.is_file():
                return candidate.resolve()
        if number:
            for path in sorted(folder.glob("*.xml")):
                stem = path.stem
                if stem.endswith(number) or f"_{number}" in stem:
                    return path.resolve()
        return None

    @staticmethod
    def _fill_line(widget, value):
        if widget.text().strip():
            return 0
        text = str(value or "").strip()
        if not text:
            return 0
        widget.setText(text)
        return 1

    @staticmethod
    def _fill_money(widget, value):
        current = ManagementRecordDialog._money(widget.text())
        if abs(current) >= 1e-9:
            return 0
        try:
            amount = float(value or 0)
        except (TypeError, ValueError):
            return 0
        if abs(amount) < 1e-9:
            return 0
        widget.setText(f"{amount:.2f}")
        return 1

    @staticmethod
    def _fill_plain(widget, value):
        if widget.toPlainText().strip():
            return 0
        text = str(value or "").strip()
        if not text:
            return 0
        widget.setPlainText(text)
        return 1

    def _accept_if_valid(self):
        try:
            self.values()
            self.accept()
        except Exception as error:
            from PySide6.QtWidgets import QMessageBox

            QMessageBox.warning(self, "Editar registro", str(error))

    @staticmethod
    def _parse_date(value):
        text = str(value or "").strip()
        if not text:
            return None
        try:
            return pd.to_datetime(text, dayfirst=True).date()
        except Exception as error:
            raise ValueError(f"Data inválida: {text}. Use dd/mm/aaaa.") from error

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
            raise ValueError(f"Valor inválido: {value}") from error
