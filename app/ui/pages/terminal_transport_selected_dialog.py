"""Dashboard AppSheet: Carregamento / Descarga Selecionado."""

from __future__ import annotations

from PySide6.QtCore import QSettings, Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.services.appsheet.appsheet_manifest import TableDefinition, get_manifest
from app.services.appsheet.column_display import format_table_matrix
from app.services.appsheet.table_views import (
    TableReference,
    display_columns_for,
    is_hidden_column,
    references_for,
)
from app.ui.components.data_table import DataTable
from app.ui.pages.appsheet_image_widgets import build_image_value_widget, is_image_column

# Painéis principais (label, tabela, row, col, rowspan, colspan)
# Descarga espelha AppSheet: NFs em cima; Lotes (Entrada) + Romaneio (Base de Lotes) embaixo.
SELECTED_LAYOUT: dict[str, tuple[tuple[str, str, int, int, int, int], ...]] = {
    "Agendamentos": (
        ("Notas Fiscais", "Entradas", 0, 0, 1, 2),
        ("Lotes", "Entrada de lotes", 1, 0, 1, 1),
        ("Coleta", "Coleta Saída", 1, 1, 1, 1),
        ("CheckList Carregamento", "CheckList Carregamento", 2, 0, 1, 1),
        ("Registros Fotográficos", "Registros Fotográficos Carregamentos", 2, 1, 1, 1),
    ),
    "Descarga": (
        ("Notas Fiscais", "Entradas", 0, 0, 1, 2),
        ("Lotes", "Entrada de lotes", 1, 0, 1, 1),
        ("Romaneio", "Base de Lotes", 1, 1, 1, 1),
        ("CheckList", "CheckList descarga", 2, 0, 1, 1),
        ("XML Notas Fiscais", "XML Notas Fiscais", 2, 1, 1, 1),
    ),
}

TRANSPORTES_LAYOUT = {
    "descarga": (
        ("Notas fiscais", "Notas Fiscais Transporte", 0, 0, 1, 2),
        ("Lotes SAP", "Base de Lotes", 1, 0, 1, 1),
        ("Lotes coletados", "Coletas", 1, 1, 1, 1),
        ("Registros fotográficos", "Fotos Transporte", 2, 0, 1, 2),
    ),
    "carregamento": (
        ("Notas fiscais", "Notas Fiscais Transporte", 0, 0, 1, 2),
        ("Lotes definidos", "Base de Lotes", 1, 0, 1, 1),
        ("Lotes coletados", "Coletas", 1, 1, 1, 1),
        ("Registros fotográficos", "Fotos Transporte", 2, 0, 1, 2),
    ),
}

PANEL_COLUMNS: dict[str, tuple[str, ...]] = {
    "Notas Fiscais Transporte": (
        "Numero",
        "Serie",
        "DataEmissao",
        "EmitenteNome",
        "DestinatarioNome",
        "ValorTotal",
        "PesoBruto",
        "Volumes",
        "Status",
    ),
    "Coletas": (
        "TipoEvento",
        "Lote",
        "Peso",
        "DataHora",
        "EnderecoOrigem",
        "EnderecoDestino",
        "OperadorId",
        "Status",
    ),
    "Entradas": (
        "NF",
        "Data Recepção",
        "Nome Cliente",
        "Status NF",
        "Peso Nf-e",
        "Peso Lotes Coletados",
        "Volumes",
        "Código",
    ),
    "Entrada de lotes": (
        "Lotes",
        "Localizacao",
        "NF",
        "Produto",
        "Material",
        "PesoLote",
        "Status",
        "Situacao",
    ),
    "Base de Lotes": (
        "Lote",
        "Data NF",
        "Número NF",
        "Material",
        "Desc.Material",
        "Peso Corrigido",
        "Transporte",
        "Placa Veículo",
        "Tipo NF",
        "Bloqueado",
        "Cliente",
    ),
    "Coleta Saída": (
        "Lotes",
        "PesoLote",
        "Leitura",
        "TipoEvento",
        "Status",
    ),
    "CheckList Carregamento": (
        "Status",
        "Operador",
        "Data",
    ),
    "CheckList descarga": (
        "Status",
        "Operador",
        "Data",
    ),
    "Registros Fotográficos Carregamentos": (
        "Imagem",
        "Foto",
        "Tipo",
        "Data",
    ),
    "Fotos Transporte": (
        "Imagem",
        "Tipo",
        "Descricao",
        "DataHora",
        "UsuarioId",
    ),
    "XML Notas Fiscais": (
        "NF",
        "Transporte",
        "Status",
        "Arquivo",
        "Row Id",
    ),
}


