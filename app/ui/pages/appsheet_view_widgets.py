"""Widgets de conteudo das views operacionais do Expedire."""

from __future__ import annotations

from PySide6.QtCore import QSettings, Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.services.appsheet.column_display import format_table_matrix
from app.services.appsheet.grouping import (
    GroupGranularity,
    build_groups,
    is_date_like_column,
    pick_default_date_column,
    sort_rows,
)
from app.ui.components.advanced_filter_panel import (
    ADVANCED_FILTER_TABLES,
    AdvancedFilterPanel,
)
from app.ui.components.column_filter_bar import ColumnFilterBar
from app.ui.components.data_table import DataTable
from app.ui.components.view_filter_panels import create_filter_panel

MAX_RENDERED_TABLE_ROWS = 5000
MAX_RENDERED_GROUP_ITEMS = 500


def _row_key(row: dict) -> str:
    return str(
        row.get("_Id")
        or row.get("Row Id")
        or row.get("Row ID")
        or row.get("Chave")
        or row.get("Key")
        or id(row)
    )


def _format_weight_sum(rows: list[dict], column: str) -> str:
    total = 0.0
    for row in rows:
        value = str(row.get(column) or "").strip()
        if not value:
            continue
        normalized = value.replace(".", "").replace(",", ".")
        try:
            total += float(normalized)
        except ValueError:
            continue
    return f"{total:.3f}".rstrip("0").rstrip(".")


