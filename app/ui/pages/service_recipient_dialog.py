from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.services.service_recipient_service import ServiceRecipientService


class ServiceRecipientDialog(QDialog):
    def __init__(self, recipient=None, parent=None):
        super().__init__(parent)
        self.recipient = recipient
        self.is_edit = recipient is not None
        title = "Editar tomador" if self.is_edit else "Novo tomador"
        self.setWindowTitle(title)
        self.resize(680, 520)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(16)

        tabs = QTabWidget()
        tabs.addTab(self._build_identification_tab(), "Identificação")
        tabs.addTab(self._build_address_tab(), "Endereço")
        layout.addWidget(tabs)

        actions = QHBoxLayout()
        actions.addStretch()
        cancel = QPushButton("Cancelar")
        save = QPushButton("Salvar" if self.is_edit else "Adicionar")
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

        self.code = self._line(self._value("code"))
        self.document = self._line(self._display_document())
        self.municipal_registration = self._line(self._value("municipal_registration"))
        self.name = self._line(self._value("name"))

        form.addRow("Código", self.code)
        form.addRow("CNPJ/CPF", self.document)
        form.addRow("Inscrição municipal", self.municipal_registration)
        form.addRow("Razão social", self.name)
        return widget

    def _build_address_tab(self):
        widget = QWidget()
        form = QFormLayout(widget)
        form.setContentsMargins(12, 12, 12, 12)
        form.setSpacing(10)

        self.address_street = self._line(self._value("address_street"))
        self.address_number = self._line(self._value("address_number"))
        self.address_complement = self._line(self._value("address_complement"))
        self.address_district = self._line(self._value("address_district"))
        self.address_city = self._line(self._value("address_city"))
        self.address_state = self._line(self._value("address_state"))
        self.address_zip = self._line(self._value("address_zip"))
        self.municipality_code = self._line(self._value("municipality_code"))

        form.addRow("Endereço", self.address_street)
        form.addRow("Número", self.address_number)
        form.addRow("Complemento", self.address_complement)
        form.addRow("Bairro", self.address_district)
        form.addRow("Município", self.address_city)
        form.addRow("UF", self.address_state)
        form.addRow("CEP", self.address_zip)
        form.addRow("Código do município", self.municipality_code)
        return widget

    def _value(self, field: str) -> str:
        if self.recipient is None:
            return ""
        return getattr(self.recipient, field, "") or ""

    def _display_document(self) -> str:
        document = self._value("document")
        if not document:
            return ""
        return ServiceRecipientService.format_document(document)

    @staticmethod
    def _line(value):
        field = QLineEdit(str(value or ""))
        field.setMinimumHeight(34)
        return field

    def values(self):
        return {
            "code": self.code.text().strip(),
            "document": self.document.text().strip(),
            "municipal_registration": self.municipal_registration.text().strip(),
            "name": self.name.text().strip(),
            "address_street": self.address_street.text().strip(),
            "address_number": self.address_number.text().strip(),
            "address_complement": self.address_complement.text().strip(),
            "address_district": self.address_district.text().strip(),
            "address_city": self.address_city.text().strip(),
            "address_state": self.address_state.text().strip(),
            "address_zip": self.address_zip.text().strip(),
            "municipality_code": self.municipality_code.text().strip(),
        }

    def _accept_if_valid(self):
        normalized = ServiceRecipientService.normalize_values(self.values())
        errors = ServiceRecipientService.validate_values(normalized)
        if errors:
            QMessageBox.warning(self, "Validação", "\n".join(errors))
            return
        self.accept()
