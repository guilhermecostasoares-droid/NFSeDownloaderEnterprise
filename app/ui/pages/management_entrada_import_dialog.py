from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from app.services.management_entrada_import_service import DEFAULT_TRANSPORTADOR_CNPJ


class ManagementEntradaImportDialog(QDialog):
    """Diálogo para importar entradas cruzando planilhas de entradas e descargas."""

    def __init__(self, config=None, parent=None):
        super().__init__(parent)
        self.config = config
        self.setWindowTitle("Importar entradas (descargas)")
        self.setMinimumWidth(640)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        intro = QLabel(
            "Importa NF cliente vinculadas a descargas do transportador informado, "
            "filtrando pelo intervalo de data de descarga. "
            "O vínculo é feito por Transporte de Entrada = _Id."
        )
        intro.setWordWrap(True)
        intro.setStyleSheet("color: #5c6778;")
        layout.addWidget(intro)

        form = QFormLayout()
        form.setSpacing(10)

        self.transportador_edit = QLineEdit()
        self.transportador_edit.setPlaceholderText("CNPJ do transportador")
        self.transportador_edit.setText(
            self._config_value(
                "discharge_import_carrier_cnpj",
                DEFAULT_TRANSPORTADOR_CNPJ,
            )
        )
        form.addRow("Transportador (CNPJ)", self.transportador_edit)

        self.date_start = QDateEdit()
        self.date_start.setCalendarPopup(True)
        self.date_start.setDisplayFormat("dd/MM/yyyy")
        self.date_start.setDate(QDate.currentDate().addMonths(-1))
        self.date_start.setMinimumDate(QDate(2000, 1, 1))

        self.date_end = QDateEdit()
        self.date_end.setCalendarPopup(True)
        self.date_end.setDisplayFormat("dd/MM/yyyy")
        self.date_end.setDate(QDate.currentDate())
        self.date_end.setMinimumDate(QDate(2000, 1, 1))

        form.addRow("Data descarga início", self.date_start)
        form.addRow("Data descarga fim", self.date_end)

        self.entradas_edit = QLineEdit()
        self.entradas_edit.setPlaceholderText("Arquivo exportado (.xlsx ou .csv)")
        self.entradas_button = QPushButton("Arquivo…")
        self.entradas_button.clicked.connect(lambda: self._pick_file(self.entradas_edit))
        entradas_row = QHBoxLayout()
        entradas_row.addWidget(self.entradas_edit, 1)
        entradas_row.addWidget(self.entradas_button)
        form.addRow("Recebimentos", entradas_row)

        self.descargas_edit = QLineEdit()
        self.descargas_edit.setPlaceholderText("Arquivo exportado (.xlsx ou .csv)")
        self.descargas_button = QPushButton("Arquivo…")
        self.descargas_button.clicked.connect(lambda: self._pick_file(self.descargas_edit))
        descargas_row = QHBoxLayout()
        descargas_row.addWidget(self.descargas_edit, 1)
        descargas_row.addWidget(self.descargas_button)
        form.addRow("Descargas", descargas_row)

        layout.addLayout(form)

        hint = QLabel(
            "Selecione arquivos locais exportados em CSV ou XLSX. "
            "A aplicacao nao baixa mais dados de planilhas online."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #5c6778; font-size: 12px;")
        layout.addWidget(hint)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Cancel | QDialogButtonBox.StandardButton.Ok
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Importar")
        buttons.accepted.connect(self._accept_if_valid)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        for widget in (
            self.entradas_button,
            self.descargas_button,
            buttons.button(QDialogButtonBox.StandardButton.Ok),
            buttons.button(QDialogButtonBox.StandardButton.Cancel),
        ):
            widget.setCursor(Qt.PointingHandCursor)

    def _config_value(self, key: str, default: str) -> str:
        if self.config is None:
            return default
        return str(self.config.get(key, default) or default)

    def _pick_file(self, target: QLineEdit):
        file_path, _ = QFileDialog.getOpenFileName(
            self,
            "Selecionar planilha",
            "",
            "Planilhas (*.xlsx *.xlsm *.csv *.tsv)",
        )
        if file_path:
            target.setText(file_path)

    def _accept_if_valid(self):
        if not self.transportador_edit.text().strip():
            QMessageBox.warning(self, "Dados inválidos", "Informe o CNPJ do transportador.")
            self.transportador_edit.setFocus()
            return
        entradas_source = self.entradas_edit.text().strip()
        descargas_source = self.descargas_edit.text().strip()
        if not entradas_source:
            QMessageBox.warning(
                self,
                "Dados inválidos",
                "Informe o arquivo da planilha de recebimentos.",
            )
            return
        if not descargas_source:
            QMessageBox.warning(
                self,
                "Dados inválidos",
                "Informe o arquivo da planilha de Descargas.",
            )
            return
        if self.date_start.date() > self.date_end.date():
            QMessageBox.warning(
                self,
                "Dados inválidos",
                "A data de início não pode ser posterior à data de fim.",
            )
            return
        self.accept()

    def values(self) -> dict:
        return {
            "entradas_source": self.entradas_edit.text().strip(),
            "descargas_source": self.descargas_edit.text().strip(),
            "transportador_cnpj": self.transportador_edit.text().strip(),
            "discharge_date_start": self.date_start.date().toPython(),
            "discharge_date_end": self.date_end.date().toPython(),
        }

    def save_preferences(self):
        if self.config is None:
            return
        self.config.set(
            "discharge_import_carrier_cnpj",
            self.transportador_edit.text().strip(),
        )