class TerminalTransportSelectedDialog(QDialog):
    """Tela 'Carregamento/Descarga Selecionado' com grades relacionadas."""

    edit_requested = Signal()
    open_details_requested = Signal()
    row_activated = Signal(str, dict)  # target_table, row
    add_invoice_requested = Signal()
    refresh_requested = Signal()
    sap_action_requested = Signal(str)
    delete_transport_requested = Signal()
    add_photo_requested = Signal()
    delete_photo_requested = Signal(dict)
    export_checklist_pdf_requested = Signal()
    refresh_invoice_requested = Signal(str, dict)
    refresh_lot_requested = Signal(str, dict)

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
        self._panel_rows: dict[str, list[dict]] = {}
        self._settings = QSettings("ExpedireEnterprise", "TerminalTransportSelectedDialog")
        operation = str(record.get("TipoOperacao") or "").strip().casefold()
        title = (
            "Carregamento Selecionado"
            if table.name == "Agendamentos" or operation == "carregamento"
            else "Descarga Selecionada"
            if table.name == "Descarga" or operation == "descarga"
            else f"{table.name} — Selecionado"
        )
        self.setWindowTitle(title)
        self.resize(1280, 860)
        self.setObjectName("TransportSelectedDialog")
        self._build_ui()

    def _layout_defs(self) -> tuple[tuple[str, str, int, int, int, int], ...]:
        if self.table.name == "Transportes":
            operation = str(self.record.get("TipoOperacao") or "").strip().casefold()
            return TRANSPORTES_LAYOUT.get(operation, TRANSPORTES_LAYOUT["descarga"])
        configured = SELECTED_LAYOUT.get(self.table.name)
        if configured:
            return configured
        refs = [ref for ref in references_for(self.table.name) if ref.reverse][:4]
        result = []
        for index, ref in enumerate(refs):
            result.append((ref.label, ref.target_table, index // 2, index % 2, 1, 1))
        return tuple(result)

    def _build_ui(self, layout: QVBoxLayout | None = None):
        if layout is None:
            layout = QVBoxLayout(self)
            layout.setContentsMargins(16, 16, 16, 16)
            layout.setSpacing(12)

        layout.addWidget(self._build_header())
        layout.addWidget(self._build_actions())

        panels_host = QWidget()
        panels = QGridLayout(panels_host)
        panels.setContentsMargins(0, 0, 0, 0)
        panels.setHorizontalSpacing(12)
        panels.setVerticalSpacing(12)

        for label, target_table, row, col, rowspan, colspan in self._layout_defs():
            panel = self._build_panel(label, target_table)
            panels.addWidget(panel, row, col, rowspan, colspan)

        panels.setColumnStretch(0, 1)
        panels.setColumnStretch(1, 1)
        panels.setRowStretch(0, 2)
        panels.setRowStretch(1, 3)
        panels.setRowStretch(2, 2)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        scroll.setWidget(panels_host)
        layout.addWidget(scroll, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def refresh_data(self, record: dict | None = None):
        if record:
            self.record = dict(record)
        self._panel_rows.clear()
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

    def _build_header(self) -> QWidget:
        host = QFrame()
        host.setObjectName("TransportSelectedHeader")
        layout = QVBoxLayout(host)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(4)

        transport = str(
            self.record.get("NumeroTransporte")
            or self.record.get("Transporte")
            or self.record.get("Nome Motorista")
            or self.table.name
        )
        title = QLabel(transport)
        title.setObjectName("TransportSelectedTitle")
        title.setStyleSheet("font-size: 18px; font-weight: 700;")
        layout.addWidget(title)

        bits = []
        for column, prefix in (
            ("TipoOperacao", ""),
            ("DataPrevista", "Data: "),
            ("MotoristaId", "Motorista: "),
            ("Status", ""),
            ("Status do transporte", ""),
            ("Nome Motorista", "Motorista: "),
            ("Transportadora", ""),
            ("Clientes", "Cliente: "),
            ("Cliente", "Cliente: "),
            ("Destino", "Destino: "),
            ("CampoLivre2", ""),
            ("CampoLivre3", ""),
            ("Data prevista", "Data: "),
            ("Data/Hora", "Data: "),
        ):
            value = str(
                self.record.get(f"__display__{column}", self.record.get(column)) or ""
            ).strip()
            if value and value not in bits:
                bits.append(f"{prefix}{value}" if prefix else value)
        subtitle = QLabel(" · ".join(bits[:6]) if bits else self.table.name)
        subtitle.setObjectName("TransportSelectedSubtitle")
        subtitle.setStyleSheet("color: #5c6778;")
        subtitle.setWordWrap(True)
        layout.addWidget(subtitle)
        return host

    def _build_actions(self) -> QWidget:
        host = QFrame()
        host.setObjectName("TransportSelectedActions")
        layout = QHBoxLayout(host)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)

        details = QPushButton("Dados do transporte")
        details.setObjectName("AppSheetPrimaryButton")
        details.clicked.connect(self.open_details_requested.emit)
        layout.addWidget(details)

        edit = QPushButton("Editar")
        edit.clicked.connect(self.edit_requested.emit)
        layout.addWidget(edit)

        refresh = QPushButton("Atualizar transporte")
        refresh.setToolTip("Atualiza somente notas, lotes, coletas e fotos deste transporte")
        refresh.clicked.connect(self.refresh_requested.emit)
        layout.addWidget(refresh)

        export_pdf = QPushButton("Exportar checklist PDF")
        export_pdf.setToolTip("Gera o checklist final da operacao para arquivamento")
        export_pdf.clicked.connect(self.export_checklist_pdf_requested.emit)
        layout.addWidget(export_pdf)

        delete_transport = QPushButton("Excluir transporte")
        delete_transport.setToolTip("Exclui este transporte da agenda")
        delete_transport.clicked.connect(self.delete_transport_requested.emit)
        layout.addWidget(delete_transport)

        if (
            self.table.name == "Transportes"
            and str(self.record.get("TipoOperacao") or "").casefold() == "descarga"
        ):
            sap_actions = QPushButton("Acoes SAP")
            sap_actions.setToolTip("Consultar ou registrar recebimento no SAP/Fiori")
            sap_menu = QMenu(sap_actions)
            consult_action = sap_menu.addAction("Consulta SAP")
            receipt_action = sap_menu.addAction("Recebimento SAP")
            consult_action.triggered.connect(lambda: self.sap_action_requested.emit("consult"))
            receipt_action.triggered.connect(lambda: self.sap_action_requested.emit("receipt"))
            sap_actions.setMenu(sap_menu)
            layout.addWidget(sap_actions)

            invoice = QPushButton("Inserir NF-e")
            invoice.clicked.connect(self.add_invoice_requested.emit)
            layout.addWidget(invoice)

        for label, target, *_rest in self._layout_defs():
            count = len(self._load_related(target))
            chip = QLabel(f"{label}: {count}")
            chip.setAlignment(Qt.AlignCenter)
            chip.setStyleSheet(
                "background:#e8f5e9; color:#1b5e20; border-radius:10px; "
                "padding:6px 12px; font-weight:600;"
            )
            layout.addWidget(chip)

        layout.addStretch()
        return host

    def _build_panel(self, label: str, target_table: str) -> QWidget:
        frame = QFrame()
        frame.setObjectName("TransportSelectedPanel")
        frame.setStyleSheet(
            "#TransportSelectedPanel {"
            " background:white; border:1px solid #E5E5E5; border-radius:12px;"
            "}"
        )
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)

        rows = self._load_related(target_table)
        title_row = QHBoxLayout()
        title = QLabel(f"{label} ({len(rows)})")
        title.setStyleSheet("font-weight: 700; font-size: 13px;")
        title_row.addWidget(title)
        title_row.addStretch()
        columns_button = QPushButton("Colunas")
        columns_menu = QMenu(columns_button)
        columns_button.setMenu(columns_menu)
        title_row.addWidget(columns_button)
        if target_table == "Fotos Transporte":
            add_photo = QPushButton("Adicionar foto")
            add_photo.clicked.connect(self.add_photo_requested.emit)
            title_row.addWidget(add_photo)
        layout.addLayout(title_row)

        table = DataTable()
        columns = self._columns_for(target_table, rows)
        action_column = self._action_column_for(target_table)
        display_columns = list(columns)
        if action_column:
            display_columns.append(action_column)
        self._build_columns_menu(columns_menu, target_table, rows)
        table.headers = display_columns
        table.setColumnCount(len(display_columns))
        table.setHorizontalHeaderLabels(display_columns)

        target_def = get_manifest().get_table(target_table)
        display_rows, sort_rows, backgrounds = format_table_matrix(
            target_def,
            rows,
            columns,
        )
        if action_column:
            display_rows = [list(row) + [""] for row in display_rows]
            sort_rows = [list(row) + [""] for row in sort_rows]
            backgrounds = [list(row) + [None] for row in backgrounds]
        record_ids = [
            row.get("FotoId")
            or row.get("_Id")
            or row.get("Row Id")
            or row.get("Chave")
            or row.get("Lotes")
            or row.get("Lote")
            for row in rows
        ]
        table.set_data(
            display_rows,
            sort_rows=sort_rows,
            record_ids=record_ids,
            background_rows=backgrounds,
        )
        if action_column:
            self._install_action_buttons(table, target_table, rows, len(display_columns) - 1)
        for column_index, column_name in enumerate(columns):
            column_def = target_def.column(column_name) if target_def else None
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
        table.doubleClicked.connect(
            lambda *_a, t=target_table, rows=rows, tbl=table: self._emit_row(t, rows, tbl)
        )
        layout.addWidget(table, 1)

        if target_table == "Fotos Transporte" and rows:
            delete_photo = QPushButton("Excluir foto selecionada")
            delete_photo.clicked.connect(
                lambda _checked=False, data=rows, tbl=table: self._emit_delete_photo(data, tbl)
            )
            layout.addWidget(delete_photo)

        if not rows:
            empty = QLabel(
                f"Nenhum registro em “{target_table}” no cache local.\n"
                "Use Atualizar transporte para consultar somente este agendamento."
            )
            empty.setStyleSheet("color:#b45309;")
            empty.setWordWrap(True)
            layout.addWidget(empty)
        return frame

    @staticmethod
    def _action_column_for(target_table: str) -> str:
        if target_table in {"Notas Fiscais Transporte", "Entradas"}:
            return "Atualizar NF"
        if target_table in {"Base de Lotes", "Entrada de lotes"}:
            return "Atualizar lote"
        return ""

    def _install_action_buttons(
        self,
        table: DataTable,
        target_table: str,
        rows: list[dict],
        column_index: int,
    ) -> None:
        for row_index, row in enumerate(rows):
            button = QPushButton("Atualizar")
            button.setObjectName("SecondaryButton")
            if target_table in {"Notas Fiscais Transporte", "Entradas"}:
                button.setToolTip("Atualiza esta NF pelo SAP e, quando houver chave, pelo XML.")
                button.clicked.connect(
                    lambda _checked=False, t=target_table, data=dict(row): (
                        self.refresh_invoice_requested.emit(t, data)
                    )
                )
            else:
                button.setToolTip("Atualiza este lote consultando somente este lote no SAP.")
                button.clicked.connect(
                    lambda _checked=False, t=target_table, data=dict(row): (
                        self.refresh_lot_requested.emit(t, data)
                    )
                )
            table.setCellWidget(row_index, column_index, button)

    def _columns_for(self, target_table: str, rows: list[dict]) -> list[str]:
        available = self._available_columns(target_table, rows)
        stored = self._settings.value(self._columns_settings_key(target_table), [])
        if isinstance(stored, str):
            stored = [stored]
        selected = [name for name in list(stored or []) if name in available]
        if selected:
            return selected

        preferred = PANEL_COLUMNS.get(target_table, ())
        columns = [name for name in preferred if name in available]
        if columns:
            return columns[:9]
        fallback = display_columns_for(target_table, available)
        if fallback:
            return fallback[:9]
        return available[:9]

    def _available_columns(self, target_table: str, rows: list[dict]) -> list[str]:
        table = get_manifest().get_table(target_table)
        available = [column.name for column in table.columns] if table else []
        for row in rows:
            for key in row:
                if key not in available and not str(key).startswith("__"):
                    available.append(key)
        return [
            key
            for key in available
            if not is_hidden_column(key, target_table) and key != "_RowNumber"
        ]

    def _build_columns_menu(self, menu: QMenu, target_table: str, rows: list[dict]):
        menu.clear()
        available = self._available_columns(target_table, rows)
        selected = set(self._columns_for(target_table, rows))
        for column in available:
            action = QAction(column, menu)
            action.setCheckable(True)
            action.setChecked(column in selected)
            action.toggled.connect(
                lambda checked, name=column, table=target_table: self._toggle_column(
                    table,
                    name,
                    checked,
                )
            )
            menu.addAction(action)

    def _toggle_column(self, target_table: str, column: str, visible: bool):
        rows = self._load_related(target_table)
        available = self._available_columns(target_table, rows)
        current = self._columns_for(target_table, rows)
        if visible and column not in current:
            current = [name for name in available if name in current or name == column]
        elif not visible and column in current and len(current) > 1:
            current.remove(column)
        self._settings.setValue(self._columns_settings_key(target_table), current)
        self.refresh_data()

    @staticmethod
    def _columns_settings_key(target_table: str) -> str:
        return f"selected_transport/{target_table}/visible_columns"

    def _reference_for(self, target_table: str) -> TableReference | None:
        for reference in references_for(self.table.name):
            if reference.target_table == target_table and reference.reverse:
                return reference
        return None

    def _load_related(self, target_table: str) -> list[dict]:
        if target_table in self._panel_rows:
            return self._panel_rows[target_table]
        reference = self._reference_for(target_table)
        if reference is None or not callable(self.related_loader):
            self._panel_rows[target_table] = []
            return []
        try:
            rows = list(self.related_loader(reference, self.record) or [])
        except Exception:
            rows = []
        self._panel_rows[target_table] = rows
        return rows

    def _emit_row(self, target_table: str, rows: list[dict], table: DataTable):
        selected = self._selected_related_row(rows, table)
        if selected is None:
            return
        self.row_activated.emit(target_table, selected)

    def _emit_delete_photo(self, rows: list[dict], table: DataTable):
        selected = self._selected_related_row(rows, table)
        if selected is None:
            return
        self.delete_photo_requested.emit(selected)

    @staticmethod
    def _selected_related_row(rows: list[dict], table: DataTable) -> dict | None:
        index = table.selected_row()
        selected_id = table.record_id_at_row(index)
        if selected_id in (None, ""):
            return None
        for row in rows:
            row_id = (
                row.get("FotoId")
                or row.get("_Id")
                or row.get("Row Id")
                or row.get("Chave")
                or row.get("Lotes")
                or row.get("Lote")
            )
            if str(row_id) == str(selected_id):
                return row
        return None