class AppSheetTableView(QWidget):
    """Tabela operacional com busca, filtros, ordenacao e agrupamento por data."""

    row_activated = Signal(dict)
    add_requested = Signal()
    inventory_action_requested = Signal(str)
    inventory_query_requested = Signal()
    load_more_requested = Signal()
    row_refresh_requested = Signal(str, dict)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows: list[dict] = []
        self._columns: list[str] = []
        self._all_columns: list[str] = []
        self._table_def = None
        self._action_table_name = ""
        self._action_label = ""
        self._visible: list[dict] = []
        self._record_by_id: dict[str, dict] = {}
        self._updating_controls = False
        self._inventory_mode = False
        self._advanced_filter_mode = False
        self._active_filter_table: str | None = None
        self._server_filtered = False
        self._has_more = False
        self._page_size = 0
        self._filter_panels: dict[str, AdvancedFilterPanel] = {}
        self._settings = QSettings("Expedire", "Enterprise")
        self._build()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 16)
        layout.setSpacing(10)

        toolbar = QHBoxLayout()
        self.title_label = QLabel("")
        self.title_label.setObjectName("AppSheetViewTitle")
        toolbar.addWidget(self.title_label, 1)

        self.inventory_buttons = []
        for label, action in (
            ("Entrada", "entry"),
            ("Saída", "exit"),
            ("Avaria", "anomaly"),
            ("Reclassificação", "reclass"),
            ("Movimentação", "movement"),
            ("Importar lotes SAP", "import_sap"),
        ):
            button = QPushButton(label)
            button.setObjectName("SecondaryButton")
            if action == "import_sap":
                button.setToolTip(
                    "Importa planilha Registros (exportacao SAPUI5) para Lotes Operacionais "
                    "e vincula Transportes do Lote pelo numero de transporte"
                )
            button.clicked.connect(
                lambda checked=False, name=action: self.inventory_action_requested.emit(name)
            )
            button.hide()
            toolbar.addWidget(button)
            self.inventory_buttons.append(button)

        self.columns_button = QPushButton("Colunas")
        self.columns_menu = QMenu(self.columns_button)
        self.columns_button.setMenu(self.columns_menu)
        toolbar.addWidget(self.columns_button)

        self.export_button = QPushButton("Exportar Excel")
        self.export_button.clicked.connect(self._export_dialog)
        toolbar.addWidget(self.export_button)
        self.export_pdf_button = QPushButton("Exportar PDF")
        self.export_pdf_button.clicked.connect(self._export_pdf_dialog)
        self.export_pdf_button.hide()
        toolbar.addWidget(self.export_pdf_button)
        self.add_button = QPushButton("+ Add")
        self.add_button.setObjectName("AppSheetPrimaryButton")
        self.add_button.clicked.connect(self.add_requested.emit)
        toolbar.addWidget(self.add_button)
        layout.addLayout(toolbar)

        search_row = QHBoxLayout()
        search_row.setSpacing(8)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filtrar...")
        self.search.textChanged.connect(self._apply_filter)
        search_row.addWidget(self.search, 1)
        self.filters_toggle = QPushButton("Filtros")
        self.filters_toggle.setCheckable(True)
        self.filters_toggle.setToolTip("Mostrar ou ocultar filtros avançados")
        self.filters_toggle.toggled.connect(self._on_filters_toggled)
        self.filters_toggle.hide()
        search_row.addWidget(self.filters_toggle)
        layout.addLayout(search_row)

        self.filter_bar = ColumnFilterBar()
        self.filter_bar.filters_changed.connect(self._apply_filter)
        layout.addWidget(self.filter_bar)

        for table_name in sorted(ADVANCED_FILTER_TABLES):
            panel = create_filter_panel(table_name, parent=self)
            if panel is None:
                continue
            panel.filters_changed.connect(self._on_advanced_filters_changed)
            panel.hide()
            layout.addWidget(panel)
            self._filter_panels[table_name] = panel
        # Compat: Estoque Atual continua acessivel como inventory_filters
        self.inventory_filters = self._filter_panels.get("Estoque Atual")

        controls = QHBoxLayout()
        controls.setSpacing(8)
        controls.addWidget(QLabel("Ordenar"))
        self.sort_column_combo = QComboBox()
        self.sort_column_combo.setMinimumWidth(180)
        self.sort_column_combo.currentIndexChanged.connect(self._on_sort_changed)
        controls.addWidget(self.sort_column_combo)
        self.sort_order_combo = QComboBox()
        self.sort_order_combo.addItem("Crescente", "asc")
        self.sort_order_combo.addItem("Decrescente", "desc")
        self.sort_order_combo.setCurrentIndex(1)
        self.sort_order_combo.currentIndexChanged.connect(self._on_sort_changed)
        controls.addWidget(self.sort_order_combo)

        controls.addSpacing(12)
        controls.addWidget(QLabel("Agrupar"))
        self.group_granularity_combo = QComboBox()
        self.group_granularity_combo.addItem("Nenhum", "none")
        self.group_granularity_combo.addItem("Dia", "day")
        self.group_granularity_combo.addItem("Mês", "month")
        self.group_granularity_combo.addItem("Ano", "year")
        self.group_granularity_combo.currentIndexChanged.connect(self._on_group_mode_changed)
        controls.addWidget(self.group_granularity_combo)
        self.group_column_combo = QComboBox()
        self.group_column_combo.setMinimumWidth(160)
        self.group_column_combo.currentIndexChanged.connect(self._on_group_mode_changed)
        controls.addWidget(self.group_column_combo)
        controls.addStretch()
        layout.addLayout(controls)

        self.content_stack = QStackedWidget()

        # Página 0: tabela plana
        flat = QWidget()
        flat_layout = QVBoxLayout(flat)
        flat_layout.setContentsMargins(0, 0, 0, 0)
        self.table = DataTable()
        header = self.table.horizontalHeader()
        header.setSortIndicatorShown(True)
        header.setSectionsClickable(True)
        header.sectionClicked.connect(self._on_header_clicked)
        self.table.doubleClicked.connect(self._emit_selected)
        flat_layout.addWidget(self.table)
        self.content_stack.addWidget(flat)

        # Página 1: agrupado (lista de grupos + tabela)
        grouped = QWidget()
        grouped_layout = QHBoxLayout(grouped)
        grouped_layout.setContentsMargins(0, 0, 0, 0)
        splitter = QSplitter(Qt.Horizontal)
        left = QFrame()
        left.setObjectName("AppSheetGroupPanel")
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        self.group_list = QListWidget()
        self.group_list.currentItemChanged.connect(self._on_group_selected)
        left_layout.addWidget(self.group_list)
        splitter.addWidget(left)

        right = QFrame()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(8, 0, 0, 0)
        self.group_items_header = QLabel("Itens")
        self.group_items_header.setObjectName("AppSheetSectionTitle")
        right_layout.addWidget(self.group_items_header)
        self.group_table = DataTable()
        group_header = self.group_table.horizontalHeader()
        group_header.setSortIndicatorShown(True)
        group_header.setSectionsClickable(True)
        self.group_table.doubleClicked.connect(self._emit_selected_grouped)
        right_layout.addWidget(self.group_table, 1)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        grouped_layout.addWidget(splitter)
        self.content_stack.addWidget(grouped)

        layout.addWidget(self.content_stack, 1)

        footer = QHBoxLayout()
        footer.setSpacing(8)
        self.count_label = QLabel("0 registro(s)")
        self.count_label.setObjectName("AppSheetMuted")
        footer.addWidget(self.count_label, 1)
        self.load_more_button = QPushButton("Carregar mais")
        self.load_more_button.setObjectName("SecondaryButton")
        self.load_more_button.setToolTip("Buscar a proxima pagina no Neon sem recarregar o filtro")
        self.load_more_button.clicked.connect(self.load_more_requested.emit)
        self.load_more_button.hide()
        footer.addWidget(self.load_more_button)
        layout.addLayout(footer)

    def set_title(self, title: str):
        self.title_label.setText(title)

    def set_inventory_mode(self, enabled: bool):
        """Acoes exclusivas do estoque (Entrada/Saida/PDF). Filtros: set_advanced_filter_table."""
        self._inventory_mode = bool(enabled)
        for button in self.inventory_buttons:
            button.setVisible(self._inventory_mode)
        self.export_pdf_button.setVisible(self._inventory_mode)
        self.add_button.setVisible(not self._inventory_mode)

    def set_advanced_filter_table(self, table_name: str | None):
        """Ativa o painel avancado (estilo Estoque) para a tabela informada."""
        table = str(table_name or "").strip()
        enabled = table in self._filter_panels
        self._advanced_filter_mode = enabled
        self._active_filter_table = table if enabled else None

        for panel in self._filter_panels.values():
            panel.hide()

        self.filters_toggle.setVisible(enabled)
        if not enabled:
            self.filters_toggle.blockSignals(True)
            self.filters_toggle.setChecked(False)
            self.filters_toggle.blockSignals(False)
            self.filters_toggle.setText("Filtros")
            return

        self.filter_bar.hide()
        panel = self._filter_panels[table]
        # Abre o painel automaticamente (mesmo fluxo do Estoque Atual).
        if not self.filters_toggle.isChecked():
            self.filters_toggle.blockSignals(True)
            self.filters_toggle.setChecked(True)
            self.filters_toggle.blockSignals(False)
            self.filters_toggle.setText("Ocultar filtros")
        panel.setVisible(True)

    def set_inventory_filter_options(self, options: dict | None):
        self.set_advanced_filter_options("Estoque Atual", options)

    def set_advanced_filter_options(self, table_name: str, options: dict | None):
        panel = self._filter_panels.get(str(table_name or "").strip())
        if panel is not None:
            panel.set_catalog_options(options)

    def active_filter_panel(self) -> AdvancedFilterPanel | None:
        if not self._active_filter_table:
            return None
        return self._filter_panels.get(self._active_filter_table)

    def set_refresh_action(self, table_name: str | None):
        table_name = str(table_name or "").strip()
        if table_name in {"Notas Fiscais Transporte"}:
            self._action_table_name = table_name
            self._action_label = "Atualizar NF"
        elif table_name in {"Lotes Operacionais"}:
            self._action_table_name = table_name
            self._action_label = "Atualizar lote"
        else:
            self._action_table_name = ""
            self._action_label = ""

    def set_rows(
        self,
        rows: list[dict],
        columns: list[str],
        table_def=None,
        filter_columns: list[str] | None = None,
        *,
        server_filtered: bool = False,
        has_more: bool = False,
        page_size: int | None = None,
    ):
        self._rows = list(rows or [])
        self._server_filtered = bool(server_filtered)
        self._has_more = bool(has_more)
        self._page_size = int(page_size or 0)
        requested = list(columns or [])
        available = list(requested)
        if self._rows:
            for name in self._rows[0].keys():
                if not str(name).startswith("_") and name not in available:
                    available.append(name)
        self._all_columns = available
        stored = self._settings.value(self._columns_settings_key(), [])
        if isinstance(stored, str):
            stored = [stored]
        selected = [name for name in list(stored or []) if name in available]
        self._columns = selected or requested or available[:10]
        self._table_def = table_def
        if self._advanced_filter_mode:
            self.filter_bar.hide()
            # Opcoes de cadastro vem via set_advanced_filter_options.
            # Nao sobrescrever com linhas vazias da consulta atual.
        else:
            self.filter_bar.set_columns(list(filter_columns or []))
            self.filter_bar.populate_values(self._rows)
        self._rebuild_sort_and_group_combos()
        self._rebuild_columns_menu()
        self._apply_filter()
        self._update_load_more_button()

    def set_pagination(self, *, has_more: bool, page_size: int | None = None):
        self._has_more = bool(has_more)
        if page_size is not None:
            self._page_size = int(page_size)
        self._update_load_more_button()

    def _update_load_more_button(self):
        button = getattr(self, "load_more_button", None)
        if button is None:
            return
        visible = bool(getattr(self, "_has_more", False) and self._rows)
        button.setVisible(visible)
        if visible and getattr(self, "_page_size", 0):
            button.setText(f"Carregar mais (+{self._page_size})")
        else:
            button.setText("Carregar mais")

    def selected_record(self) -> dict | None:
        row_index = self.table.selected_row()
        record_id = self.table.record_id_at_row(row_index)
        if record_id is not None:
            record = self._record_by_id.get(str(record_id))
            if record is not None:
                return record
        if row_index is not None and 0 <= row_index < len(self._visible):
            return self._visible[row_index]
        return None

    def _columns_settings_key(self) -> str:
        title = self.title_label.text().strip() or "table"
        return f"tables/{title}/visible_columns"

    def _rebuild_columns_menu(self):
        self.columns_menu.clear()
        for column in self._all_columns:
            action = QAction(column, self.columns_menu)
            action.setCheckable(True)
            action.setChecked(column in self._columns)
            action.toggled.connect(
                lambda checked, name=column: self._toggle_column(name, checked)
            )
            self.columns_menu.addAction(action)

    def _toggle_column(self, column: str, visible: bool):
        if visible and column not in self._columns:
            ordered = [name for name in self._all_columns if name in self._columns or name == column]
            self._columns = ordered
        elif not visible and column in self._columns and len(self._columns) > 1:
            self._columns.remove(column)
        self._settings.setValue(self._columns_settings_key(), self._columns)
        self._rebuild_sort_and_group_combos()
        self._apply_filter()

    def _export_dialog(self):
        path, _selected_filter = QFileDialog.getSaveFileName(
            self,
            "Exportar estoque filtrado",
            "estoque_filtrado.xlsx",
            "Planilha Excel (*.xlsx)",
        )
        if not path:
            return
        if not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        self.export_to_excel(path)

    def export_to_excel(self, path: str) -> int:
        from openpyxl import Workbook

        rows = self._filtered_rows()
        sort_column, ascending = self._current_sort()
        rows = sort_rows(rows, sort_column, table_def=self._table_def, ascending=ascending)
        workbook = Workbook()
        sheet = workbook.active
        sheet.title = "Estoque filtrado"
        columns = self._report_columns()
        sheet.append(columns)
        for row in rows:
            sheet.append([row.get(column, "") for column in columns])
        sheet.freeze_panes = "A2"
        sheet.auto_filter.ref = sheet.dimensions
        for cells in sheet.columns:
            width = min(42, max(10, max(len(str(cell.value or "")) for cell in cells) + 2))
            sheet.column_dimensions[cells[0].column_letter].width = width
        workbook.save(path)
        return len(rows)

    def _export_pdf_dialog(self):
        path, _selected_filter = QFileDialog.getSaveFileName(
            self,
            "Exportar relatório de estoque",
            "relatorio_estoque.pdf",
            "PDF (*.pdf)",
        )
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        count = self.export_to_pdf(path)
        QMessageBox.information(self, "Estoque", f"PDF gerado com {count} lote(s).")

    def export_to_pdf(self, path: str) -> int:
        from app.services.simple_pdf_service import SimplePdfDocument

        rows = self._filtered_rows()
        sort_column, ascending = self._current_sort()
        rows = sort_rows(rows, sort_column, table_def=self._table_def, ascending=ascending)
        columns = self._report_columns()
        doc = SimplePdfDocument("Relatorio de estoque", pagesize=(842, 595))
        doc.heading("Relatorio de estoque")
        doc.key_values(
            [
                ("Lotes", len(rows)),
                ("Peso recebido", _format_weight_sum(rows, "Peso Recebido")),
                ("Peso atual", _format_weight_sum(rows, "Peso Atual")),
                ("Peso expedido", _format_weight_sum(rows, "Peso Expedido")),
            ]
        )
        doc.section("Lotes filtrados")
        doc.table(columns, [[row.get(column, "") for column in columns] for row in rows], limit=len(rows))
        doc.save(path)
        return len(rows)

    def _report_columns(self) -> list[str]:
        if self._inventory_mode:
            preferred = [
                "Lote",
                "NF",
                "Nome Cliente",
                "Produto",
                "Material",
                "Tipo Estoque",
                "Peso Recebido",
                "Peso Atual",
                "Peso Expedido",
                "Status Operacional",
                "Status Fiscal",
                "Localizacao Atual",
                "Carregamento",
                "Transporte Entrada",
                "Transporte Saida",
                "Data Recebimento",
                "Data Expedicao",
                "Ultimo Evento",
                "SapRef",
            ]
            return [column for column in preferred if column in self._all_columns] + [
                column
                for column in self._all_columns
                if column not in preferred and not str(column).startswith("_")
            ]
        return list(self._columns)

    def _rebuild_sort_and_group_combos(self):
        self._updating_controls = True
        columns = self._columns
        if not columns and self._rows:
            columns = [k for k in self._rows[0].keys() if k != "_RowNumber"][:12]
            self._columns = columns

        default_date = pick_default_date_column(columns, self._table_def)

        self.sort_column_combo.clear()
        # Datas primeiro
        ordered = []
        for name in columns:
            type_info = None
            if self._table_def is not None:
                col = self._table_def.column(name)
                type_info = col.resolved_type() if col is not None else None
            if is_date_like_column(name, type_info):
                ordered.append(name)
        for name in columns:
            if name not in ordered:
                ordered.append(name)
        for name in ordered:
            self.sort_column_combo.addItem(name, name)
        if default_date:
            idx = self.sort_column_combo.findData(default_date)
            if idx >= 0:
                self.sort_column_combo.setCurrentIndex(idx)
        self.sort_order_combo.setCurrentIndex(1)  # desc

        self.group_column_combo.clear()
        date_cols = [
            name
            for name in columns
            if is_date_like_column(
                name,
                self._table_def.column(name).resolved_type()
                if self._table_def and self._table_def.column(name)
                else None,
            )
        ]
        for name in date_cols or columns[:8]:
            self.group_column_combo.addItem(name, name)
        if default_date:
            idx = self.group_column_combo.findData(default_date)
            if idx >= 0:
                self.group_column_combo.setCurrentIndex(idx)
        self._updating_controls = False

    def _filtered_rows(self) -> list[dict]:
        # Resultado ja veio filtrado do Neon: nao reaplica o painel (evita mismatch).
        if self._server_filtered:
            rows = list(self._rows)
            # Rede de seguranca: se o painel ainda tem filtros ativos e o
            # servidor devolveu a base quase inteira (predicados perdidos),
            # reaplica na UI sobre as linhas de exibicao.
            panel = self.active_filter_panel()
            if panel is not None:
                filters = panel.selected_filters()
                if panel._has_active_filters(filters):
                    rows = panel.apply_to_rows(rows)
        else:
            panel = self.active_filter_panel()
            if panel is not None:
                rows = panel.apply_to_rows(self._rows)
            else:
                rows = self.filter_bar.apply_to_rows(self._rows)
        needle = self.search.text().strip().lower()
        if needle:
            rows = [
                row
                for row in rows
                if needle
                in " ".join(str(v).lower() for v in row.values() if v not in (None, ""))
            ]
        return rows

    def _on_filters_toggled(self, checked: bool):
        panel = self.active_filter_panel()
        if panel is not None:
            panel.setVisible(bool(checked))
        self.filters_toggle.setText("Ocultar filtros" if checked else "Filtros")

    def _on_advanced_filters_changed(self):
        """Aplicar filtros dispara consulta (mesma dinamica do estoque)."""
        if self._advanced_filter_mode:
            self.inventory_query_requested.emit()
            return
        self._apply_filter()

    def _current_sort(self) -> tuple[str | None, bool]:
        column = self.sort_column_combo.currentData()
        ascending = self.sort_order_combo.currentData() != "desc"
        return column, ascending

    def _current_granularity(self) -> GroupGranularity:
        return self.group_granularity_combo.currentData() or "none"

    def _apply_filter(self):
        if self._updating_controls:
            return
        granularity = self._current_granularity()
        if granularity == "none":
            self.content_stack.setCurrentIndex(0)
            self._render_flat_table()
        else:
            self.content_stack.setCurrentIndex(1)
            self._render_grouped()

    def _on_sort_changed(self, *_args):
        if self._updating_controls:
            return
        self._apply_filter()

    def _on_group_mode_changed(self, *_args):
        if self._updating_controls:
            return
        self._apply_filter()

    def _render_flat_table(self):
        rows = self._filtered_rows()
        sort_column, ascending = self._current_sort()
        rows = sort_rows(
            rows,
            sort_column,
            table_def=self._table_def,
            ascending=ascending,
        )
        columns = self._columns
        if not columns and rows:
            columns = [k for k in rows[0].keys() if k != "_RowNumber"][:10]
        rendered_rows = rows[:MAX_RENDERED_TABLE_ROWS]
        self._fill_table(self.table, rendered_rows, columns)
        if sort_column and sort_column in columns:
            col_index = columns.index(sort_column)
            order = Qt.AscendingOrder if ascending else Qt.DescendingOrder
            self.table.horizontalHeader().setSortIndicator(col_index, order)
        suffix = (
            f" · exibindo {len(rendered_rows)}"
            if len(rendered_rows) < len(rows)
            else ""
        )
        summary = f"{len(rows)} registro(s){suffix}"
        if getattr(self, "_has_more", False):
            summary += " · ha mais no Neon"
        if self._inventory_mode:
            summary += f" · Peso atual: {_format_weight_sum(rows, 'Peso Atual')} kg"
        self.count_label.setText(summary)

    def _render_grouped(self):
        rows = self._filtered_rows()
        sort_column, ascending = self._current_sort()
        rows = sort_rows(
            rows,
            sort_column,
            table_def=self._table_def,
            ascending=ascending,
        )
        group_column = self.group_column_combo.currentData() or sort_column
        granularity = self._current_granularity()
        groups = build_groups(rows, group_column or "", granularity)
        self._grouped_pairs = groups
        self._filtered_for_groups = rows

        self.group_list.clear()
        all_item = QListWidgetItem(f"Tudo  [{len(rows)}]")
        all_item.setData(Qt.UserRole, "__all__")
        self.group_list.addItem(all_item)
        for label, group_rows in groups:
            item = QListWidgetItem(f"{label}  [{len(group_rows)}]")
            item.setData(Qt.UserRole, label)
            self.group_list.addItem(item)
        self.group_list.setCurrentRow(0)
        summary = f"{len(rows)} registro(s) · {len(groups)} grupo(s)"
        if self._inventory_mode:
            summary += f" · Peso atual: {_format_weight_sum(rows, 'Peso Atual')} kg"
        self.count_label.setText(summary)

    def _on_group_selected(self, current: QListWidgetItem | None, _previous=None):
        if current is None:
            return
        key = current.data(Qt.UserRole)
        if key == "__all__":
            rows = getattr(self, "_filtered_for_groups", [])
            self.group_items_header.setText("Todos")
        else:
            rows = []
            for label, group_rows in getattr(self, "_grouped_pairs", []):
                if label == key:
                    rows = group_rows
                    break
            self.group_items_header.setText(str(key))
        rendered_rows = rows[:MAX_RENDERED_TABLE_ROWS]
        self._fill_table(self.group_table, rendered_rows, self._columns)
        if len(rendered_rows) < len(rows):
            self.group_items_header.setText(
                f"{self.group_items_header.text()} · exibindo {len(rendered_rows)} de {len(rows)}"
            )

    def _fill_table(self, table: DataTable, rows: list[dict], columns: list[str]):
        columns = list(columns or [])
        if not columns and rows:
            columns = [k for k in rows[0].keys() if k != "_RowNumber"][:10]
        display_columns = list(columns)
        action_column = bool(self._action_table_name and self._action_label)
        if action_column:
            display_columns.append(self._action_label)
        table.headers = display_columns
        table.setColumnCount(len(display_columns))
        table.setHorizontalHeaderLabels(display_columns)
        display, sort_matrix, backgrounds = format_table_matrix(
            self._table_def,
            rows,
            columns,
        )
        if action_column:
            display = [list(row) + [""] for row in display]
            sort_matrix = [list(row) + [""] for row in sort_matrix]
            backgrounds = [list(row) + [None] for row in backgrounds]
        ids = [_row_key(row) for row in rows]
        self._visible = rows
        self._record_by_id = {_row_key(row): row for row in rows}
        table.set_data(
            display,
            sort_rows=sort_matrix,
            record_ids=ids,
            background_rows=backgrounds,
        )
        if action_column:
            self._install_refresh_buttons(table, rows, len(display_columns) - 1)
        header = table.horizontalHeader()
        for column in range(max(0, table.columnCount() - 1)):
            header.setSectionResizeMode(column, QHeaderView.ResizeToContents)
        if table.columnCount():
            header.setSectionResizeMode(table.columnCount() - 1, QHeaderView.Stretch)

    def _install_refresh_buttons(
        self,
        table: DataTable,
        rows: list[dict],
        column_index: int,
    ) -> None:
        for row_index, row in enumerate(rows):
            button = QPushButton("Atualizar")
            button.setObjectName("SecondaryButton")
            if self._action_table_name == "Notas Fiscais Transporte":
                button.setToolTip("Atualiza esta NF usando SAP/Fiori e XML quando houver chave.")
            else:
                button.setToolTip("Atualiza este lote consultando as bases e o SAP/Fiori.")
            button.clicked.connect(
                lambda _checked=False, data=dict(row): self.row_refresh_requested.emit(
                    self._action_table_name,
                    data,
                )
            )
            table.setCellWidget(row_index, column_index, button)

    def _on_header_clicked(self, section: int):
        if section < 0 or section >= len(self._columns):
            return
        column_name = self._columns[section]
        self._updating_controls = True
        idx = self.sort_column_combo.findData(column_name)
        if idx >= 0:
            same = self.sort_column_combo.currentData() == column_name
            self.sort_column_combo.setCurrentIndex(idx)
            if same:
                # Alterna direção
                self.sort_order_combo.setCurrentIndex(
                    0 if self.sort_order_combo.currentData() == "desc" else 1
                )
        self._updating_controls = False
        self._apply_filter()

    def _emit_selected(self, *_args):
        row_index = self.table.selected_row()
        record_id = self.table.record_id_at_row(row_index)
        record = self._record_by_id.get(str(record_id)) if record_id is not None else None
        if record is None:
            visible = getattr(self, "_visible", [])
            if row_index is not None and row_index < len(visible):
                record = visible[row_index]
        if record:
            self.row_activated.emit(record)

    def _emit_selected_grouped(self, *_args):
        row_index = self.group_table.selected_row()
        record_id = self.group_table.record_id_at_row(row_index)
        record = self._record_by_id.get(str(record_id)) if record_id is not None else None
        if record is None:
            visible = getattr(self, "_visible", [])
            if row_index is not None and row_index < len(visible):
                record = visible[row_index]
        if record:
            self.row_activated.emit(record)


