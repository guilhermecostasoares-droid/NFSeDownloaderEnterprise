from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QTableWidget,
    QTableWidgetItem,
)

SORT_ROLE = Qt.ItemDataRole.UserRole.value
RECORD_ID_ROLE = SORT_ROLE + 1


class _SortableTableWidgetItem(QTableWidgetItem):
    def __lt__(self, other):
        if other is None:
            return True

        left = self.data(SORT_ROLE)
        right = other.data(SORT_ROLE)
        if left is None and right is None:
            return self.text().casefold() < other.text().casefold()
        if left is None:
            return True
        if right is None:
            return False
        try:
            return left < right
        except TypeError:
            return str(left).lower() < str(right).lower()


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

    def add_row(self, values, sort_values=None, record_id=None, backgrounds=None):

        row = self.rowCount()

        self.insertRow(row)

        for column, value in enumerate(values):

            item = _SortableTableWidgetItem(str(value))

            item.setTextAlignment(
                Qt.AlignCenter
            )

            sort_value = value
            if sort_values is not None and column < len(sort_values):
                sort_value = sort_values[column]
            item.setData(SORT_ROLE, sort_value)

            if backgrounds is not None and column < len(backgrounds) and backgrounds[column] is not None:
                color = backgrounds[column]
                if isinstance(color, QColor):
                    item.setBackground(QBrush(color))
                    # Contraste simples
                    item.setForeground(
                        QBrush(QColor("#18212F") if color.lightness() > 160 else QColor("#F7FAFC"))
                    )

            if column == 0 and record_id is not None:
                item.setData(RECORD_ID_ROLE, record_id)

            self.setItem(
                row,
                column,
                item,
            )

    # ==========================================================
    # Inserir várias linhas
    # ==========================================================

    def add_rows(self, rows, sort_rows=None, record_ids=None, background_rows=None):

        for index, row in enumerate(rows):
            sort_values = None
            record_id = None
            backgrounds = None
            if sort_rows is not None and index < len(sort_rows):
                sort_values = sort_rows[index]
            if record_ids is not None and index < len(record_ids):
                record_id = record_ids[index]
            if background_rows is not None and index < len(background_rows):
                backgrounds = background_rows[index]
            self.add_row(
                row,
                sort_values=sort_values,
                record_id=record_id,
                backgrounds=backgrounds,
            )

    # ==========================================================
    # Limpar tabela
    # ==========================================================

    def clear_rows(self):

        self.setRowCount(0)

    # ==========================================================
    # Atualizar tabela
    # ==========================================================

    def set_data(self, rows, sort_rows=None, record_ids=None, background_rows=None):

        self.setUpdatesEnabled(False)
        self.setSortingEnabled(False)
        try:
            self.clear_rows()

            self.setRowCount(len(rows or []))
            for row_index, row in enumerate(rows or []):
                sort_values = sort_rows[row_index] if sort_rows is not None and row_index < len(sort_rows) else None
                record_id = record_ids[row_index] if record_ids is not None and row_index < len(record_ids) else None
                backgrounds = (
                    background_rows[row_index]
                    if background_rows is not None and row_index < len(background_rows)
                    else None
                )
                for column, value in enumerate(row):
                    item = _SortableTableWidgetItem(str(value))
                    item.setTextAlignment(Qt.AlignCenter)
                    sort_value = value
                    if sort_values is not None and column < len(sort_values):
                        sort_value = sort_values[column]
                    item.setData(SORT_ROLE, sort_value)
                    if backgrounds is not None and column < len(backgrounds) and backgrounds[column] is not None:
                        color = backgrounds[column]
                        if isinstance(color, QColor):
                            item.setBackground(QBrush(color))
                            item.setForeground(
                                QBrush(QColor("#18212F") if color.lightness() > 160 else QColor("#F7FAFC"))
                            )
                    if column == 0 and record_id is not None:
                        item.setData(RECORD_ID_ROLE, record_id)
                    self.setItem(row_index, column, item)
        finally:
            self.setSortingEnabled(True)
            self.setUpdatesEnabled(True)

    # ==========================================================
    # Linha selecionada
    # ==========================================================

    def record_id_at_row(self, row):

        if row is None:
            return None

        item = self.item(row, 0)

        if item is None:
            return None

        record_id = item.data(RECORD_ID_ROLE)

        return record_id if record_id else None

    def sort_by_column(self, column, ascending=True):

        order = Qt.SortOrder.AscendingOrder if ascending else Qt.SortOrder.DescendingOrder
        self.sortItems(column, order)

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
