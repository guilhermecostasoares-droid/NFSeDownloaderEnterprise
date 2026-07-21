from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QVBoxLayout,
)

ISSUE_OPTIONS = [
    (
        "municipal_webservice",
        "WebService municipal ABRASF (João Monlevade / EL)",
    ),
    ("municipal_portal", "Portal municipal João Monlevade (navegador)"),
    (
        "national_webservice",
        "WebService Nacional (somente municípios do Emissor Nacional)",
    ),
]

CHANNEL_LABELS = {
    "municipal_webservice": "WebService municipal ABRASF",
    "municipal_portal": "portal municipal de João Monlevade",
    "national_webservice": "WebService Nacional",
}


class ManagementIssueDialog(QDialog):
    """Diálogo para escolher o canal de emissão na gestão."""

    def __init__(self, eligible_count: int = 0, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Emitir NFS-e")
        self.setMinimumWidth(520)
        self.eligible_count = eligible_count
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 20, 20, 20)
        layout.setSpacing(12)

        summary = QLabel(
            f"{self.eligible_count} nota(s) elegível(is) no filtro atual "
            "(Emissão Pendente com dados completos)."
        )
        summary.setWordWrap(True)
        layout.addWidget(summary)

        label = QLabel("Escolha o tipo de emissão:")
        layout.addWidget(label)

        self.type_combo = QComboBox()
        self.type_combo.setMinimumHeight(36)
        for key, text in ISSUE_OPTIONS:
            self.type_combo.addItem(text, key)
        self.type_combo.setCurrentIndex(0)
        layout.addWidget(self.type_combo)

        hint = QLabel(
            "Para João Monlevade/MG use o WebService municipal ABRASF "
            "(certificado A1 + inscrição municipal em Configurações). "
            "O WebService Nacional (SEFIN) não aceita este município (E0037)."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #5c6778;")
        layout.addWidget(hint)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("Emitir")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("Cancelar")
        layout.addWidget(buttons)

    def selected_key(self):
        return self.type_combo.currentData()
