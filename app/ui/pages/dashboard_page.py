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

    def __init__(self, controller, bridge):
        super().__init__()

        self.controller = controller
        self.bridge = bridge

        self._build_ui()
        self._connect_events()
        self.refresh()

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
            title="XML Baixados",
            value="0",
            icon="📄",
            color="#2E86DE",
        )

        self.card_pdf = DashboardCard(
            title="PDF Baixados",
            value="0",
            icon="📑",
            color="#27AE60",
        )

        self.card_downloads = DashboardCard(
            title="Downloads Hoje",
            value="0",
            icon="⬇",
            color="#F39C12",
        )

        self.card_errors = DashboardCard(
            title="Erros",
            value="0",
            icon="⚠",
            color="#E74C3C",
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

    def _connect_events(self):

        self.bridge.dashboard_changed.connect(
            self._update_statistics
        )

        self.bridge.dashboard_refresh.connect(
            self.refresh
        )

        self.bridge.log_received.connect(
            self._append_log
        )

    # ==========================================================

    def refresh(self):

        self._update_statistics(
            self.controller.refresh()
        )

        self._update_downloads(
            self.controller.recent_downloads()
        )

    # ==========================================================

    def _update_statistics(self, data):

        self.card_xml.setValue(data.get("xml", 0))
        self.card_pdf.setValue(data.get("pdf", 0))
        self.card_downloads.setValue(data.get("downloads", 0))
        self.card_errors.setValue(data.get("errors", 0))

    # ==========================================================

    def _update_downloads(self, downloads):

        self.table.setRowCount(0)

        for download in downloads:

            execution_date = download.data_execucao

            if hasattr(execution_date, "strftime"):
                execution_date = execution_date.strftime("%d/%m/%Y %H:%M")

            self.add_download(
                (
                    execution_date or "",
                    download.municipio,
                    "Sim" if download.xml else "Não",
                    "Sim" if download.pdf else "Não",
                    download.status,
                    f"{download.tempo:.2f}s",
                )
            )

    # ==========================================================

    def _append_log(self, event):

        level = str(getattr(event, "level", "INFO")).lower()
        message = str(getattr(event, "payload", event))
        handler = getattr(self.logs, level, self.logs.info)
        handler(message)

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