class AppSheetGroupedListView(QWidget):
    """Lista agrupada: grupos à esquerda, itens à direita (Ano/Mês/Dia)."""

    row_activated = Signal(dict)
    add_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows: list[dict] = []
        self._group_column = ""
        self._title_column = ""
        self._table_def = None
        self._groups: dict[str, list[dict]] = {}
        self._updating = False
        self._build()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 16)
        layout.setSpacing(10)

        toolbar = QHBoxLayout()
        self.title_label = QLabel("")
        self.title_label.setObjectName("AppSheetViewTitle")
        toolbar.addWidget(self.title_label, 1)
        self.add_button = QPushButton("+ Add")
        self.add_button.setObjectName("AppSheetPrimaryButton")
        self.add_button.clicked.connect(self.add_requested.emit)
        toolbar.addWidget(self.add_button)
        layout.addLayout(toolbar)

        self.filter_bar = ColumnFilterBar()
        self.filter_bar.filters_changed.connect(self._rebuild_groups)
        layout.addWidget(self.filter_bar)

        controls = QHBoxLayout()
        controls.setSpacing(8)
        controls.addWidget(QLabel("Agrupar"))
        self.group_granularity_combo = QComboBox()
        self.group_granularity_combo.addItem("Dia", "day")
        self.group_granularity_combo.addItem("Mês", "month")
        self.group_granularity_combo.addItem("Ano", "year")
        self.group_granularity_combo.addItem("Valor bruto", "raw")
        self.group_granularity_combo.setCurrentIndex(0)
        self.group_granularity_combo.currentIndexChanged.connect(self._rebuild_groups)
        controls.addWidget(self.group_granularity_combo)

        controls.addWidget(QLabel("Ordenar itens"))
        self.sort_order_combo = QComboBox()
        self.sort_order_combo.addItem("Mais recentes", "desc")
        self.sort_order_combo.addItem("Mais antigos", "asc")
        self.sort_order_combo.currentIndexChanged.connect(self._rebuild_groups)
        controls.addWidget(self.sort_order_combo)
        controls.addStretch()
        layout.addLayout(controls)

        splitter = QSplitter(Qt.Horizontal)
        left = QFrame()
        left.setObjectName("AppSheetGroupPanel")
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)
        self.group_list = QListWidget()
        self.group_list.currentItemChanged.connect(self._on_group_changed)
        left_layout.addWidget(self.group_list)
        splitter.addWidget(left)

        right = QFrame()
        right_layout = QVBoxLayout(right)
        right_layout.setContentsMargins(8, 0, 0, 0)
        self.items_header = QLabel("Itens")
        self.items_header.setObjectName("AppSheetSectionTitle")
        right_layout.addWidget(self.items_header)
        self.item_list = QListWidget()
        self.item_list.itemDoubleClicked.connect(self._on_item_activated)
        right_layout.addWidget(self.item_list, 1)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 3)
        layout.addWidget(splitter, 1)

        self.count_label = QLabel("0 registro(s)")
        self.count_label.setObjectName("AppSheetMuted")
        layout.addWidget(self.count_label)

    def set_title(self, title: str):
        self.title_label.setText(title)

    def set_rows(
        self,
        rows: list[dict],
        *,
        group_column: str,
        title_column: str,
        filter_columns: list[str] | None = None,
        table_def=None,
    ):
        self._rows = list(rows or [])
        self._group_column = group_column
        self._title_column = title_column
        self._table_def = table_def
        self.filter_bar.set_columns(list(filter_columns or []))
        self.filter_bar.populate_values(self._rows)
        self._rebuild_groups()

    def _rebuild_groups(self):
        filtered = self.filter_bar.apply_to_rows(self._rows)
        ascending = self.sort_order_combo.currentData() == "asc"
        filtered = sort_rows(
            filtered,
            self._group_column,
            table_def=self._table_def,
            ascending=ascending,
        )
        granularity: GroupGranularity = self.group_granularity_combo.currentData() or "day"
        pairs = build_groups(filtered, self._group_column, granularity)
        self._groups = {label: group_rows for label, group_rows in pairs}
        self._filtered_rows = filtered
        self._group_order = [label for label, _ in pairs]

        self.group_list.clear()
        all_item = QListWidgetItem(f"Tudo  [{len(filtered)}]")
        all_item.setData(Qt.UserRole, "__all__")
        self.group_list.addItem(all_item)
        for label in self._group_order:
            item = QListWidgetItem(f"{label}  [{len(self._groups[label])}]")
            item.setData(Qt.UserRole, label)
            self.group_list.addItem(item)
        self.group_list.setCurrentRow(0)
        self.count_label.setText(
            f"{len(filtered)} registro(s) · {len(self._group_order)} grupo(s)"
        )

    def _on_group_changed(self, current: QListWidgetItem | None, _previous=None):
        if current is None:
            return
        key = current.data(Qt.UserRole)
        if key == "__all__":
            rows = getattr(self, "_filtered_rows", self._rows)
            self.items_header.setText("Todos")
        else:
            rows = self._groups.get(key, [])
            self.items_header.setText(str(key))
        self.item_list.clear()
        rendered_rows = rows[:MAX_RENDERED_GROUP_ITEMS]
        for row in rendered_rows:
            title = str(
                row.get(self._title_column)
                or row.get("Nome Motorista")
                or row.get("Nome")
                or row.get("Transporte")
                or row.get("Programação")
                or "(registro)"
            )
            extra = str(
                row.get("Cliente")
                or row.get("Status")
                or row.get("Status do transporte")
                or ""
            ).strip()
            when = str(row.get(self._group_column) or "").strip()
            parts = [title]
            if when:
                parts.append(when)
            if extra:
                parts.append(extra)
            item = QListWidgetItem(" — ".join(parts))
            item.setData(Qt.UserRole, row)
            self.item_list.addItem(item)
        if len(rendered_rows) < len(rows):
            item = QListWidgetItem(f"Exibindo {len(rendered_rows)} de {len(rows)} registros. Use filtros para refinar.")
            item.setFlags(item.flags() & ~Qt.ItemIsSelectable)
            self.item_list.addItem(item)

    def _on_item_activated(self, item: QListWidgetItem):
        row = item.data(Qt.UserRole)
        if isinstance(row, dict):
            self.row_activated.emit(row)


