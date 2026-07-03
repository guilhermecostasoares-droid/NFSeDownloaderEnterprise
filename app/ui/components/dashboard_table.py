from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
)


class DashboardTable(QFrame):
    """
    Tabela corporativa reutilizável.

    Exemplo:

        table = DashboardTable("Últimos Downloads")

        table.add_row([
            "02/07/2026",
            "João Monlevade",
            "✔",
            "✔",
            "Concluído",
            "8 s",
        ])
    """

    def __init__(self, title="Tabela"):

        super().__init__()

        self.setObjectName("DashboardTable")

        layout = QVBoxLayout(self)

        layout.setContentsMargins(15, 15, 15, 15)

        layout.setSpacing(12)

        self.title = QLabel(title)

        self.title.setObjectName("DashboardTableTitle")

        layout.addWidget(self.title)

        self.table = QTableWidget()

        self.table.setAlternatingRowColors(True)

        self.table.setSelectionBehavior(
            QAbstractItemView.SelectRows
        )

        self.table.setSelectionMode(
            QAbstractItemView.SingleSelection
        )

        self.table.setEditTriggers(
            QAbstractItemView.NoEditTriggers
        )

        self.table.setSortingEnabled(False)

        self.table.verticalHeader().hide()

        self.table.setShowGrid(False)

        self.table.setWordWrap(False)

        self.table.setFocusPolicy(Qt.NoFocus)

        self.table.horizontalHeader().setStretchLastSection(True)

        self.table.horizontalHeader().setSectionResizeMode(
            QHeaderView.Stretch
        )

        layout.addWidget(self.table)

    # =======================================================

    def set_headers(self, headers):

        self.table.setColumnCount(len(headers))

        self.table.setHorizontalHeaderLabels(headers)

    # =======================================================

    def add_row(self, values):

        row = self.table.rowCount()

        self.table.insertRow(row)

        for col, value in enumerate(values):

            item = QTableWidgetItem(str(value))

            item.setTextAlignment(Qt.AlignCenter)

            self.table.setItem(row, col, item)

    # =======================================================

    def clear(self):

        self.table.setRowCount(0)

    # =======================================================

    def remove_row(self, row):

        if row < self.table.rowCount():

            self.table.removeRow(row)

    # =======================================================

    def row_count(self):

        return self.table.rowCount()

    # =======================================================

    def column_count(self):

        return self.table.columnCount()

    # =======================================================

    def set_title(self, title):

        self.title.setText(title)

    # =======================================================

    def resize_columns(self):

        self.table.resizeColumnsToContents()

    # =======================================================

    def load_data(self, rows):

        self.clear()

        for row in rows:

            self.add_row(row)