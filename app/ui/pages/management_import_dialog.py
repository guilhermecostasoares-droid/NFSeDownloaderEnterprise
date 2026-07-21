from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QVBoxLayout,
)

IMPORT_OPTIONS = [
    ("planilha", "Importar planilha"),
    ("sap", "Importar SAP"),
    ("entradas", "Importar entradas (descargas)"),
    ("pagamentos", "Importar pagamentos"),
]


class ManagementImportDialog(QDialog):
    """Diálogo para escolher o tipo de importação na gestão."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Importar")
        self.setMinimumWidth(420)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        label = QLabel("Escolha o tipo de importação:")
        layout.addWidget(label)

        self.type_combo = QComboBox()
        self.type_combo.setMinimumHeight(36)
        for key, text in IMPORT_OPTIONS:
            self.type_combo.addItem(text, key)
        layout.addWidget(self.type_combo)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("OK")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        layout.addWidget(buttons)

    def selected_key(self):
        return self.type_combo.currentData()
