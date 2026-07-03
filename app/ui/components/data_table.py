from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QTableWidget,
    QTableWidgetItem,
)


class DataTable(QTableWidget):
    """
    Tabela padrão da aplicação.

    Todas as tabelas do sistema deverão herdar
    deste componente.
    """

    def __init__(self, headers=None, parent=None):

        super().__init__(parent)

        self.headers = headers or []

        self._build()

    # ==========================================================
    # Interface
    # ==========================================================

    def _build(self):

        self.setColumnCount(len(self.headers))

        self.setHorizontalHeaderLabels(self.headers)

        self.horizontalHeader().setStretchLastSection(True)

        self.horizontalHeader().setSectionResizeMode(
            QHeaderView.Stretch
        )

        self.setAlternatingRowColors(True)

        self.setSelectionBehavior(
            QAbstractItemView.SelectRows
        )

        self.setSelectionMode(
            QAbstractItemView.SingleSelection
        )

        self.setEditTriggers(
            QAbstractItemView.NoEditTriggers
        )

        self.setSortingEnabled(True)

        self.setShowGrid(False)

        self.verticalHeader().setVisible(False)

    # ==========================================================
    # Inserir Linha
    # ==========================================================

    def add_row(self, values):

        row = self.rowCount()

        self.insertRow(row)

        for column, value in enumerate(values):

            item = QTableWidgetItem(str(value))

            item.setTextAlignment(
                Qt.AlignCenter
            )

            self.setItem(
                row,
                column,
                item,
            )

    # ==========================================================
    # Inserir várias linhas
    # ==========================================================

    def add_rows(self, rows):

        for row in rows:

            self.add_row(row)

    # ==========================================================
    # Limpar tabela
    # ==========================================================

    def clear_rows(self):

        self.setRowCount(0)

    # ==========================================================
    # Atualizar tabela
    # ==========================================================

    def set_data(self, rows):

        self.setSortingEnabled(False)

        self.clear_rows()

        self.add_rows(rows)

        self.setSortingEnabled(True)

    # ==========================================================
    # Linha selecionada
    # ==========================================================

    def selected_row(self):

        indexes = self.selectionModel().selectedRows()

        if not indexes:

            return None

        return indexes[0].row()

    # ==========================================================
    # Dados da linha
    # ==========================================================

    def row_values(self, row):

        values = []

        for column in range(self.columnCount()):

            item = self.item(row, column)

            values.append("" if item is None else item.text())

        return values

    # ==========================================================
    # Remover linha
    # ==========================================================

    def remove_selected(self):

        row = self.selected_row()

        if row is not None:

            self.removeRow(row)