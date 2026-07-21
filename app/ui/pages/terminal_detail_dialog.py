"""Dialog de detalhe AppSheet-like: campos principais + listas relacionadas."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.services.appsheet.appsheet_manifest import TableDefinition
from app.services.appsheet.checklists_operacionais import OPERATIONAL_CHECKLIST_TABLES
from app.services.appsheet.column_display import format_table_matrix
from app.services.appsheet.column_types import format_display_value
from app.services.appsheet.table_views import (
    TableReference,
    column_display_name,
    detail_columns_for,
    display_columns_for,
    is_hidden_column,
    is_id_column,
    is_show_section_column,
    references_for,
)
from app.ui.components.data_table import RECORD_ID_ROLE, DataTable
from app.ui.pages.appsheet_image_widgets import build_image_value_widget, is_image_column


class TerminalDetailDialog(QDialog):
    """Visualização de detalhe com referências clicáveis."""

    open_related = Signal(object, dict)  # TableReference, source_record
    edit_requested = Signal()
    add_invoice_requested = Signal()
    refresh_requested = Signal()
    add_photo_requested = Signal()
    delete_photo_requested = Signal(dict)
    export_checklist_pdf_requested = Signal()

    def __init__(
        self,
        table: TableDefinition,
        record: dict,
        *,
        related_loader=None,
        parent=None,
    ):
        super().__init__(parent)
        self.table = table
        self.record = dict(record)
        self.related_loader = related_loader
        self.setWindowTitle(f"Detalhe — {table.name}")
        self.resize(900, 700)
        self._build_ui()

    def _build_ui(self, layout: QVBoxLayout | None = None):
        if layout is None:
            layout = QVBoxLayout(self)

        title = QLabel(self._title_text())
        title.setStyleSheet("font-size: 16px; font-weight: 700; color: #1a2332;")
        layout.addWidget(title)

        tabs = QTabWidget()
        tabs.addTab(self._build_main_tab(), "Dados")
        for reference in references_for(self.table.name):
            tab = self._build_related_tab(reference)
            count = getattr(tab, "_related_count", 0)
            label = reference.label
            if count:
                label = f"{reference.label} ({count})"
            tabs.addTab(tab, label)
        layout.addWidget(tabs, 1)

        buttons = QDialogButtonBox()
        edit_btn = buttons.addButton("Editar", QDialogButtonBox.ActionRole)
        edit_btn.clicked.connect(self._on_edit)
        if (
            self.table.name == "Transportes"
            and str(self.record.get("TipoOperacao") or "").casefold() == "descarga"
        ):
            invoice_btn = buttons.addButton("Inserir NF-e", QDialogButtonBox.ActionRole)
            invoice_btn.clicked.connect(self.add_invoice_requested.emit)
        if self.table.name == "Transportes":
            refresh_btn = buttons.addButton("Atualizar transporte", QDialogButtonBox.ActionRole)
            refresh_btn.clicked.connect(self.refresh_requested.emit)
            photo_btn = buttons.addButton("Adicionar foto", QDialogButtonBox.ActionRole)
            photo_btn.clicked.connect(self.add_photo_requested.emit)
        if self.table.name == "Transportes" or self.table.name in OPERATIONAL_CHECKLIST_TABLES:
            pdf_btn = buttons.addButton("Exportar checklist PDF", QDialogButtonBox.ActionRole)
            pdf_btn.clicked.connect(self.export_checklist_pdf_requested.emit)
        close_btn = buttons.addButton(QDialogButtonBox.Close)
        close_btn.clicked.connect(self.reject)
        layout.addWidget(buttons)

    def refresh_data(self, record: dict | None = None):
        if record:
            self.record = dict(record)
        layout = self.layout()
        if layout is None:
            self._build_ui()
            return
        while layout.count():
            item = layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._build_ui(layout)

    def _title_text(self) -> str:
        for column in ("NumeroTransporte", "Nome Motorista", "Transporte", "NF", "Lotes", "Nome", "Status"):
            value = self.record.get(column)
            if value not in (None, ""):
                return f"{self.table.name}: {value}"
        return self.table.name

    def _build_main_tab(self) -> QWidget:
        host = QWidget()
        outer = QVBoxLayout(host)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        form_host = QWidget()
        form = QFormLayout(form_host)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)

        all_names = [column.name for column in self.table.columns]
        # Inclui chaves presentes só no registro (virtuais enriquecidos)
        for key in self.record.keys():
            if key not in all_names:
                all_names.append(key)

        preferred = detail_columns_for(self.table.name, all_names)
        if not preferred:
            preferred = display_columns_for(self.table.name, all_names)
        shown = set(preferred)
        ordered = list(preferred)
        for column in self.table.columns:
            if (
                column.name in shown
                or is_hidden_column(column.name, self.table.name)
                or _hide_detail_identifier(column.name)
            ):
                continue
            ordered.append(column.name)
            if len(ordered) >= 40:
                break

        for name in ordered:
            display = column_display_name(self.table.name, name)
            if _hide_detail_identifier(name):
                continue
            if is_show_section_column(self.table.name, name):
                section = QLabel(display)
                section.setStyleSheet(
                    "font-weight: 700; font-size: 13px; color: #1e293b; "
                    "padding: 10px 0 2px 0;"
                )
                form.addRow(section)
                continue

            value = self.record.get(f"__display__{name}", self.record.get(name, ""))
            column = self.table.column(name)
            type_info = column.resolved_type() if column is not None else None
            type_hint = f" [{type_info.appsheet_type.value}]" if type_info else ""
            if is_image_column(name, type_info):
                form.addRow(f"{display}{type_hint}", build_image_value_widget(value))
                continue
            text = format_display_value(value, type_info)
            label = QLabel(text)
            label.setTextInteractionFlags(Qt.TextSelectableByMouse)
            label.setWordWrap(True)
            form.addRow(f"{display}{type_hint}", label)

        scroll.setWidget(form_host)
        outer.addWidget(scroll)
        return host

    def _build_related_tab(self, reference: TableReference) -> QWidget:
        host = QWidget()
        layout = QVBoxLayout(host)
        info = QLabel("Registros vinculados ao item selecionado.")
        info.setStyleSheet("color: #5c6778; font-size: 12px;")
        layout.addWidget(info)

        table = DataTable()
        layout.addWidget(table, 1)

        rows: list[dict] = []
        if callable(self.related_loader):
            try:
                rows = list(self.related_loader(reference, self.record) or [])
            except Exception as exc:
                err = QLabel(f"Erro ao carregar referências: {exc}")
                err.setStyleSheet("color: #b91c1c;")
                layout.addWidget(err)
                host._related_count = 0
                return host

        host._related_count = len(rows)

        expected = 0
        if reference.related_list_column:
            raw = str(self.record.get(reference.related_list_column) or "")
            expected = len(
                [
                    part
                    for part in raw.replace(";", ",").split(",")
                    if part.strip().strip('"')
                ]
            )

        columns: list[str] = []
        if rows:
            sample = rows[0]
            preferred = display_columns_for(reference.target_table, list(sample.keys()))
            columns = preferred or [
                key
                for key in sample.keys()
                if not is_hidden_column(key) and key != "_RowNumber"
            ][:8]
        table.headers = columns
        table.setColumnCount(len(columns))
        table.setHorizontalHeaderLabels(columns)
        from app.services.appsheet.appsheet_manifest import get_manifest

        target_table = get_manifest().get_table(reference.target_table)
        display_rows, sort_rows, backgrounds = format_table_matrix(
            target_table,
            rows,
            columns,
        )
        record_ids = [
            row.get("FotoId")
            or row.get("_Id")
            or row.get("Row Id")
            or row.get("Chave")
            for row in rows
        ]
        table.set_data(
            display_rows,
            sort_rows=sort_rows,
            record_ids=record_ids,
            background_rows=backgrounds,
        )
        for column_index, column_name in enumerate(columns):
            column_def = target_table.column(column_name) if target_table else None
            type_info = column_def.resolved_type() if column_def else None
            if not is_image_column(column_name, type_info):
                continue
            for row_index, row in enumerate(rows):
                table.setCellWidget(
                    row_index,
                    column_index,
                    build_image_value_widget(
                        row.get(column_name), max_width=180, max_height=110
                    ),
                )
                table.setRowHeight(row_index, 124)

        if rows:
            count = QLabel(f"{len(rows)} registro(s) relacionado(s)")
            count.setStyleSheet("color: #5c6778;")
        elif expected:
            count = QLabel(
                f"0 no cache local, mas Related lista {expected} chave(s). "
                f"Sincronize a tabela “{reference.target_table}” no header."
            )
            count.setStyleSheet("color: #b45309;")
            count.setWordWrap(True)
        else:
            count = QLabel("0 registro(s) relacionado(s)")
            count.setStyleSheet("color: #5c6778;")
        layout.addWidget(count)

        actions = QHBoxLayout()
        open_btn = QPushButton("Abrir na grade filtrada")
        open_btn.clicked.connect(
            lambda checked=False, ref=reference: self._emit_open_related(ref)
        )
        actions.addWidget(open_btn)
        if reference.target_table == "Fotos Transporte" and rows:
            delete_btn = QPushButton("Excluir foto selecionada")
            delete_btn.clicked.connect(
                lambda checked=False, data=rows, widget=table: self._emit_delete_photo(
                    data, widget
                )
            )
            actions.addWidget(delete_btn)
        actions.addStretch()
        layout.addLayout(actions)
        return host

    def _emit_open_related(self, reference: TableReference):
        self.open_related.emit(reference, self.record)
        self.accept()

    def _on_edit(self):
        self.edit_requested.emit()
        self.accept()

    def _emit_delete_photo(self, rows: list[dict], table: DataTable):
        row_index = table.currentRow()
        item = table.item(row_index, 0) if row_index >= 0 else None
        selected_id = item.data(RECORD_ID_ROLE) if item is not None else None
        for row in rows:
            row_id = row.get("FotoId") or row.get("Row Id") or row.get("_Id")
            if selected_id not in (None, "") and str(row_id) == str(selected_id):
                self.delete_photo_requested.emit(row)
                return


def _hide_detail_identifier(column_name: str) -> bool:
    if column_name in {"Lotes", "NF"}:
        return False
    if column_name in {
        "Carregamento",
        "Transporte",
        "TransporteSaida",
        "TransporteEntrada",
        "Entrada de Lote",
        "NFEVigente",
        "NFE",
        "SapRef",
        "EndPatio",
    }:
        return True
    return is_id_column(column_name)
