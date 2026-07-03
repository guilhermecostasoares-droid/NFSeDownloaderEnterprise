from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QPushButton,
    QSizePolicy,
)


class Toolbar(QFrame):
    """
    Toolbar corporativa reutilizável.

    Os botões podem ser ocultados, renomeados e reutilizados
    em qualquer tela da aplicação.
    """

    newClicked = Signal()
    refreshClicked = Signal()
    downloadClicked = Signal()
    exportClicked = Signal()
    clearClicked = Signal()
    settingsClicked = Signal()

    def __init__(self):
        super().__init__()

        self.setObjectName("Toolbar")

        layout = QHBoxLayout(self)

        layout.setContentsMargins(10, 10, 10, 10)

        layout.setSpacing(8)

        self.btnNew = self._create_button("➕ Novo")
        self.btnRefresh = self._create_button("🔄 Atualizar")
        self.btnDownload = self._create_button("📥 Download")
        self.btnExport = self._create_button("📤 Exportar")
        self.btnClear = self._create_button("🗑 Limpar")
        self.btnSettings = self._create_button("⚙ Config.")

        layout.addWidget(self.btnNew)
        layout.addWidget(self.btnRefresh)
        layout.addWidget(self.btnDownload)
        layout.addWidget(self.btnExport)
        layout.addWidget(self.btnClear)

        layout.addStretch()

        layout.addWidget(self.btnSettings)

        self.btnNew.clicked.connect(self.newClicked.emit)
        self.btnRefresh.clicked.connect(self.refreshClicked.emit)
        self.btnDownload.clicked.connect(self.downloadClicked.emit)
        self.btnExport.clicked.connect(self.exportClicked.emit)
        self.btnClear.clicked.connect(self.clearClicked.emit)
        self.btnSettings.clicked.connect(self.settingsClicked.emit)

    # ---------------------------------------------------------

    def _create_button(self, text):

        button = QPushButton(text)

        button.setObjectName("ToolbarButton")

        button.setCursor(Qt.PointingHandCursor)

        button.setMinimumHeight(38)

        button.setSizePolicy(
            QSizePolicy.Fixed,
            QSizePolicy.Fixed,
        )

        return button

    # ---------------------------------------------------------

    def set_button_text(self, button_name: str, text: str):

        mapping = {
            "new": self.btnNew,
            "refresh": self.btnRefresh,
            "download": self.btnDownload,
            "export": self.btnExport,
            "clear": self.btnClear,
            "settings": self.btnSettings,
        }

        if button_name in mapping:
            mapping[button_name].setText(text)

    # ---------------------------------------------------------

    def set_button_visible(self, button_name: str, visible: bool):

        mapping = {
            "new": self.btnNew,
            "refresh": self.btnRefresh,
            "download": self.btnDownload,
            "export": self.btnExport,
            "clear": self.btnClear,
            "settings": self.btnSettings,
        }

        if button_name in mapping:
            mapping[button_name].setVisible(visible)

    # ---------------------------------------------------------

    def enable_all(self, enabled=True):

        for btn in (
            self.btnNew,
            self.btnRefresh,
            self.btnDownload,
            self.btnExport,
            self.btnClear,
            self.btnSettings,
        ):
            btn.setEnabled(enabled)