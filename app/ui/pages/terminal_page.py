from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QSplitter,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from app.services.appsheet.appsheet_manifest import TableDefinition
from app.ui.components.data_table import DataTable
from app.ui.pages.terminal_detail_dialog import TerminalDetailDialog
from app.ui.pages.terminal_record_dialog import TerminalRecordDialog
from app.ui.pages.terminal_schedule_page import TerminalSchedulePage
from app.ui.workers.appsheet_worker import AppSheetWorker

MAX_RENDERED_ROWS = 500
MAX_FILTER_VALUES = 250

QUICK_TABLES = (
    "Agendamentos",
    "Transportes",
    "Lotes Operacionais",
    "Notas Fiscais Transporte",
    "Eventos do Lote",
)


class TerminalPage(QWidget):
    """Modulo Terminal Expedire: tabelas, referencias e agenda."""

    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self._worker = None
        self._current_domain_id = None
        self._current_table: TableDefinition | None = None
        self._current_rows: list[dict] = []
        self._display_columns: list[str] = []
        self._filter_combos: dict[str, QComboBox] = {}
        self._relation_filter = None
        self.setObjectName("TerminalPage")
        self._build_ui()
        self._connect_events()
        self._load_domains()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        header = QHBoxLayout()
        title_block = QVBoxLayout()
        title_block.setSpacing(4)
        title = QLabel("Expedire Terminal")
        title.setObjectName("TerminalTitle")
        title.setStyleSheet("font-size: 22px; font-weight: 700; color: #1a2332;")
        manifest = self.controller.manifest
        subtitle = QLabel(
            f"{manifest.app_title} — {len(manifest.tables)} tabelas. "
            "Clique em um registro e use Referências para navegar (ex.: NF → lotes)."
        )
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet("color: #5c6778; font-size: 13px;")
        title_block.addWidget(title)
        title_block.addWidget(subtitle)
        header.addLayout(title_block, 1)

        self.status_badge = QLabel("Pronto")
        self.status_badge.setAlignment(Qt.AlignCenter)
        self.status_badge.setStyleSheet(
            "background: #eef4fc; color: #2e86de; font-weight: 600; "
            "padding: 8px 16px; border-radius: 20px; min-width: 120px;"
        )
        header.addWidget(self.status_badge, 0, Qt.AlignTop)
        layout.addLayout(header)

        if not self.controller.is_configured():
            warning = QLabel(
                "Backend de dados indisponivel. Verifique a conexao configurada "
                "e tente iniciar a aplicacao novamente."
            )
            warning.setWordWrap(True)
            warning.setStyleSheet(
                "background: #fff4e5; color: #8a5a00; padding: 12px; border-radius: 8px;"
            )
            layout.addWidget(warning)

        quick_row = QHBoxLayout()
        quick_label = QLabel("Acesso rápido:")
        quick_label.setStyleSheet("font-weight: 600; color: #3d4f63;")
        quick_row.addWidget(quick_label)
        for table_name in QUICK_TABLES:
            button = QPushButton(table_name)
            button.setProperty("table_name", table_name)
            button.clicked.connect(self._quick_open_table)
            quick_row.addWidget(button)
        agenda_button = QPushButton("Agenda")
        agenda_button.setObjectName("PrimaryButton")
        agenda_button.clicked.connect(self.open_schedule)
        quick_row.addWidget(agenda_button)
        quick_row.addStretch()
        layout.addLayout(quick_row)

        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)

        tables_host = QWidget()
        tables_layout = QVBoxLayout(tables_host)
        tables_layout.setContentsMargins(0, 0, 0, 0)
        tables_layout.setSpacing(0)

        splitter = QSplitter(Qt.Horizontal)

        domain_panel = self._build_list_panel("Domínios")
        self.domain_list = domain_panel["list"]
        splitter.addWidget(domain_panel["frame"])

        table_panel = self._build_list_panel("Tabelas")
        self.table_list = table_panel["list"]
        splitter.addWidget(table_panel["frame"])

        workspace = QFrame()
        workspace.setObjectName("TerminalWorkspace")
        workspace_layout = QVBoxLayout(workspace)
        workspace_layout.setContentsMargins(12, 12, 12, 12)
        workspace_layout.setSpacing(12)

        workspace_header = QHBoxLayout()
        self.table_title = QLabel("Selecione uma tabela")
        self.table_title.setStyleSheet("font-size: 16px; font-weight: 700; color: #1a2332;")
        workspace_header.addWidget(self.table_title, 1)
        self.table_meta = QLabel("")
        self.table_meta.setStyleSheet("color: #5c6778; font-size: 12px;")
        workspace_header.addWidget(self.table_meta, 0, Qt.AlignRight)
        workspace_layout.addLayout(workspace_header)

        self.relation_banner = QFrame()
        self.relation_banner.setVisible(False)
        banner_layout = QHBoxLayout(self.relation_banner)
        banner_layout.setContentsMargins(10, 8, 10, 8)
        self.relation_label = QLabel("")
        self.relation_label.setStyleSheet("color: #4338ca; font-weight: 600;")
        banner_layout.addWidget(self.relation_label, 1)
        clear_relation = QPushButton("Limpar filtro")
        clear_relation.clicked.connect(self._clear_relation_filter)
        banner_layout.addWidget(clear_relation)
        workspace_layout.addWidget(self.relation_banner)

        toolbar = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Buscar...")
        toolbar.addWidget(self.search_edit, 1)

        self.sort_combo = QComboBox()
        self.sort_combo.addItem("Ordenar: padrão", "")
        toolbar.addWidget(self.sort_combo)

        self.sort_dir_combo = QComboBox()
        self.sort_dir_combo.addItem("↑ Asc", "asc")
        self.sort_dir_combo.addItem("↓ Desc", "desc")
        toolbar.addWidget(self.sort_dir_combo)

        self.query_column_combo = QComboBox()
        self.query_column_combo.addItem("Filtro: coluna", "")
        toolbar.addWidget(self.query_column_combo)

        self.query_value_edit = QLineEdit()
        self.query_value_edit.setPlaceholderText("Valor do filtro...")
        self.query_value_edit.setClearButtonEnabled(True)
        toolbar.addWidget(self.query_value_edit, 1)

        self.limit_combo = QComboBox()
        for value in (100, 250, 500, 1000, 2000):
            self.limit_combo.addItem(f"Limite: {value}", value)
        self.limit_combo.setCurrentIndex(2)
        toolbar.addWidget(self.limit_combo)

        self.refresh_button = QPushButton("Atualizar")
        self.refresh_button.setToolTip("Recarrega do backend ativo")
        self.sync_button = QPushButton("Atualizar Neon")
        self.sync_button.setObjectName("PrimaryButton")
        self.sync_button.setToolTip(
            "Recalcula/materializa a tabela usando somente a base SQLite local"
        )
        self.detail_button = QPushButton("Detalhe")
        self.detail_button.setToolTip("Abre a visão de detalhe com listas relacionadas")
        self.new_button = QPushButton("Novo")
        self.edit_button = QPushButton("Editar")
        self.delete_button = QPushButton("Excluir")
        self.refs_button = QToolButton()
        self.refs_button.setText("Referências")
        self.refs_button.setPopupMode(QToolButton.InstantPopup)
        self.refs_menu = QMenu(self)
        self.refs_button.setMenu(self.refs_menu)
        self.actions_button = QToolButton()
        self.actions_button.setText("Ações")
        self.actions_button.setPopupMode(QToolButton.InstantPopup)
        self.actions_menu = QMenu(self)
        self.actions_button.setMenu(self.actions_menu)

        for button in (
            self.refresh_button,
            self.sync_button,
            self.detail_button,
            self.new_button,
            self.edit_button,
            self.delete_button,
            self.refs_button,
            self.actions_button,
        ):
            toolbar.addWidget(button)
        workspace_layout.addLayout(toolbar)

        self.filters_row = QHBoxLayout()
        self.filters_host = QWidget()
        self.filters_host.setLayout(self.filters_row)
        workspace_layout.addWidget(self.filters_host)

        self.data_table = DataTable()
        workspace_layout.addWidget(self.data_table, 1)

        self.hint_label = QLabel(
            "Fonte de dados: SQLite local. "
            "Use Atualizar Neon para recalcular tabelas derivadas. "
            "Duplo clique abre o detalhe (campos + referências)."
        )
        self.hint_label.setWordWrap(True)
        self.hint_label.setStyleSheet("color: #7a8698; font-size: 12px;")
        workspace_layout.addWidget(self.hint_label)

        splitter.addWidget(workspace)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 2)
        splitter.setStretchFactor(2, 5)
        tables_layout.addWidget(splitter, 1)

        self.schedule_page = TerminalSchedulePage(self.controller)
        self.tabs.addTab(tables_host, "Tabelas")
        self.tabs.addTab(self.schedule_page, "Agenda")
        self.tabs.currentChanged.connect(self._on_tab_changed)
        layout.addWidget(self.tabs, 1)

        self._set_workspace_enabled(False)

    @staticmethod
    def _build_list_panel(title: str) -> dict:
        frame = QFrame()
        frame.setObjectName("TerminalNavPanel")
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(12, 12, 12, 12)
        layout.setSpacing(8)
        label = QLabel(title)
        label.setStyleSheet("font-weight: 700; color: #2e3d52;")
        layout.addWidget(label)
        list_widget = QListWidget()
        list_widget.setObjectName("TerminalNavList")
        layout.addWidget(list_widget)
        return {"frame": frame, "list": list_widget}

    def _connect_events(self):
        self.domain_list.currentItemChanged.connect(self._on_domain_changed)
        self.table_list.currentItemChanged.connect(self._on_table_changed)
        self.refresh_button.clicked.connect(self.refresh_current_table)
        self.sync_button.clicked.connect(self.sync_current_table)
        self.search_edit.returnPressed.connect(self.refresh_current_table)
        self.search_edit.textChanged.connect(self._show_prompt_if_empty)
        self.query_value_edit.returnPressed.connect(self.refresh_current_table)
        self.query_value_edit.textChanged.connect(self._show_prompt_if_empty)
        self.query_column_combo.currentIndexChanged.connect(self._show_prompt_if_empty)
        self.sort_combo.currentIndexChanged.connect(self._apply_local_sort)
        self.sort_dir_combo.currentIndexChanged.connect(self._apply_local_sort)
        self.detail_button.clicked.connect(self._open_detail)
        self.new_button.clicked.connect(self._create_record)
        self.edit_button.clicked.connect(self._edit_record)
        self.delete_button.clicked.connect(self._delete_record)
        self.data_table.doubleClicked.connect(self._open_detail)

    def _load_domains(self):
        self.domain_list.clear()
        for domain_id, domain_label in self.controller.list_domains():
            item = QListWidgetItem(domain_label)
            item.setData(Qt.UserRole, domain_id)
            item.setToolTip(f"{len(self.controller.tables_for_domain(domain_id))} tabelas")
            self.domain_list.addItem(item)
        if self.domain_list.count():
            self.domain_list.setCurrentRow(0)

    def _on_domain_changed(self, current: QListWidgetItem | None, _previous=None):
        if current is None:
            return
        self._current_domain_id = current.data(Qt.UserRole)
        self.table_list.clear()
        for table in self.controller.tables_for_domain(self._current_domain_id):
            item = QListWidgetItem(table.name)
            item.setData(Qt.UserRole, table.name)
            item.setToolTip(f"{len(table.display_columns)} colunas visíveis")
            self.table_list.addItem(item)
        if self.table_list.count():
            self.table_list.setCurrentRow(0)

    def _on_table_changed(self, current: QListWidgetItem | None, _previous=None):
        if current is None:
            return
        self.open_table(current.data(Qt.UserRole))

    def _quick_open_table(self):
        button = self.sender()
        if button is None:
            return
        table_name = button.property("table_name")
        if table_name:
            self.tabs.setCurrentIndex(0)
            self.open_table(str(table_name))

    def open_schedule(self):
        self.tabs.setCurrentIndex(1)

    def _on_tab_changed(self, index: int):
        if index == 1:
            self.schedule_page._show_filter_prompt()

    def open_table(self, table_name: str, *, relation_filter=None):
        table = self.controller.get_table(table_name)
        if table is None:
            QMessageBox.warning(self, "Terminal", f"Tabela '{table_name}' não encontrada.")
            return

        self._select_table_in_nav(table)
        self._current_table = table
        self._relation_filter = relation_filter
        self._display_columns = list(table.display_columns)
        self.table_title.setText(table.name)
        self.table_meta.setText(
            f"{table.domain_label} · {len(self._display_columns)} colunas · "
            f"{len(table.actions)} ações"
        )
        self._rebuild_sort_combo()
        self._rebuild_query_column_combo()
        self._rebuild_filter_combos()
        self._rebuild_actions_menu(table)
        self._rebuild_refs_menu(table)
        self._update_relation_banner()
        self._apply_crud_capabilities(table)
        self._set_workspace_enabled(True)
        self._update_cache_meta_label()
        self._show_table_filter_prompt()

    def _update_relation_banner(self):
        if not self._relation_filter:
            self.relation_banner.setVisible(False)
            return
        label = self._relation_filter.get("label", "Filtro de referência")
        value = self._relation_filter.get("value", "")
        self.relation_label.setText(f"{label}: {value}")
        self.relation_banner.setVisible(True)

    def _clear_relation_filter(self):
        self._relation_filter = None
        self.relation_banner.setVisible(False)
        self.refresh_current_table()

    def _rebuild_sort_combo(self):
        self.sort_combo.blockSignals(True)
        self.sort_combo.clear()
        self.sort_combo.addItem("Ordenar: padrão", "")
        for column in self._display_columns:
            self.sort_combo.addItem(f"Ordenar: {column}", column)
        self.sort_combo.blockSignals(False)

    def _rebuild_query_column_combo(self):
        self.query_column_combo.blockSignals(True)
        self.query_column_combo.clear()
        self.query_column_combo.addItem("Filtro: coluna", "")
        for column in self._display_columns:
            self.query_column_combo.addItem(f"Filtro: {column}", column)
        self.query_column_combo.blockSignals(False)

    def _rebuild_filter_combos(self):
        while self.filters_row.count():
            item = self.filters_row.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.deleteLater()
        self._filter_combos.clear()
        if not self._current_table:
            return
        for column in self.controller.filter_columns_for(self._current_table.name):
            combo = QComboBox()
            combo.addItem(f"{column}: (todos)", "")
            combo.currentIndexChanged.connect(self._apply_local_filters_and_sort)
            self._filter_combos[column] = combo
            self.filters_row.addWidget(combo)
        self.filters_row.addStretch()

    def _apply_crud_capabilities(self, table: TableDefinition):
        self.new_button.setEnabled("Add" in table.crud)
        self.edit_button.setEnabled("Edit" in table.crud)
        self.delete_button.setEnabled("Delete" in table.crud)
        self.refresh_button.setEnabled(True)
        self.sync_button.setEnabled("Find" in table.crud)

    def _select_table_in_nav(self, table: TableDefinition):
        for row in range(self.domain_list.count()):
            item = self.domain_list.item(row)
            if item and item.data(Qt.UserRole) == table.domain_id:
                self.domain_list.setCurrentRow(row)
                break
        for row in range(self.table_list.count()):
            item = self.table_list.item(row)
            if item and item.data(Qt.UserRole) == table.name:
                self.table_list.setCurrentRow(row)
                break

    def _rebuild_actions_menu(self, table: TableDefinition):
        self.actions_menu.clear()
        if not table.actions:
            action = self.actions_menu.addAction("(sem ações)")
            action.setEnabled(False)
            return
        for action_name in table.actions:
            action = self.actions_menu.addAction(action_name)
            action.triggered.connect(
                lambda checked=False, name=action_name: self._invoke_action(name)
            )

    def _rebuild_refs_menu(self, table: TableDefinition):
        self.refs_menu.clear()
        refs = self.controller.references_for(table.name)
        if not refs:
            action = self.refs_menu.addAction("(sem referências mapeadas)")
            action.setEnabled(False)
            return
        for reference in refs:
            action = self.refs_menu.addAction(reference.label)
            action.triggered.connect(
                lambda checked=False, ref=reference: self._follow_reference(ref)
            )

    def _set_workspace_enabled(self, enabled: bool):
        for widget in (
            self.search_edit,
            self.query_column_combo,
            self.query_value_edit,
            self.limit_combo,
            self.sort_combo,
            self.sort_dir_combo,
            self.refresh_button,
            self.sync_button,
            self.detail_button,
            self.new_button,
            self.edit_button,
            self.delete_button,
            self.refs_button,
            self.actions_button,
            self.data_table,
        ):
            widget.setEnabled(enabled)

    def _set_status(self, text: str, *, busy: bool = False):
        self.status_badge.setText(text)
        color = "#b86e00" if busy else "#2e86de"
        bg = "#fff4e5" if busy else "#eef4fc"
        self.status_badge.setStyleSheet(
            f"background: {bg}; color: {color}; font-weight: 600; "
            "padding: 8px 16px; border-radius: 20px; min-width: 120px;"
        )

    def refresh_current_table(self):
        if not self._current_table or not self.controller.is_configured():
            return
        if not self._has_query_criteria():
            self._show_table_filter_prompt()
            return
        if not self._start_worker_safe():
            return

        table = self._current_table
        limit = int(self.limit_combo.currentData())
        search_text = self.search_edit.text().strip()
        column_filters = {
            column: combo.currentData()
            for column, combo in self._filter_combos.items()
            if combo.currentData()
        }
        query_column = str(self.query_column_combo.currentData() or "").strip()
        query_value = self.query_value_edit.text().strip()
        if query_column and query_value:
            column_filters[query_column] = query_value
        relation = self._relation_filter
        self._set_status("Consultando dados...", busy=True)
        self._set_buttons_enabled(False)

        def operation():
            if relation:
                return self.controller.find_related(
                    relation["reference"],
                    relation["source_record"],
                    limit=limit,
                )
            return self.controller.fetch_rows(
                table.name,
                limit=limit,
                search_text=search_text,
                column_filters=column_filters or None,
                force_remote=False,
            )

        self._worker = AppSheetWorker(operation, parent=self)
        self._worker.succeeded.connect(self._on_rows_loaded)
        self._worker.failed.connect(self._on_worker_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def sync_current_table(self):
        if not self._current_table or not self.controller.is_configured():
            return
        if not self._start_worker_safe():
            return

        table_name = self._current_table.name
        backend = self.controller.backend_name()
        has_query_criteria = self._has_query_criteria()
        self._set_status(f"Sincronizando {backend}...", busy=True)
        self._set_buttons_enabled(False)

        def operation():
            meta = self.controller.sync_table(table_name)
            rows = []
            if has_query_criteria:
                column_filters = {
                    column: combo.currentData()
                    for column, combo in self._filter_combos.items()
                    if combo.currentData()
                }
                query_column = str(self.query_column_combo.currentData() or "").strip()
                query_value = self.query_value_edit.text().strip()
                if query_column and query_value:
                    column_filters[query_column] = query_value
                rows = self.controller.fetch_rows(
                    table_name,
                    limit=int(self.limit_combo.currentData()),
                    search_text=self.search_edit.text().strip(),
                    column_filters=column_filters or None,
                    force_remote=False,
                )
            return {"meta": meta, "rows": rows}

        self._worker = AppSheetWorker(operation, parent=self)
        self._worker.succeeded.connect(self._on_sync_loaded)
        self._worker.failed.connect(self._on_worker_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _start_worker_safe(self) -> bool:
        if self._worker is not None and self._worker.isRunning():
            QMessageBox.information(
                self,
                "Terminal",
                "Aguarde a operação atual terminar.",
            )
            return False
        return True

    def _on_worker_finished(self):
        worker = self.sender()
        if worker is not None:
            worker.deleteLater()
        if self._worker is worker:
            self._worker = None

    def _on_sync_loaded(self, payload):
        rows = payload.get("rows", []) if isinstance(payload, dict) else []
        meta = payload.get("meta", {}) if isinstance(payload, dict) else {}
        if rows:
            self._current_rows = list(rows or [])
            self._populate_filter_values(self._current_rows)
            self._apply_local_filters_and_sort()
        else:
            self._show_table_filter_prompt()
        synced_at = meta.get("synced_at", "")
        count = meta.get("row_count", len(self._current_rows))
        self._set_status(f"Atualizado · {count} · {synced_at}")
        self._set_buttons_enabled(True)
        self._update_cache_meta_label()

    def _has_query_criteria(self) -> bool:
        if self._relation_filter:
            return True
        if self.search_edit.text().strip():
            return True
        if self.query_column_combo.currentData() and self.query_value_edit.text().strip():
            return True
        return any(combo.currentData() for combo in self._filter_combos.values())

    def _show_prompt_if_empty(self):
        if self._current_table and not self._has_query_criteria():
            self._show_table_filter_prompt()

    def _show_table_filter_prompt(self):
        self._current_rows = []
        self._visible_rows = []
        self.data_table.set_data([])
        self._set_status("Aguardando filtro")
        self.hint_label.setText(
            "Informe uma busca ou filtro de coluna e clique em Atualizar para carregar somente os registros necessários."
        )

    def _update_cache_meta_label(self):
        if not self._current_table:
            return
        meta = self.controller.cache_meta(self._current_table.name)
        if not meta:
            self.table_meta.setText(
                f"{self._current_table.domain_label} · sem dados locais no SQLite"
            )
            return
        self.table_meta.setText(
            f"{self._current_table.domain_label} · {self.controller.backend_name().upper()} {meta.get('row_count', 0)} "
            f"· sync {meta.get('synced_at', '')}"
        )

    def _on_rows_loaded(self, rows):
        self._current_rows = list(rows or [])
        self._populate_filter_values(self._current_rows)
        self._apply_local_filters_and_sort()
        count = len(self._current_rows)
        if count == 0 and self._current_table and not self.controller.has_local_data(
            self._current_table.name
        ):
            self._set_status("Sem dados carregados")
        else:
            self._set_status(f"{count} registro(s) (local)")
        self._set_buttons_enabled(True)
        self._update_cache_meta_label()

    def _populate_filter_values(self, rows: list[dict]):
        for column, combo in self._filter_combos.items():
            current = combo.currentData()
            values = sorted(
                {
                    str(row.get(column) or "").strip()
                    for row in rows
                    if str(row.get(column) or "").strip()
                }
            )
            combo.blockSignals(True)
            combo.clear()
            combo.addItem(f"{column}: (todos)", "")
            for value in values[:MAX_FILTER_VALUES]:
                combo.addItem(f"{column}: {value}", value)
            index = combo.findData(current)
            combo.setCurrentIndex(index if index >= 0 else 0)
            combo.blockSignals(False)

    def _apply_local_filters_and_sort(self):
        rows = list(self._current_rows)
        for column, combo in self._filter_combos.items():
            expected = combo.currentData()
            if expected:
                rows = [
                    row
                    for row in rows
                    if str(row.get(column) or "").strip() == str(expected)
                ]
        sort_column = self.sort_combo.currentData()
        if sort_column:
            reverse = self.sort_dir_combo.currentData() == "desc"
            rows.sort(
                key=lambda row: str(row.get(sort_column) or "").lower(),
                reverse=reverse,
            )
        self._populate_table(rows)
        self._set_status(f"{len(rows)} registro(s)")

    def _apply_local_sort(self):
        self._apply_local_filters_and_sort()

    def _populate_table(self, rows: list[dict]):
        table = self._current_table
        if table is None:
            return
        from app.services.appsheet.column_display import format_table_matrix

        columns = self._display_columns or list(table.display_columns)
        self.data_table.headers = columns
        self.data_table.setColumnCount(len(columns))
        self.data_table.setHorizontalHeaderLabels(columns)
        rendered_rows = rows[:MAX_RENDERED_ROWS]
        display_rows, sort_rows, backgrounds = format_table_matrix(table, rendered_rows, columns)
        record_ids = []
        for row in rendered_rows:
            record_ids.append(row.get("_Id") or row.get("Row Id") or row.get("Chave"))
        self._visible_rows = rendered_rows
        self.data_table.set_data(
            display_rows,
            sort_rows=sort_rows,
            record_ids=record_ids,
            background_rows=backgrounds,
        )

    def _selected_record(self) -> dict | None:
        row_index = self.data_table.selected_row()
        visible = getattr(self, "_visible_rows", self._current_rows)
        if row_index is None or row_index >= len(visible):
            return None
        return visible[row_index]

    def _follow_reference(self, reference):
        record = self._selected_record()
        if record is None:
            QMessageBox.information(
                self,
                "Terminal",
                "Selecione um registro para seguir a referência.",
            )
            return
        value = record.get(reference.source_column)
        if value in (None, ""):
            QMessageBox.information(
                self,
                "Terminal",
                f"O campo '{reference.source_column}' está vazio neste registro.",
            )
            return
        self.open_table(
            reference.target_table,
            relation_filter={
                "reference": reference,
                "source_record": record,
                "label": reference.label,
                "value": value,
            },
        )

    def _open_detail(self):
        if not self._current_table:
            return
        record = self._selected_record()
        if record is None:
            QMessageBox.information(self, "Terminal", "Selecione um registro.")
            return

        def related_loader(reference, source_record):
            return self.controller.find_related(reference, source_record)

        try:
            self.controller.ensure_related_tables(self._current_table.name)
        except Exception:
            pass

        dialog = TerminalDetailDialog(
            self._current_table,
            record,
            related_loader=related_loader,
            parent=self,
        )
        dialog.open_related.connect(self._open_related_from_detail)
        dialog.related_detail_requested.connect(self._open_related_detail)
        dialog.delete_related_requested.connect(
            lambda table_name, row: self._delete_related_record(table_name, row, dialog)
        )
        dialog.edit_requested.connect(self._edit_record)
        dialog.exec()

    def _open_related_from_detail(self, reference, source_record: dict):
        value = source_record.get(reference.source_column)
        self.open_table(
            reference.target_table,
            relation_filter={
                "reference": reference,
                "source_record": source_record,
                "label": reference.label,
                "value": value,
            },
        )

    def _open_related_detail(self, table_name: str, record: dict):
        table = self.controller.get_table(table_name)
        if table is None:
            QMessageBox.warning(self, "Terminal", f"Tabela '{table_name}' não encontrada.")
            return

        def related_loader(reference, source_record):
            return self.controller.find_related(reference, source_record)

        dialog = TerminalDetailDialog(
            table,
            record,
            related_loader=related_loader,
            parent=self,
        )
        dialog.open_related.connect(self._open_related_from_detail)
        dialog.related_detail_requested.connect(self._open_related_detail)
        dialog.delete_related_requested.connect(
            lambda child_table, child_row: self._delete_related_record(
                child_table,
                child_row,
                dialog,
            )
        )
        dialog.edit_requested.connect(lambda: self._edit_specific_record(table_name, record))
        dialog.exec()

    def _edit_specific_record(self, table_name: str, record: dict):
        table = self.controller.get_table(table_name)
        if table is None:
            return
        dialog = TerminalRecordDialog(
            table,
            record=record,
            parent=self,
            prepare_new_row=self.controller.prepare_new_row,
            formula_engine=self.controller.formula_engine,
            ref_options_loader=self.controller.ref_options,
        )
        if dialog.exec() != QDialog.Accepted:
            return
        self._run_mutation(
            "Salvando...",
            lambda: self.controller.edit_rows(table_name, [dialog.values()]),
            "Registro atualizado com sucesso.",
        )

    def _delete_related_record(
        self,
        table_name: str,
        record: dict,
        dialog: TerminalDetailDialog | None = None,
    ):
        confirm = QMessageBox.question(
            self,
            "Excluir registro",
            f"Excluir o registro selecionado de '{table_name}'?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if confirm != QMessageBox.Yes:
            return
        self._run_mutation(
            "Excluindo...",
            lambda: self.controller.delete_rows(table_name, [record]),
            "Registro excluído com sucesso.",
            on_success=dialog.refresh_data if dialog is not None else None,
        )

    def _record_dialog(self, record=None) -> TerminalRecordDialog:
        return TerminalRecordDialog(
            self._current_table,
            record=record,
            parent=self,
            prepare_new_row=self.controller.prepare_new_row,
            formula_engine=self.controller.formula_engine,
            ref_options_loader=self.controller.ref_options,
        )

    def _create_record(self):
        if not self._current_table:
            return
        dialog = self._record_dialog()
        if dialog.exec() != QDialog.Accepted:
            return
        self._run_mutation(
            "Salvando...",
            lambda: self.controller.add_rows(self._current_table.name, [dialog.values()]),
            "Registro criado com sucesso.",
        )

    def _edit_record(self):
        if not self._current_table:
            return
        record = self._selected_record()
        if record is None:
            QMessageBox.information(self, "Terminal", "Selecione um registro para editar.")
            return
        dialog = self._record_dialog(record=record)
        if dialog.exec() != QDialog.Accepted:
            return
        self._run_mutation(
            "Salvando...",
            lambda: self.controller.edit_rows(self._current_table.name, [dialog.values()]),
            "Registro atualizado com sucesso.",
        )

    def _delete_record(self):
        if not self._current_table:
            return
        record = self._selected_record()
        if record is None:
            QMessageBox.information(self, "Terminal", "Selecione um registro para excluir.")
            return
        confirm = QMessageBox.question(
            self,
            "Excluir registro",
            f"Excluir registro da tabela '{self._current_table.name}'?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if confirm != QMessageBox.Yes:
            return
        self._run_mutation(
            "Excluindo...",
            lambda: self.controller.delete_rows(self._current_table.name, [record]),
            "Registro excluído com sucesso.",
        )

    def _invoke_action(self, action_name: str):
        if not self._current_table:
            return
        record = self._selected_record()
        if record is None:
            QMessageBox.information(
                self,
                "Terminal",
                "Selecione um registro antes de executar uma acao do Expedire.",
            )
            return
        self._run_mutation(
            f"Ação: {action_name}",
            lambda: self.controller.invoke_action(
                self._current_table.name,
                action_name,
                [record],
            ),
            f"Ação '{action_name}' executada.",
        )

    def _run_mutation(self, status_text: str, operation, success_message: str, on_success=None):
        if not self._start_worker_safe():
            return
        self._set_status(status_text, busy=True)
        self._set_buttons_enabled(False)
        self._worker = AppSheetWorker(operation, parent=self)
        self._worker.succeeded.connect(
            lambda _result: self._after_mutation(success_message, on_success=on_success)
        )
        self._worker.failed.connect(self._on_worker_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _after_mutation(self, success_message: str, on_success=None):
        QMessageBox.information(self, "Terminal", success_message)
        if callable(on_success):
            on_success()
        else:
            self.refresh_current_table()

    def _on_worker_failed(self, message: str):
        self._set_status("Erro")
        self._set_buttons_enabled(True)
        QMessageBox.critical(self, "Terminal", message)

    def _set_buttons_enabled(self, enabled: bool):
        table = self._current_table
        self.refresh_button.setEnabled(enabled and table is not None)
        self.sync_button.setEnabled(
            enabled and table is not None and "Find" in table.crud
        )
        self.detail_button.setEnabled(enabled and table is not None)
        self.new_button.setEnabled(enabled and table is not None and "Add" in table.crud)
        self.edit_button.setEnabled(
            enabled and table is not None and "Edit" in table.crud
        )
        self.delete_button.setEnabled(
            enabled and table is not None and "Delete" in table.crud
        )
        self.actions_button.setEnabled(enabled and table is not None)
        self.refs_button.setEnabled(enabled and table is not None)
