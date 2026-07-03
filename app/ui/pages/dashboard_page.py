from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QGridLayout,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.ui.components.dashboard_card import DashboardCard
from app.ui.components.dashboard_log import DashboardLog


class DashboardPage(QWidget):

    def __init__(self):
        super().__init__()

        self._build_ui()

    # ==========================================================
    # Interface
    # ==========================================================

    def _build_ui(self):

        self.main_layout = QVBoxLayout(self)

        self.main_layout.setContentsMargins(15, 15, 15, 15)

        self.main_layout.setSpacing(15)

        self._build_cards()

        self._build_table()

        self._build_logs()

    # ==========================================================
    # Cards
    # ==========================================================

    def _build_cards(self):

        grid = QGridLayout()

        grid.setSpacing(15)

        self.card_xml = DashboardCard(
            "XML Baixados",
            "📄",
            "#2E86DE",
            "0",
        )

        self.card_pdf = DashboardCard(
            "PDF Baixados",
            "📑",
            "#27AE60",
            "0",
        )

        self.card_downloads = DashboardCard(
            "Downloads Hoje",
            "⬇",
            "#F39C12",
            "0",
        )

        self.card_errors = DashboardCard(
            "Erros",
            "⚠",
            "#E74C3C",
            "0",
        )

        grid.addWidget(self.card_xml, 0, 0)
        grid.addWidget(self.card_pdf, 0, 1)
        grid.addWidget(self.card_downloads, 1, 0)
        grid.addWidget(self.card_errors, 1, 1)

        self.main_layout.addLayout(grid)

    # ==========================================================
    # Últimos Downloads
    # ==========================================================

    def _build_table(self):

        titulo = QLabel("Últimos Downloads")

        titulo.setAlignment(Qt.AlignLeft)

        titulo.setStyleSheet(
            """
            font-size:18px;
            font-weight:bold;
            """
        )

        self.main_layout.addWidget(titulo)

        self.table = QTableWidget()

        self.table.setColumnCount(6)

        self.table.setHorizontalHeaderLabels(
            [
                "Data",
                "Município",
                "XML",
                "PDF",
                "Status",
                "Tempo",
            ]
        )

        self.table.horizontalHeader().setStretchLastSection(True)

        self.table.setRowCount(0)

        self.main_layout.addWidget(self.table)

    # ==========================================================
    # Logs
    # ==========================================================

    def _build_logs(self):

        titulo = QLabel("Log da Aplicação")

        titulo.setAlignment(Qt.AlignLeft)

        titulo.setStyleSheet(
            """
            font-size:18px;
            font-weight:bold;
            """
        )

        self.main_layout.addWidget(titulo)

        self.logs = DashboardLog()

        self.logs.setMinimumHeight(220)

        self.main_layout.addWidget(self.logs)

    # ==========================================================
    # API
    # ==========================================================

    def add_download(self, values):

        row = self.table.rowCount()

        self.table.insertRow(row)

        for column, value in enumerate(values):

            self.table.setItem(
                row,
                column,
                QTableWidgetItem(str(value)),
            )