class AppSheetGalleryView(QWidget):
    """Galeria de cards (Cadastros / Bases de Dados)."""

    card_activated = Signal(str, str)  # table_name, label
    add_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._build()

    def _build(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 12, 16, 16)
        layout.setSpacing(12)

        toolbar = QHBoxLayout()
        self.title_label = QLabel("")
        self.title_label.setObjectName("AppSheetViewTitle")
        toolbar.addWidget(self.title_label, 1)
        self.add_button = QPushButton("+ Add")
        self.add_button.setObjectName("AppSheetPrimaryButton")
        self.add_button.clicked.connect(self.add_requested.emit)
        toolbar.addWidget(self.add_button)
        layout.addLayout(toolbar)

        self.grid_host = QWidget()
        self.grid = QGridLayout(self.grid_host)
        self.grid.setSpacing(16)
        layout.addWidget(self.grid_host, 1)
        layout.addStretch()

    def set_title(self, title: str):
        self.title_label.setText(title)

    def set_cards(self, cards: list[tuple[str, str, str]]):
        while self.grid.count():
            item = self.grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        for index, (label, table_name, icon) in enumerate(cards):
            card = QPushButton(f"{icon}\n\n{label}")
            card.setObjectName("AppSheetGalleryCard")
            card.setMinimumSize(180, 160)
            card.clicked.connect(
                lambda checked=False, t=table_name, card_label=label: self.card_activated.emit(t, card_label)
            )
            self.grid.addWidget(card, index // 3, index % 3)


class AppSheetPlaceholderView(QWidget):
    def __init__(self, title: str = "", parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        self.title_label = QLabel(title or "View em construção")
        self.title_label.setObjectName("AppSheetViewTitle")
        hint = QLabel("Esta view do Expedire sera refinada na proxima iteracao.")
        hint.setObjectName("AppSheetMuted")
        layout.addWidget(self.title_label)
        layout.addWidget(hint)
        layout.addStretch()

    def set_title(self, title: str):
        self.title_label.setText(title)
