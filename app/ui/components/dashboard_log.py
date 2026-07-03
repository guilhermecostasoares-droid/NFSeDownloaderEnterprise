from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QTextCursor
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
)


class DashboardLog(QFrame):
    """
    Painel de logs corporativo.

    Exemplo:

        log = DashboardLog()

        log.info("Login realizado")

        log.success("XML salvo")

        log.error("Falha ao baixar PDF")
    """

    def __init__(self, title="Log Operacional"):

        super().__init__()

        self.setObjectName("DashboardLog")

        layout = QVBoxLayout(self)

        layout.setContentsMargins(15, 15, 15, 15)

        layout.setSpacing(10)

        # =====================================================
        # Header
        # =====================================================

        header = QHBoxLayout()

        self.title = QLabel(title)

        self.title.setObjectName("DashboardLogTitle")

        header.addWidget(self.title)

        header.addStretch()

        self.clearButton = QPushButton("Limpar")

        self.clearButton.setObjectName("DashboardLogButton")

        self.clearButton.clicked.connect(self.clear)

        header.addWidget(self.clearButton)

        layout.addLayout(header)

        # =====================================================
        # Área de Logs
        # =====================================================

        self.editor = QTextEdit()

        self.editor.setReadOnly(True)

        self.editor.setObjectName("DashboardLogEditor")

        layout.addWidget(self.editor)

    # =========================================================

    def _append(self, emoji, color, message):

        hora = datetime.now().strftime("%H:%M:%S")

        self.editor.moveCursor(QTextCursor.End)

        self.editor.setTextColor(QColor(color))

        self.editor.insertPlainText(
            f"{hora}  {emoji}  {message}\n"
        )

        self.editor.moveCursor(QTextCursor.End)

    # =========================================================

    def info(self, message):

        self._append("ℹ", "#3498DB", message)

    # =========================================================

    def success(self, message):

        self._append("✔", "#27AE60", message)

    # =========================================================

    def warning(self, message):

        self._append("⚠", "#F39C12", message)

    # =========================================================

    def error(self, message):

        self._append("✖", "#E74C3C", message)

    # =========================================================

    def clear(self):

        self.editor.clear()

    # =========================================================

    def add_separator(self):

        self.editor.append("----------------------------------------")