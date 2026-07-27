"""Dialogo de montagem de transporte de carregamento a partir de uma programacao."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import QDate, QSettings, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QCompleter,
    QDateEdit,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QMessageBox,
    QPushButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from app.ui.components.data_table import DataTable

LOT_COLUMN_DEFS: tuple[tuple[str, str], ...] = (
    ("lote", "Lote"),
    ("nf", "NF"),
    ("material", "Material"),
    ("descricao", "Descricao"),
    ("peso", "Peso"),
    ("localizacao", "Localizacao"),
    ("status_op", "Status op."),
    ("status_fiscal", "Status fiscal"),
    ("recebimento", "Recebimento"),
)

DEFAULT_LOT_COLUMNS = (
    "lote",
    "nf",
    "material",
    "descricao",
    "peso",
    "localizacao",
    "status_op",
    "status_fiscal",
    "recebimento",
)


class LoadingAllocationDialog(QDialog):
    def __init__(self, controller, programacao: dict, parent=None, *, transport: dict | None = None):
        super().__init__(parent)
        self.controller = controller
        self.programacao = dict(programacao or {})
        self.transport: dict | None = dict(transport) if transport else None
        self.available_lots: list[dict] = []
        self.inserted_lots: list[dict] = []
        self._all_lots: list[dict] = []
        self._available_by_key: dict[str, dict] = {}
        self._inserted_by_key: dict[str, dict] = {}
        self.tracking: dict = {}
        self._completion_prompted: set[str] = set()
        self._updating_filter_controls = False
        self._settings = QSettings("Expedire", "LoadingAllocation")
        self._available_columns = list(self._load_columns("available"))
        self._inserted_columns = list(self._load_columns("inserted"))
        self.setWindowTitle("Montagem de carga")
        self.setWindowFlags(
            Qt.Dialog
            | Qt.WindowTitleHint
            | Qt.WindowSystemMenuHint
            | Qt.WindowMinMaxButtonsHint
            | Qt.WindowCloseButtonHint
        )
        self.resize(1380, 820)
        self._build_ui()
        if self.transport:
            self.setWindowTitle("Alterar carga")
            self.transport_number.setText(
                str(
                    self.transport.get("NumeroTransporte")
                    or self.transport.get("TransporteId")
                    or ""
                )
            )
            self.create_transport_button.setEnabled(False)
            self.transport_number.setReadOnly(True)
        else:
            self.setWindowTitle("Montar nova carga")
        self._load_lots()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        header = QLabel(self._title_text())
        header.setObjectName("AppSheetViewTitle")
        layout.addWidget(header)

        transport_row = QHBoxLayout()
        self.transport_number = QLineEdit()
        self.transport_number.setPlaceholderText("Numero do transporte ou vazio para gerar")
        self.create_transport_button = QPushButton("Criar transporte")
        self.create_transport_button.setObjectName("AppSheetPrimaryButton")
        self.create_transport_button.clicked.connect(self._create_transport)
        transport_row.addWidget(QLabel("Transporte"))
        transport_row.addWidget(self.transport_number, 1)
        transport_row.addWidget(self.create_transport_button)
        layout.addLayout(transport_row)

        planning_filters = QHBoxLayout()
        self.client_filter = QComboBox()
        self.client_filter.setEditable(True)
        self.client_filter.setInsertPolicy(QComboBox.NoInsert)
        self.client_filter.setDuplicatesEnabled(False)
        self.client_filter.currentTextChanged.connect(self._reload_lot_filter)
        planning_filters.addWidget(QLabel("Cliente"))
        planning_filters.addWidget(self.client_filter, 1)

        self.materials_filter = QComboBox()
        self.materials_filter.setMinimumWidth(280)
        self.materials_filter.currentIndexChanged.connect(self._reload_lot_filter)
        planning_filters.addWidget(QLabel("Material"))
        planning_filters.addWidget(self.materials_filter, 2)

        self.toggle_filters_button = QPushButton("Filtros")
        self.toggle_filters_button.setCheckable(True)
        self.toggle_filters_button.setChecked(False)
        self.toggle_filters_button.toggled.connect(self._toggle_status_filters)
        planning_filters.addWidget(self.toggle_filters_button)
        layout.addLayout(planning_filters)

        self.filters_widget = QWidget()
        filters = QHBoxLayout(self.filters_widget)
        filters.setContentsMargins(0, 0, 0, 0)
        self.operational_filter = QComboBox()
        self.fiscal_filter = QComboBox()
        self.operational_filter.addItem("(todos)")
        self.fiscal_filter.addItem("(todos)")
        self.operational_filter.currentTextChanged.connect(self._apply_filters)
        self.fiscal_filter.currentTextChanged.connect(self._apply_filters)
        filters.addWidget(QLabel("Status operacional"))
        filters.addWidget(self.operational_filter)
        filters.addWidget(QLabel("Status fiscal"))
        filters.addWidget(self.fiscal_filter)
        self.refresh_button = QPushButton("Atualizar lotes")
        self.refresh_button.clicked.connect(self._load_lots)
        filters.addWidget(self.refresh_button)
        filters.addStretch()
        self.filters_widget.setVisible(False)
        layout.addWidget(self.filters_widget)

        splitter = QSplitter(Qt.Horizontal)
        splitter.addWidget(
            self._build_lot_panel(
                title="Lotes disponiveis",
                table_attr="available_table",
                summary_attr="available_summary",
                columns_attr="_available_columns",
                sort_column_attr="available_sort_column",
                sort_order_attr="available_sort_order",
                columns_button_attr="available_columns_button",
                columns_menu_attr="available_columns_menu",
                settings_prefix="available",
                multi_select=True,
            )
        )
        splitter.addWidget(
            self._build_lot_panel(
                title="Lotes inseridos na carga",
                table_attr="inserted_table",
                summary_attr="inserted_summary",
                columns_attr="_inserted_columns",
                sort_column_attr="inserted_sort_column",
                sort_order_attr="inserted_sort_order",
                columns_button_attr="inserted_columns_button",
                columns_menu_attr="inserted_columns_menu",
                settings_prefix="inserted",
                multi_select=True,
            )
        )
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 1)
        layout.addWidget(splitter, 1)

        footer = QHBoxLayout()
        self.summary_label = QLabel("0 lotes selecionados | 0 kg")
        footer.addWidget(self.summary_label, 1)
        self.allocate_button = QPushButton("Inserir lotes no carregamento")
        self.allocate_button.setObjectName("AppSheetPrimaryButton")
        self.allocate_button.clicked.connect(self._allocate_selected)
        footer.addWidget(self.allocate_button)
        self.remove_button = QPushButton("Retirar lotes da carga")
        self.remove_button.clicked.connect(self._remove_selected_inserted)
        footer.addWidget(self.remove_button)
        layout.addLayout(footer)

        self.tracking_label = QLabel("Acompanhamento nao carregado.")
        self.tracking_label.setWordWrap(True)
        self.tracking_label.setObjectName("AppSheetMutedText")
        layout.addWidget(self.tracking_label)

        actions = QHBoxLayout()
        actions.addStretch()
        self.release_button = QPushButton("Disponibilizar para agendamento")
        self.release_button.clicked.connect(self._release_transport)
        close_button = QPushButton("Fechar")
        close_button.clicked.connect(self.accept)
        actions.addWidget(self.release_button)
        actions.addWidget(close_button)
        layout.addLayout(actions)

    def _toggle_status_filters(self, checked: bool):
        self.filters_widget.setVisible(bool(checked))
        self.toggle_filters_button.setText("Ocultar filtros" if checked else "Filtros")

    def _build_lot_panel(
        self,
        *,
        title: str,
        table_attr: str,
        summary_attr: str,
        columns_attr: str,
        sort_column_attr: str,
        sort_order_attr: str,
        columns_button_attr: str,
        columns_menu_attr: str,
        settings_prefix: str,
        multi_select: bool,
    ) -> QWidget:
        panel = QWidget()
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)

        header = QHBoxLayout()
        title_label = QLabel(title)
        title_label.setObjectName("AppSheetSectionTitle")
        header.addWidget(title_label, 1)

        columns_button = QPushButton("Colunas")
        columns_menu = QMenu(columns_button)
        columns_button.setMenu(columns_menu)
        header.addWidget(columns_button)
        setattr(self, columns_button_attr, columns_button)
        setattr(self, columns_menu_attr, columns_menu)
        layout.addLayout(header)

        controls = QHBoxLayout()
        controls.addWidget(QLabel("Ordenar"))
        sort_column = QComboBox()
        sort_column.setMinimumWidth(140)
        sort_order = QComboBox()
        sort_order.addItem("Crescente", "asc")
        sort_order.addItem("Decrescente", "desc")
        sort_column.currentIndexChanged.connect(
            lambda _index, prefix=settings_prefix: self._on_sort_changed(prefix)
        )
        sort_order.currentIndexChanged.connect(
            lambda _index, prefix=settings_prefix: self._on_sort_changed(prefix)
        )
        controls.addWidget(sort_column)
        controls.addWidget(sort_order)
        controls.addStretch()
        layout.addLayout(controls)
        setattr(self, sort_column_attr, sort_column)
        setattr(self, sort_order_attr, sort_order)

        table = DataTable([label for _key, label in LOT_COLUMN_DEFS])
        table.setSelectionMode(
            QAbstractItemView.MultiSelection if multi_select else QAbstractItemView.SingleSelection
        )
        if multi_select:
            table.itemSelectionChanged.connect(self._update_selection_summary)
        layout.addWidget(table, 1)
        setattr(self, table_attr, table)

        summary = QLabel("0 lotes | 0 kg")
        layout.addWidget(summary)
        setattr(self, summary_attr, summary)

        self._rebuild_columns_menu(settings_prefix)
        self._rebuild_sort_combo(settings_prefix)
        return panel

    def _title_text(self) -> str:
        clients = self.controller._programacao_client_values(self.programacao)
        client = ", ".join(clients) if clients else (
            self.programacao.get("Nome Cliente")
            or self.programacao.get("Cliente")
            or "Programacao"
        )
        key = self.programacao.get("Chave") or self.programacao.get("_Id") or ""
        return f"Montagem de carga - {client} {key}".strip()

    def _load_lots(self):
        try:
            self._refresh_tracking()
            self._all_lots = self.controller.available_lots_for_programacao(
                self.programacao,
                cliente="",
                materials=[],
            )
            self._populate_planning_options()
            self._reload_lot_filter()
            self._reload_inserted_lots()
        except Exception as error:  # noqa: BLE001 - apresentado ao usuario
            QMessageBox.critical(self, "Montagem de carga", str(error))
            self.available_lots = []
            self.inserted_lots = []
            self._all_lots = []
            self._render_available_table([])
            self._render_inserted_table([])

    def _refresh_tracking(self, tracking: dict | None = None):
        if tracking is None:
            try:
                tracking = self.controller.refresh_programacao_tracking(self.programacao)
            except Exception:  # noqa: BLE001 - acompanhamento nao deve impedir filtro de lotes
                tracking = {}
        self.tracking = tracking or {}
        if self.tracking.get("programacao"):
            self.programacao.update(self.tracking["programacao"])
        self._update_tracking_label()

    def _update_tracking_label(self):
        if not self.tracking:
            self.tracking_label.setText("Acompanhamento sem dados para esta programacao.")
            return
        requested = self.controller._format_number(self.tracking.get("requested_weight") or 0)
        separated = self.controller._format_number(self.tracking.get("separated_weight") or 0)
        shipped = self.controller._format_number(self.tracking.get("shipped_weight") or 0)
        status = str(
            (self.tracking.get("programacao") or {}).get("Status Execução")
            or (self.tracking.get("programacao") or {}).get("Situação")
            or ""
        ).strip()
        material_parts = []
        for item in self.tracking.get("materials") or []:
            material = str(item.get("material") or "").strip() or "Material"
            material_parts.append(
                f"{material} ({item.get('status') or '-'}): "
                f"{self.controller._format_number(item.get('requested') or 0)}/"
                f"{self.controller._format_number(item.get('separated') or 0)}/"
                f"{self.controller._format_number(item.get('shipped') or 0)} kg"
            )
        prefix = f"Status: {status} | " if status else ""
        materials = " | ".join(material_parts)
        suffix = f" — {materials}" if materials else ""
        self.tracking_label.setText(
            f"{prefix}Solicitado: {requested} kg | "
            f"Separado: {separated} kg | Expedido: {shipped} kg{suffix}"
        )

    def _reload_lot_filter(self):
        if self._updating_filter_controls:
            return
        self.available_lots = self.controller.available_lots_for_programacao(
            self.programacao,
            cliente=self._selected_client(),
            materials=self._selected_materials(),
        )
        self._populate_filter_options()
        self._apply_filters()

    def _reload_inserted_lots(self):
        try:
            self.inserted_lots = self.controller.allocated_lots_for_transport(self.transport)
        except Exception:  # noqa: BLE001
            self.inserted_lots = []
        self._render_inserted_table(self.inserted_lots)

    def _populate_planning_options(self):
        current_client = self._selected_client()
        program_clients = self.controller._programacao_client_values(self.programacao)
        if current_client == "" and len(program_clients) == 1:
            current_client = program_clients[0]
        current_material = self._selected_material_code()
        program_material_rows = self.controller._programacao_materials(self.programacao)
        program_materials = {
            str(row.get("Material") or "").strip()
            for row in program_material_rows
            if str(row.get("Material") or "").strip()
        }

        clients = sorted(
            {
                *program_clients,
                *(
                    str(
                        lot.get("Cliente")
                        or lot.get("ClienteNF")
                        or lot.get("NomeCliente")
                        or lot.get("Nome Cliente")
                        or lot.get("Destinatario")
                        or ""
                    ).strip()
                    for lot in self._all_lots
                    if str(
                        lot.get("Cliente")
                        or lot.get("ClienteNF")
                        or lot.get("NomeCliente")
                        or lot.get("Nome Cliente")
                        or lot.get("Destinatario")
                        or ""
                    ).strip()
                ),
            }
        )
        if current_client and current_client not in clients:
            clients.insert(0, current_client)

        material_descriptions = self._material_descriptions(program_material_rows)
        material_options = sorted(self._material_codes_from_lots() | program_materials)

        self._updating_filter_controls = True
        try:
            self.client_filter.clear()
            self.client_filter.addItem("(todos)")
            self.client_filter.addItems(clients)
            self.client_filter.setCurrentText(current_client or "(todos)")
            self._refresh_client_filter_completer()

            self.materials_filter.clear()
            self.materials_filter.addItem("(todos)", "")
            for material in material_options:
                self.materials_filter.addItem(
                    self._material_label(material, material_descriptions.get(material, "")),
                    material,
                )
            if current_material:
                index = self.materials_filter.findData(current_material)
                if index >= 0:
                    self.materials_filter.setCurrentIndex(index)
            else:
                self.materials_filter.setCurrentIndex(0)
        finally:
            self._updating_filter_controls = False

    def _refresh_client_filter_completer(self):
        labels = [
            self.client_filter.itemText(index)
            for index in range(self.client_filter.count())
            if self.client_filter.itemText(index)
        ]
        completer = QCompleter(labels, self.client_filter)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        completer.setFilterMode(Qt.MatchContains)
        completer.setCompletionMode(QCompleter.PopupCompletion)
        self.client_filter.setCompleter(completer)

    def _material_codes_from_lots(self) -> set[str]:
        return {
            material
            for material in (
                str(
                    lot.get("CodMaterial")
                    or lot.get("Material")
                    or lot.get("Produto")
                    or ""
                ).strip()
                for lot in self._all_lots
            )
            if material
        }

    def _material_descriptions(self, program_material_rows: list[dict]) -> dict[str, str]:
        descriptions: dict[str, str] = {}
        for row in program_material_rows:
            material = str(row.get("Material") or "").strip()
            description = self.controller._first_value(
                row,
                "Descrição",
                "Descricao",
                "Info1",
            )
            if material and description:
                descriptions[material] = description
        for lot in self._all_lots:
            material = str(
                lot.get("CodMaterial")
                or lot.get("Material")
                or lot.get("Produto")
                or ""
            ).strip()
            description = self.controller._first_value(
                lot, "Descricao Material", "Descricao", "Descrição"
            )
            if material and description and material not in descriptions:
                descriptions[material] = description
        return descriptions

    @staticmethod
    def _material_label(material: str, description: str = "") -> str:
        code = str(material or "").strip()
        text = str(description or "").strip()
        return f"{code} — {text}" if text else code

    def _selected_client(self) -> str:
        text = str(self.client_filter.currentText() or "").strip()
        return "" if text == "(todos)" else text

    def _selected_material_code(self) -> str:
        return str(self.materials_filter.currentData() or "").strip()

    def _selected_materials(self) -> list[str] | None:
        selected = self._selected_material_code()
        if selected:
            return [selected]
        program_materials = [
            str(row.get("Material") or "").strip()
            for row in self.controller._programacao_materials(self.programacao)
            if str(row.get("Material") or "").strip()
        ]
        return program_materials or None

    def _populate_filter_options(self):
        current_op = self.operational_filter.currentText()
        current_fiscal = self.fiscal_filter.currentText()
        source_lots = self._all_lots or self.available_lots
        ops = sorted(
            {
                self.controller._lot_operational_status(row)
                for row in source_lots
                if self.controller._lot_operational_status(row)
            }
        )
        fiscals = sorted(
            {
                self.controller._lot_fiscal_status(row)
                for row in source_lots
                if self.controller._lot_fiscal_status(row)
            }
        )
        self.operational_filter.blockSignals(True)
        self.fiscal_filter.blockSignals(True)
        self.operational_filter.clear()
        self.fiscal_filter.clear()
        self.operational_filter.addItems(["(todos)", *ops])
        self.fiscal_filter.addItems(["(todos)", *fiscals])
        if current_op in ops or current_op == "(todos)":
            self.operational_filter.setCurrentText(current_op or "(todos)")
        if current_fiscal in fiscals or current_fiscal == "(todos)":
            self.fiscal_filter.setCurrentText(current_fiscal or "(todos)")
        self.operational_filter.blockSignals(False)
        self.fiscal_filter.blockSignals(False)

    def _apply_filters(self):
        op = self.operational_filter.currentText()
        fiscal = self.fiscal_filter.currentText()
        filtered = []
        for lot in self.available_lots:
            if op != "(todos)" and self.controller._lot_operational_status(lot) != op:
                continue
            if fiscal != "(todos)" and self.controller._lot_fiscal_status(lot) != fiscal:
                continue
            filtered.append(lot)
        self._render_available_table(filtered)

    def _lot_display_map(self, lot: dict) -> dict[str, object]:
        peso = self.controller._first_value(
            lot, "Peso Atual", "PesoLote", "Peso", "PesoAtual"
        )
        return {
            "lote": self.controller._first_value(lot, "Lotes", "Lote"),
            "nf": self.controller._first_value(lot, "NF", "NFEVigente", "NFAtual"),
            "material": self.controller._first_value(
                lot, "CodMaterial", "Material", "Produto"
            ),
            "descricao": self.controller._first_value(
                lot, "Descricao Material", "DescricaoMaterial", "Descricao", "Descrição"
            ),
            "peso": peso,
            "localizacao": self.controller._lot_location(lot),
            "status_op": self.controller._lot_operational_status(lot),
            "status_fiscal": self.controller._lot_fiscal_status(lot),
            "recebimento": self.controller._first_value(
                lot,
                "Data Recebimento",
                "Data Evento",
                "DataDeRecebimento",
                "DataRecebimento",
            ),
            "_peso_sort": self.controller._to_float(peso),
        }

    def _render_lot_table(
        self,
        *,
        table: DataTable,
        lots: list[dict],
        record_map: dict[str, dict],
        columns: list[str],
        sort_column_combo: QComboBox,
        sort_order_combo: QComboBox,
        summary_label: QLabel,
    ):
        record_map.clear()
        visible_keys = [key for key in columns if key in dict(LOT_COLUMN_DEFS)]
        if not visible_keys:
            visible_keys = list(DEFAULT_LOT_COLUMNS)
        headers = [dict(LOT_COLUMN_DEFS)[key] for key in visible_keys]
        table.setColumnCount(len(headers))
        table.setHorizontalHeaderLabels(headers)

        sort_key = str(sort_column_combo.currentData() or visible_keys[0])
        ascending = sort_order_combo.currentData() != "desc"
        decorated = []
        for lot in lots:
            display = self._lot_display_map(lot)
            key = self.controller._lot_key(lot) or str(display.get("lote") or id(lot))
            record_map[key] = lot
            sort_value = display.get("_peso_sort") if sort_key == "peso" else display.get(sort_key)
            decorated.append((sort_value, key, display))
        decorated.sort(key=lambda item: (item[0] is None, item[0], str(item[1])), reverse=not ascending)

        rows = []
        sort_rows = []
        record_ids = []
        for _sort_value, key, display in decorated:
            rows.append([display.get(column, "") for column in visible_keys])
            sort_rows.append(
                [
                    display.get("_peso_sort") if column == "peso" else display.get(column, "")
                    for column in visible_keys
                ]
            )
            record_ids.append(key)
        table.set_data(rows, sort_rows=sort_rows, record_ids=record_ids)
        weight = self.controller._sum_lot_weight(lots)
        summary_label.setText(
            f"{len(lots)} lote(s) | {self.controller._format_number(weight)} kg"
        )

    def _render_available_table(self, lots: list[dict]):
        self._render_lot_table(
            table=self.available_table,
            lots=lots,
            record_map=self._available_by_key,
            columns=self._available_columns,
            sort_column_combo=self.available_sort_column,
            sort_order_combo=self.available_sort_order,
            summary_label=self.available_summary,
        )
        self._update_selection_summary()

    def _render_inserted_table(self, lots: list[dict]):
        self._render_lot_table(
            table=self.inserted_table,
            lots=lots,
            record_map=self._inserted_by_key,
            columns=self._inserted_columns,
            sort_column_combo=self.inserted_sort_column,
            sort_order_combo=self.inserted_sort_order,
            summary_label=self.inserted_summary,
        )

    def _selected_lots(self) -> list[dict]:
        result = []
        seen = set()
        for index in self.available_table.selectionModel().selectedRows():
            key = self.available_table.record_id_at_row(index.row())
            if key and key not in seen and key in self._available_by_key:
                seen.add(key)
                result.append(self._available_by_key[key])
        return result

    def _expansion_lot_pool(self) -> list[dict]:
        """Pool para regra RE: estoque completo carregado + grade filtrada."""
        # Evita `[] or available` (lista vazia e falsy e caia no filtro da grade).
        pool: list[dict] = []
        seen: set[str] = set()
        for source in (self._all_lots, self.available_lots):
            for lot in list(source or []):
                key = self.controller._lot_key(lot) or self.controller._first_value(
                    lot, "Lote", "Lotes"
                )
                norm = str(key or "").strip().casefold()
                if not norm or norm in seen:
                    continue
                seen.add(norm)
                pool.append(lot)
        return pool

    def _update_selection_summary(self):
        lots = self._selected_lots()
        plan = (
            self.controller.plan_loading_lot_allocation(lots, self._expansion_lot_pool())
            if lots
            else {"lots": [], "weight": 0, "locations": []}
        )
        locations = ", ".join(plan.get("locations") or [])
        suffix = f" | {locations}" if locations else ""
        self.summary_label.setText(
            f"{len(plan.get('lots') or [])} lotes selecionados | "
            f"{self.controller._format_number(plan.get('weight') or 0)} kg{suffix}"
        )

    def _load_columns(self, prefix: str) -> list[str]:
        stored = self._settings.value(f"{prefix}/visible_columns", list(DEFAULT_LOT_COLUMNS))
        if isinstance(stored, str):
            stored = [stored]
        valid = [key for key in list(stored or []) if key in dict(LOT_COLUMN_DEFS)]
        return valid or list(DEFAULT_LOT_COLUMNS)

    def _save_columns(self, prefix: str, columns: list[str]):
        self._settings.setValue(f"{prefix}/visible_columns", columns)

    def _rebuild_columns_menu(self, prefix: str):
        if prefix == "available":
            menu = self.available_columns_menu
            columns = self._available_columns
        else:
            menu = self.inserted_columns_menu
            columns = self._inserted_columns
        menu.clear()
        for key, label in LOT_COLUMN_DEFS:
            action = QAction(label, menu)
            action.setCheckable(True)
            action.setChecked(key in columns)
            action.toggled.connect(
                lambda checked, column=key, side=prefix: self._toggle_column(side, column, checked)
            )
            menu.addAction(action)

    def _toggle_column(self, prefix: str, column: str, visible: bool):
        columns = self._available_columns if prefix == "available" else self._inserted_columns
        all_keys = [key for key, _label in LOT_COLUMN_DEFS]
        if visible and column not in columns:
            columns[:] = [key for key in all_keys if key in columns or key == column]
        elif not visible and column in columns and len(columns) > 1:
            columns.remove(column)
        self._save_columns(prefix, columns)
        self._rebuild_columns_menu(prefix)
        self._rebuild_sort_combo(prefix)
        if prefix == "available":
            self._apply_filters()
        else:
            self._render_inserted_table(self.inserted_lots)

    def _rebuild_sort_combo(self, prefix: str):
        if prefix == "available":
            combo = self.available_sort_column
            columns = self._available_columns
        else:
            combo = self.inserted_sort_column
            columns = self._inserted_columns
        current = combo.currentData()
        combo.blockSignals(True)
        combo.clear()
        labels = dict(LOT_COLUMN_DEFS)
        for key in columns:
            combo.addItem(labels[key], key)
        if current in columns:
            combo.setCurrentIndex(columns.index(current))
        combo.blockSignals(False)

    def _on_sort_changed(self, prefix: str):
        if prefix == "available":
            self._apply_filters()
        else:
            self._render_inserted_table(self.inserted_lots)

    def _create_transport(self):
        try:
            self.transport = self.controller.create_loading_transport_for_programacao(
                self.programacao,
                self.transport_number.text(),
            )
        except Exception as error:  # noqa: BLE001 - apresentado ao usuario
            QMessageBox.critical(self, "Transporte", str(error))
            return
        self.transport_number.setText(str(self.transport.get("NumeroTransporte") or ""))
        self._reload_inserted_lots()
        QMessageBox.information(self, "Transporte", "Transporte de carregamento criado.")

    def _selected_inserted_lots(self) -> list[dict]:
        result = []
        seen = set()
        for index in self.inserted_table.selectionModel().selectedRows():
            key = self.inserted_table.record_id_at_row(index.row())
            if key and key not in seen and key in self._inserted_by_key:
                seen.add(key)
                result.append(self._inserted_by_key[key])
        return result

    def _remove_selected_inserted(self):
        if self.transport is None:
            QMessageBox.information(self, "Transporte", "Selecione ou crie um transporte primeiro.")
            return
        selected = self._selected_inserted_lots()
        if not selected:
            QMessageBox.information(self, "Lotes", "Selecione ao menos um lote inserido na carga.")
            return
        removal_pool = self.controller._enrich_inserted_pool_with_transport_links(
            self.transport,
            self.inserted_lots,
        )
        plan = self.controller.plan_loading_lot_removal(selected, removal_pool)
        lots_to_remove = plan.get("lots") or selected
        weight = self.controller._format_number(plan.get("weight") or 0)
        if plan.get("expanded_by_invoice"):
            locations = ", ".join(plan.get("locations") or ["sem localizacao"])
            message = (
                f"A regra RE retirará {len(lots_to_remove)} lote(s) da mesma nota fiscal.\n"
                f"Peso total: {weight} kg\n"
                f"Localizações: {locations}\n\n"
                "Os registros em Transportes do Lote e os eventos de separacao/"
                "marcacao fisica serao apagados. Confirmar retirada?"
            )
        else:
            message = (
                f"Retirar {len(lots_to_remove)} lote(s) da carga?\n"
                f"Peso total: {weight} kg\n"
                "Os registros em Transportes do Lote e os eventos de separacao/"
                "marcacao fisica serao apagados."
            )
        answer = QMessageBox.question(
            self,
            "Retirar lotes",
            message,
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        try:
            result = self.controller.remove_lots_from_loading_transport(
                self.transport,
                selected,
                inserted_lots=removal_pool,
            )
        except Exception as error:  # noqa: BLE001
            QMessageBox.critical(self, "Retirada", str(error))
            return
        self.transport = result.get("transport") or self.transport
        self._refresh_tracking(result.get("tracking"))
        QMessageBox.information(
            self,
            "Retirada",
            (
                f"{result.get('removed_count') or 0} lote(s) retirados da carga "
                f"({result.get('deleted_links') or 0} vinculo(s) em Transportes do Lote)."
            ),
        )
        self._load_lots()

    def _allocate_selected(self):
        if self.transport is None:
            self._create_transport()
            if self.transport is None:
                return
        selected = self._selected_lots()
        if not selected:
            QMessageBox.information(self, "Lotes", "Selecione ao menos um lote.")
            return
        plan = self.controller.plan_loading_lot_allocation(selected, self._expansion_lot_pool())
        if plan.get("expanded_by_invoice"):
            locations = ", ".join(plan.get("locations") or ["sem localizacao"])
            answer = QMessageBox.question(
                self,
                "Confirmar lotes da NF",
                (
                    f"A regra RE incluirá {plan['allocated_count']} lotes da nota fiscal.\n"
                    f"Peso total: {self.controller._format_number(plan['weight'])} kg\n"
                    f"Localizações: {locations}\n\nConfirmar alocação?"
                ),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return
        try:
            result = self.controller.allocate_lots_to_loading_transport(
                self.transport,
                selected,
                available_lots=self._expansion_lot_pool(),
            )
        except Exception as error:  # noqa: BLE001
            QMessageBox.critical(self, "Alocacao", str(error))
            return
        self.transport = result.get("transport") or self.transport
        self._refresh_tracking(result.get("tracking"))
        QMessageBox.information(
            self,
            "Alocacao",
            f"{result['allocated_count']} lotes inseridos no carregamento.",
        )
        self._prompt_completed_materials()
        self._load_lots()

    def _prompt_completed_materials(self):
        checked_materials = set(self._selected_materials() or [])
        for item in self.tracking.get("materials") or []:
            material = str(item.get("material") or "").strip()
            if not material or material not in checked_materials or not item.get("completed"):
                continue
            if material in self._completion_prompted:
                continue
            self._completion_prompted.add(material)
            requested = self.controller._format_number(item.get("requested") or 0)
            separated = self.controller._format_number(item.get("separated") or 0)
            answer = QMessageBox.question(
                self,
                "Material separado",
                (
                    f"O material {material} atingiu a quantidade solicitada.\n"
                    f"Solicitado: {requested} kg\n"
                    f"Separado: {separated} kg\n\n"
                    "Deseja voltar o filtro de material para (todos)?"
                ),
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes,
            )
            if answer == QMessageBox.Yes:
                self._set_material_selection("")

    def _set_material_selection(self, material: str):
        target = str(material or "").strip()
        index = self.materials_filter.findData(target)
        if index < 0:
            index = 0
        self.materials_filter.setCurrentIndex(index)

    def _prompt_release_details(self) -> tuple[date, str] | None:
        from app.ui.pages.cargas_disponiveis_page import prompt_release_for_scheduling

        return prompt_release_for_scheduling(self, self.controller)

    def _release_transport(self):
        if self.transport is None:
            QMessageBox.information(self, "Transporte", "Crie ou aloque um transporte primeiro.")
            return
        details = self._prompt_release_details()
        if details is None:
            return
        initial, transportadora = details
        try:
            self.transport = self.controller.release_loading_transport_for_scheduling(
                self.transport,
                initial,
                transportadora=transportadora,
            )
        except Exception as error:  # noqa: BLE001
            QMessageBox.critical(self, "Agendamento", str(error))
            return
        QMessageBox.information(
            self,
            "Agendamento",
            (
                "Carga disponibilizada para agendamento.\n"
                "Na Agenda Home, use Pendentes de agendamento para escolher a janela."
            ),
        )
