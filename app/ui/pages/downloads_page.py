from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QLabel,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)


class DownloadsPage(QWidget):

    def __init__(self):

        super().__init__()

        self._build_ui()

    # ==========================================================
    # Interface
    # ==========================================================

    def _build_ui(self):

        layout = QVBoxLayout(self)

        titulo = QLabel("Downloads")

        titulo.setAlignment(Qt.AlignCenter)

        titulo.setStyleSheet(
            """
            font-size:22px;
            font-weight:bold;
            """
        )

        layout.addWidget(titulo)

        self.table = QTableWidget()

        self.table.setColumnCount(8)

        self.table.setHorizontalHeaderLabels(
            [
                "Município",
                "Competência",
                "XML",
                "PDF",
                "Status",
                "Tempo",
                "Início",
                "Fim",
            ]
        )

        self.table.horizontalHeader().setStretchLastSection(True)

        layout.addWidget(self.table)