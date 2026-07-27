"""Shell operacional do Expedire: header, rail de views e conteudo."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from app.services.appsheet.appsheet_views import (
    AppSheetView,
    get_view,
    sync_tables_for_view,
    visible_appsheet_views,
)
from app.services.appsheet.checklists_operacionais import OPERATIONAL_CHECKLIST_TABLES
from app.services.appsheet.lotes_operacionais import TIPOS_ANOMALIA
from app.services.appsheet.table_views import visible_columns_for
from app.services.appsheet.server_query_filters import (
    UI_PAGE_SIZE,
    is_server_side_filter_table,
    normalize_query_limit,
)
from app.services.sefaz_nfe_distribution_service import (
    distribution_settings,
    environment_certificate_password,
)
from app.ui.components.advanced_filter_panel import ADVANCED_FILTER_TABLES
from app.ui.pages.appsheet_view_widgets import (
    AppSheetGalleryView,
    AppSheetGroupedListView,
    AppSheetPlaceholderView,
    AppSheetTableView,
)
from app.ui.pages.loading_allocation_dialog import LoadingAllocationDialog
from app.ui.pages.terminal_detail_dialog import TerminalDetailDialog
from app.ui.pages.terminal_programacoes_page import TerminalProgramacoesPage
from app.ui.pages.terminal_record_dialog import TerminalRecordDialog
from app.ui.pages.terminal_schedule_page import TerminalSchedulePage
from app.ui.workers.appsheet_worker import AppSheetWorker


class TerminalAppSheetPage(QWidget):
    """UX principal do Terminal Expedire."""

    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self._worker = None
        self._inventory_options_worker = None
        self._filter_options_workers: dict[str, AppSheetWorker] = {}
        self._current_view: AppSheetView | None = None
        self._drill_table: str | None = None
        self._list_offset = 0
        self._list_rows: list[dict] = []
        self._list_page_size = UI_PAGE_SIZE
        self._list_has_more = False
        self.setObjectName("TerminalAppSheetPage")
        self._build_ui()
        self._populate_rail()
        if self.rail.count():
            self.rail.setCurrentRow(0)

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        header = QFrame()
        header.setObjectName("AppSheetHeader")
        header_layout = QHBoxLayout(header)
        header_layout.setContentsMargins(12, 8, 12, 8)
        header_layout.setSpacing(12)

        self.rail_toggle = QPushButton("Ocultar módulos")
        self.rail_toggle.setObjectName("SecondaryButton")
        self.rail_toggle.setToolTip("Exibir ou ocultar as telas do Terminal")
        self.rail_toggle.clicked.connect(self._toggle_rail)
        header_layout.addWidget(self.rail_toggle)

        brand = QLabel("Expedire Terminal")
        brand.setObjectName("AppSheetBrand")
        header_layout.addWidget(brand)

        self.search = QLineEdit()
        self.search.setObjectName("AppSheetSearch")
        self.search.setPlaceholderText("Filtro rápido")
        self.search.returnPressed.connect(self._apply_search)
        header_layout.addWidget(self.search, 1)

        self.query_button = QPushButton("Consultar")
        self.query_button.setObjectName("AppSheetPrimaryButton")
        self.query_button.clicked.connect(self._apply_search)
        header_layout.addWidget(self.query_button)

        self.sync_button = QPushButton("Atualizar Neon")
        self.sync_button.setObjectName("AppSheetPrimaryButton")
        self.sync_button.setToolTip("Sincronizar dados do Neon/Postgres com o cache local")
        self.sync_button.clicked.connect(self._sync_current_view)
        header_layout.addWidget(self.sync_button)

        backend = self.controller.backend_name().upper()
        self.backend_label = QLabel(backend)
        self.backend_label.setObjectName("AppSheetDataBadge")
        header_layout.addWidget(self.backend_label)

        self.status_label = QLabel("Pronto")
        self.status_label.setObjectName("AppSheetStatus")
        header_layout.addWidget(self.status_label)
        root.addWidget(header)

        if not self.controller.is_configured():
            warning = QLabel(
                "Backend de dados indisponivel. Verifique a conexão configurada."
            )
            warning.setWordWrap(True)
            warning.setObjectName("AppSheetWarning")
            root.addWidget(warning)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        self.rail = QListWidget()
        self.rail.setObjectName("AppSheetRail")
        self.rail.setFixedWidth(248)
        self.rail.setSpacing(2)
        self.rail.currentItemChanged.connect(self._on_rail_changed)
        body.addWidget(self.rail)

        self.stack = QStackedWidget()
        self.stack.setObjectName("AppSheetContent")

        self.home_page = TerminalSchedulePage(self.controller, embedded=True)
        self.stack.addWidget(self.home_page)

        self.programacoes_page = TerminalProgramacoesPage(self.controller, embedded=True)
        self.stack.addWidget(self.programacoes_page)

        self.table_view = AppSheetTableView()
        self.table_view.row_activated.connect(self._open_detail)
        self.table_view.add_requested.connect(self._add_record)
        self.table_view.inventory_action_requested.connect(self._add_inventory_event)
        self.table_view.inventory_query_requested.connect(self._load_from_advanced_filters)
        self.table_view.load_more_requested.connect(self._load_more_rows)
        self.table_view.row_refresh_requested.connect(self._refresh_table_row)
        self.stack.addWidget(self.table_view)

        self.grouped_view = AppSheetGroupedListView()
        self.grouped_view.row_activated.connect(self._open_detail)
        self.grouped_view.add_requested.connect(self._add_record)
        self.stack.addWidget(self.grouped_view)

        self.gallery_view = AppSheetGalleryView()
        self.gallery_view.card_activated.connect(self._open_gallery_target)
        self.stack.addWidget(self.gallery_view)

        self.placeholder = AppSheetPlaceholderView()
        self.stack.addWidget(self.placeholder)

        body.addWidget(self.stack, 1)
        root.addLayout(body, 1)

        self._page_index = {
            "home": 0,
            "calendar": 1,
            "table": 2,
            "grouped_list": 3,
            "gallery": 4,
            "placeholder": 5,
        }

    def _populate_rail(self):
        self.rail.clear()
        for view in visible_appsheet_views():
            item = QListWidgetItem(f"{view.icon}  {view.label}")
            item.setTextAlignment(Qt.AlignLeft | Qt.AlignVCenter)
            item.setData(Qt.UserRole, view.id)
            item.setToolTip(view.label)
            self.rail.addItem(item)
        has_modules = self.rail.count() > 0
        self.rail.setVisible(has_modules)
        self.rail_toggle.setVisible(has_modules)
        if has_modules:
            self.rail_toggle.setText("Ocultar módulos")

    def _toggle_rail(self):
        if self.rail.count() == 0:
            return
        self.rail.setVisible(not self.rail.isVisible())
        self.rail_toggle.setText("Ocultar módulos" if self.rail.isVisible() else "Módulos")

    def open_view(self, view_id: str):
        for index in range(self.rail.count()):
            item = self.rail.item(index)
            if item and item.data(Qt.UserRole) == view_id:
                self.rail.setCurrentRow(index)
                return

        view = get_view(view_id)
        if view is not None:
            self._show_view(view)

    def _on_rail_changed(self, current: QListWidgetItem | None, _previous=None):
        if current is None:
            return
        view = get_view(current.data(Qt.UserRole))
        if view is None:
            return
        self._show_view(view)

    def _configure_header_for_table(self, table_name: str | None = None):
        """Nas telas com painel avancado: sem Consultar e sync secundario."""
        table = str(table_name or "").strip()
        advanced = table in ADVANCED_FILTER_TABLES

        self.query_button.setVisible(not advanced)
        sync_style = "SecondaryButton" if advanced else "AppSheetPrimaryButton"
        if self.sync_button.objectName() != sync_style:
            self.sync_button.setObjectName(sync_style)
            style = self.sync_button.style()
            style.unpolish(self.sync_button)
            style.polish(self.sync_button)
            self.sync_button.update()

    def _show_view(self, view: AppSheetView):
        self._current_view = view
        self._drill_table = None
        self.search.setPlaceholderText(f"Filtrar {view.label}")
        kind = view.kind
        self.stack.setCurrentIndex(self._page_index.get(kind, 4))

        if kind == "home":
            self._configure_header_for_table(None)
            self.status_label.setText("Home")
            self.home_page._show_filter_prompt()
            return
        if kind == "calendar":
            self._configure_header_for_table(None)
            self.status_label.setText("Programações")
            self.programacoes_page.refresh(sync_remote=False)
            return
        if kind == "placeholder":
            self._configure_header_for_table(None)
            self.placeholder.set_title(view.label)
            self.status_label.setText(view.label)
            return
        if kind == "gallery":
            self._configure_header_for_table(None)
            self.gallery_view.set_title(view.label)
            self.gallery_view.set_cards(list(view.gallery_targets))
            self.status_label.setText(view.label)
            return
        if kind in {"table", "grouped_list"}:
            is_inventory = view.id == "estoque_atual"
            self.table_view.set_inventory_mode(is_inventory)
            table_name = view.table
            self.table_view.set_advanced_filter_table(table_name)
            if table_name in ADVANCED_FILTER_TABLES:
                self._ensure_advanced_filter_options(table_name)
            self._drill_table = view.table
            self._configure_header_for_table(table_name)
            self._show_table_filter_prompt(view)

    def _reset_list_pagination(self):
        self._list_offset = 0
        self._list_rows = []
        self._list_has_more = False

    def _load_table_view(
        self,
        view: AppSheetView,
        *,
        table_override: str | None = None,
        append: bool = False,
    ):
        table_name = table_override or view.table
        if not table_name:
            return
        self._drill_table = table_name
        self.table_view.set_advanced_filter_table(table_name)
        self._configure_header_for_table(table_name)
        search = self.search.text().strip()
        uses_advanced = table_name in ADVANCED_FILTER_TABLES
        uses_server = is_server_side_filter_table(table_name)
        panel = self.table_view.active_filter_panel()
        query_filters = panel.selected_filters() if panel is not None else None
        has_advanced_filters = bool(
            uses_advanced
            and panel is not None
            and panel._has_active_filters(query_filters or {})
        )
        if not search and not has_advanced_filters:
            self._reset_list_pagination()
            self._show_table_filter_prompt(view, table_name=table_name)
            return
        if append and not self._list_has_more:
            return
        if not append:
            self._reset_list_pagination()
        self.status_label.setText(
            f"Carregando mais de {table_name}..."
            if append
            else f"Lendo {table_name}..."
        )
        if not self._start_worker_safe():
            return

        # Captura a selecao ANTES de qualquer refresh do catalogo: defaults
        # assincronos com listas vazias (clientes/materiais/...) apagavam o
        # multi-select e a consulta ia para o Neon sem predicados.
        if uses_advanced:
            self._ensure_advanced_filter_options(table_name)
            panel = self.table_view.active_filter_panel()
            query_filters = panel.selected_filters() if panel is not None else query_filters
        page_size = UI_PAGE_SIZE
        self._list_page_size = page_size
        if uses_server:
            # Sempre consulta no Neon com predicados do painel (ou {} + busca).
            query_filters = query_filters if query_filters is not None else {}
            fetch_limit = normalize_query_limit(page_size, table_name=table_name)
        elif uses_advanced:
            fetch_limit = page_size
        else:
            fetch_limit = page_size
        fetch_offset = self._list_offset if append else 0

        def operation():
            return self.controller.fetch_rows(
                table_name,
                limit=fetch_limit,
                offset=fetch_offset,
                search_text=search,
                query_filters=query_filters if uses_server else None,
            )

        self._worker = AppSheetWorker(operation, parent=self)
        self._worker.succeeded.connect(
            lambda rows, v=view, t=table_name, sf=uses_server, ap=append, lim=fetch_limit: self._on_rows_loaded(
                v, t, rows, server_filtered=sf, append=ap, page_limit=lim
            )
        )
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _load_more_rows(self):
        if not self._current_view or not self._list_has_more:
            return
        if self._current_view.kind not in {"table", "grouped_list"} and not self._is_gallery_drill():
            return
        self._load_table_view(
            self._current_view,
            table_override=self._drill_table,
            append=True,
        )

    def _on_rows_loaded(
        self,
        view: AppSheetView,
        table_name: str,
        rows,
        *,
        server_filtered: bool = False,
        append: bool = False,
        page_limit: int | None = None,
    ):
        page_rows = list(rows or [])
        page_limit = int(page_limit or self._list_page_size or UI_PAGE_SIZE)
        if append:
            existing_keys = {
                str(
                    row.get("_Id")
                    or row.get("Row Id")
                    or row.get("Lote")
                    or row.get("TransporteId")
                    or row.get("EventoId")
                    or row.get("NotaFiscalId")
                    or id(row)
                )
                for row in self._list_rows
            }
            merged = list(self._list_rows)
            for row in page_rows:
                key = str(
                    row.get("_Id")
                    or row.get("Row Id")
                    or row.get("Lote")
                    or row.get("TransporteId")
                    or row.get("EventoId")
                    or row.get("NotaFiscalId")
                    or id(row)
                )
                if key in existing_keys:
                    continue
                existing_keys.add(key)
                merged.append(row)
            rows = merged
        else:
            rows = page_rows
        self._list_rows = rows
        self._list_offset = len(rows)
        self._list_has_more = len(page_rows) >= page_limit
        columns = visible_columns_for(table_name, list(view.display_columns))
        if not columns and rows:
            columns = visible_columns_for(table_name, list(rows[0].keys()))[:10]

        if view.kind == "grouped_list" and not self._is_gallery_drill():
            self.stack.setCurrentIndex(self._page_index["grouped_list"])
            self.grouped_view.set_title(view.label)
            group_col = view.group_column or "Data"
            title_col = view.title_column or (columns[0] if columns else "Nome")
            # fallback group column if missing in data
            if rows and group_col not in rows[0]:
                for candidate in ("Data prevista", "Data/Hora", "CampoLivre2", "Data"):
                    if candidate in rows[0]:
                        group_col = candidate
                        break
            filter_columns = self.controller.filter_columns_for(table_name)
            if not filter_columns and rows:
                from app.services.appsheet.table_views import filter_columns_for

                filter_columns = filter_columns_for(
                    table_name,
                    [k for k in rows[0].keys() if not str(k).startswith("_")],
                )
            table = self.controller.get_table(table_name)
            self.grouped_view.set_rows(
                rows,
                group_column=group_col,
                title_column=title_col,
                filter_columns=filter_columns,
                table_def=table,
            )
        else:
            self.stack.setCurrentIndex(self._page_index["table"])
            title = table_name if self._is_gallery_drill() else view.label
            self.table_view.set_title(title)
            self.table_view.set_refresh_action(table_name)
            table = self.controller.get_table(table_name)
            filter_columns = self.controller.filter_columns_for(table_name)
            if not filter_columns and rows:
                from app.services.appsheet.table_views import filter_columns_for

                filter_columns = filter_columns_for(
                    table_name,
                    [k for k in rows[0].keys() if not str(k).startswith("_")],
                )
            self.table_view.set_rows(
                rows,
                columns,
                table_def=table,
                filter_columns=filter_columns,
                server_filtered=server_filtered,
                has_more=self._list_has_more,
                page_size=page_limit,
            )

        cached = self.controller.has_local_data(table_name)
        suffix = self.controller.backend_name().upper() if cached else "sem dados"
        more = " · ha mais" if self._list_has_more else ""
        self.status_label.setText(f"{len(rows)} · {suffix}{more}")

    def _show_table_filter_prompt(
        self,
        view: AppSheetView,
        *,
        table_name: str | None = None,
    ):
        self._reset_list_pagination()
        table_name = table_name or view.table
        title = table_name if self._is_gallery_drill() else view.label
        if view.kind == "grouped_list" and not self._is_gallery_drill():
            self.stack.setCurrentIndex(self._page_index["grouped_list"])
            self.grouped_view.set_title(view.label)
            self.grouped_view.set_rows([], group_column="", title_column="")
        else:
            self.stack.setCurrentIndex(self._page_index["table"])
            self.table_view.set_title(title)
            self.table_view.set_refresh_action(table_name)
            table = self.controller.get_table(table_name) if table_name else None
            self.table_view.set_rows(
                [],
                visible_columns_for(table_name, list(view.display_columns)),
                table_def=table,
                filter_columns=[],
                has_more=False,
            )
        self.status_label.setText(
            "Abra Filtros → Aplicar para carregar somente os registros necessários."
            if str(table_name or "") in ADVANCED_FILTER_TABLES
            else "Defina um filtro e consulte somente os registros necessários."
        )

    def _is_gallery_drill(self) -> bool:
        return bool(
            self._current_view
            and self._current_view.kind == "gallery"
            and self._drill_table
        )

    def _open_gallery_target(self, table_name: str, label: str):
        if not self._current_view:
            return
        self.search.setPlaceholderText(f"Filtrar {label}")
        self.table_view.set_inventory_mode(False)
        self.table_view.set_advanced_filter_table(table_name)
        self._configure_header_for_table(table_name)
        if table_name in ADVANCED_FILTER_TABLES:
            self._ensure_advanced_filter_options(table_name)
            self._drill_table = table_name
            self._show_table_filter_prompt(self._current_view, table_name=table_name)
            return
        self._load_table_view(self._current_view, table_override=table_name)

    def _apply_search(self):
        if not self._current_view:
            return
        table_name = self._drill_table or self._current_view.table
        uses_advanced = str(table_name or "") in ADVANCED_FILTER_TABLES
        panel = self.table_view.active_filter_panel() if uses_advanced else None
        has_filters = bool(
            panel is not None
            and panel._has_active_filters(panel.selected_filters() or {})
        )
        if not self.search.text().strip() and not has_filters:
            self._show_table_filter_prompt(
                self._current_view,
                table_name=self._drill_table,
            )
            return
        if self._current_view.kind == "home":
            return
        if self._current_view.kind in {"table", "grouped_list"} or self._is_gallery_drill():
            self._load_table_view(
                self._current_view,
                table_override=self._drill_table,
            )

    def _load_from_advanced_filters(self):
        """Aplicar filtros consulta no Neon (tabelas grandes) ou carrega e filtra na UI."""
        if not self._current_view:
            return
        table_name = self._drill_table or self._current_view.table
        if str(table_name or "") not in ADVANCED_FILTER_TABLES:
            return
        panel = self.table_view.active_filter_panel()
        search = self.search.text().strip()
        if panel is None or (
            not search and not panel._has_active_filters(panel.selected_filters() or {})
        ):
            self._show_table_filter_prompt(self._current_view, table_name=table_name)
            return
        self._load_table_view(self._current_view, table_override=table_name)

    def _load_inventory_from_filters(self):
        """Compatibilidade com chamadas antigas do estoque."""
        self._load_from_advanced_filters()

    def _sync_current_view(self):
        if not self._current_view:
            return
        if not self.controller.is_configured():
            QMessageBox.warning(self, "Terminal", "Backend de dados não configurado.")
            return
        if not self._start_worker_safe():
            return

        tables = sync_tables_for_view(self._current_view)
        if self._drill_table and self._drill_table not in tables:
            tables = [self._drill_table]
        if not tables:
            QMessageBox.information(self, "Terminal", "Nenhuma tabela para atualizar.")
            return

        self.status_label.setText(f"Atualizando {self.controller.backend_name().upper()}...")
        self.sync_button.setEnabled(False)

        def operation():
            return self.controller.service.sync_tables(tables)

        self._worker = AppSheetWorker(operation, parent=self)
        self._worker.succeeded.connect(self._on_sync_done)
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _on_sync_done(self, _meta):
        self.sync_button.setEnabled(True)
        self.status_label.setText("Atualizado")
        if self._current_view and self._current_view.kind == "home":
            self.home_page._show_filter_prompt()
        elif self._current_view and self._current_view.kind == "calendar":
            self.programacoes_page.refresh(sync_remote=False)
        elif self._current_view:
            if self.search.text().strip():
                self._load_table_view(
                    self._current_view,
                    table_override=self._drill_table,
                )
            else:
                self._show_table_filter_prompt(
                    self._current_view,
                    table_name=self._drill_table,
                )

    def _active_table_name(self) -> str | None:
        if self._drill_table:
            return self._drill_table
        if self._current_view and self._current_view.table:
            return self._current_view.table
        return None

    def _open_detail(self, record: dict):
        table_name = self._active_table_name()
        if not table_name:
            return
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
        dialog.edit_requested.connect(lambda r=record: self._edit_record(r))
        dialog.add_invoice_requested.connect(
            lambda r=record, d=dialog: self._add_transport_invoice(
                r, on_success=d.refresh_data
            )
        )
        dialog.refresh_requested.connect(
            lambda r=record, d=dialog: self._refresh_transport_detail(r, d)
        )
        dialog.add_photo_requested.connect(
            lambda r=record, d=dialog: self._add_transport_photo(r, d)
        )
        dialog.delete_photo_requested.connect(
            lambda photo, d=dialog: self._delete_transport_photo(photo, d)
        )
        dialog.add_related_requested.connect(
            lambda ref, source, d=dialog: self._add_related_record(
                ref.target_table,
                source,
                on_success=d.refresh_data,
            )
        )
        dialog.edit_related_requested.connect(
            lambda target_table, row, d=dialog: self._edit_specific_record(
                target_table,
                row,
                on_success=d.refresh_data,
            )
        )
        dialog.delete_related_requested.connect(
            lambda target_table, row, d=dialog: self._delete_related_record(
                target_table,
                row,
                on_success=d.refresh_data,
            )
        )
        dialog.related_detail_requested.connect(self._open_specific_detail)
        dialog.schedule_stage_requested.connect(
            lambda agendamento, stage, d=dialog, t=table_name: self._register_schedule_stage(
                agendamento,
                stage,
                detail_table=t,
                on_success=d.refresh_data,
            )
        )
        dialog.export_checklist_pdf_requested.connect(
            lambda r=record, name=table_name: self._export_detail_checklist_pdf(name, r)
        )
        self._connect_programacao_detail_actions(dialog, table_name, record)
        dialog.exec()

    def _open_specific_detail(self, table_name: str, record: dict):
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
        dialog.edit_requested.connect(
            lambda r=record, t=table_name, d=dialog: self._edit_specific_record(
                t,
                r,
                on_success=d.refresh_data,
            )
        )
        dialog.add_invoice_requested.connect(
            lambda r=record, d=dialog: self._add_transport_invoice(
                r, on_success=d.refresh_data
            )
        )
        dialog.refresh_requested.connect(
            lambda r=record, d=dialog: self._refresh_transport_detail(r, d)
        )
        dialog.add_photo_requested.connect(
            lambda r=record, d=dialog: self._add_transport_photo(r, d)
        )
        dialog.delete_photo_requested.connect(
            lambda photo, d=dialog: self._delete_transport_photo(photo, d)
        )
        dialog.add_related_requested.connect(
            lambda ref, source, d=dialog: self._add_related_record(
                ref.target_table,
                source,
                on_success=d.refresh_data,
            )
        )
        dialog.edit_related_requested.connect(
            lambda target_table, row, d=dialog: self._edit_specific_record(
                target_table,
                row,
                on_success=d.refresh_data,
            )
        )
        dialog.delete_related_requested.connect(
            lambda target_table, row, d=dialog: self._delete_related_record(
                target_table,
                row,
                on_success=d.refresh_data,
            )
        )
        dialog.related_detail_requested.connect(self._open_specific_detail)
        dialog.schedule_stage_requested.connect(
            lambda agendamento, stage, d=dialog, t=table_name: self._register_schedule_stage(
                agendamento,
                stage,
                detail_table=t,
                on_success=d.refresh_data,
            )
        )
        dialog.export_checklist_pdf_requested.connect(
            lambda r=record, name=table_name: self._export_detail_checklist_pdf(name, r)
        )
        self._connect_programacao_detail_actions(dialog, table_name, record)
        dialog.exec()

    def _connect_programacao_detail_actions(self, dialog: TerminalDetailDialog, table_name: str, record: dict):
        if table_name not in {"Programações"}:
            return
        dialog.loading_allocation_requested.connect(self._open_loading_allocation)
        dialog.alter_loading_requested.connect(self._open_loading_allocation_for_transport)
        dialog.release_loading_schedule_requested.connect(
            lambda prog, transport, d=dialog: self._release_loading_for_schedule(
                prog, transport, on_success=d.refresh_data
            )
        )
        dialog.unrelease_loading_schedule_requested.connect(
            lambda prog, transport, d=dialog: self._unrelease_loading_for_schedule(
                prog, transport, on_success=d.refresh_data
            )
        )
        dialog.delete_requested.connect(
            lambda r=record, d=dialog: self._delete_programacao_record(
                r,
                on_success=d.refresh_data,
            )
        )

    def _open_loading_allocation(self, programacao: dict):
        self._open_loading_allocation_for_transport(programacao, None)

    def _open_loading_allocation_for_transport(self, programacao: dict, transport: dict | None):
        try:
            dialog = LoadingAllocationDialog(
                self.controller,
                programacao,
                parent=self,
                transport=transport,
            )
            dialog.exec()
        except Exception as error:  # noqa: BLE001 - apresentado ao usuario
            QMessageBox.critical(self, "Montagem de carga", str(error))
            return
        self._reload_after_mutation()

    def _release_loading_for_schedule(self, programacao: dict, transport: dict, on_success=None):
        from app.ui.pages.cargas_disponiveis_page import prompt_release_for_scheduling

        details = prompt_release_for_scheduling(self, self.controller)
        if details is None:
            return
        initial, transportadora = details
        try:
            updated = self.controller.release_loading_transport_for_scheduling(
                transport,
                initial,
                transportadora=transportadora,
            )
        except Exception as error:  # noqa: BLE001
            QMessageBox.critical(self, "Disponibilizar", str(error))
            return
        QMessageBox.information(
            self,
            "Disponibilizar",
            (
                f"Carga {updated.get('NumeroTransporte') or updated.get('TransporteId')} "
                "disponibilizada.\n"
                "Na Agenda Home, abra Pendentes de agendamento para escolher a janela."
            ),
        )
        if callable(on_success):
            on_success()
        self._reload_after_mutation()

    def _unrelease_loading_for_schedule(self, programacao: dict, transport: dict, on_success=None):
        number = (
            transport.get("NumeroTransporte")
            or transport.get("TransporteId")
            or "esta carga"
        )
        answer = QMessageBox.question(
            self,
            "Indisponibilizar",
            (
                f"Remover a carga {number} da fila de agendamento?\n"
                "Ela voltara para Separada fisicamente."
            ),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return
        try:
            self.controller.unrelease_loading_transport_from_scheduling(transport)
        except Exception as error:  # noqa: BLE001
            QMessageBox.critical(self, "Indisponibilizar", str(error))
            return
        QMessageBox.information(
            self,
            "Indisponibilizar",
            "Carga indisponibilizada. Ela aguarda nova disponibilizacao.",
        )
        if callable(on_success):
            on_success()
        self._reload_after_mutation()

    def _delete_programacao_record(self, record: dict, on_success=None):
        title = (
            record.get("Nome Cliente")
            or record.get("Cliente")
            or record.get("Chave")
            or "esta programação"
        )
        answer = QMessageBox.question(
            self,
            "Excluir programação",
            (
                f"Excluir {title} e todos os seus filhos?\n\n"
                "Esta ação remove materiais, transportes da programação e eventos vinculados aos transportes."
            ),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes or not self._start_worker_safe():
            return

        self._worker = AppSheetWorker(
            lambda: self.controller.delete_programacao(record),
            parent=self,
        )

        def completed(_result):
            self._reload_after_mutation()
            if callable(on_success):
                on_success()

        self._worker.succeeded.connect(completed)
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _export_detail_checklist_pdf(self, table_name: str, record: dict):
        if table_name in OPERATIONAL_CHECKLIST_TABLES:
            try:
                path = self.controller.export_operational_checklist_pdf(table_name, record)
                QMessageBox.information(self, "Checklist PDF", f"PDF gerado:\n{path}")
            except Exception as error:
                QMessageBox.critical(self, "Checklist PDF", str(error))
            return
        self._export_transport_checklist_pdf(record)

    def _export_transport_checklist_pdf(self, transport: dict):
        try:
            path = self.controller.export_transport_checklist_pdf(transport)
            QMessageBox.information(self, "Checklist PDF", f"PDF gerado:\n{path}")
        except Exception as error:
            QMessageBox.critical(self, "Checklist PDF", str(error))

    def _add_transport_invoice(self, transport: dict, on_success=None):
        sap_settings = self.controller.config.get("sap_terminal_api", {}) or {}
        sap_homologation = (
            bool(sap_settings.get("enabled", False))
            and str(sap_settings.get("environment") or "homologacao").strip().casefold()
            == "homologacao"
            and str(transport.get("TipoOperacao") or "").strip().casefold() == "descarga"
        )
        key, accepted = QInputDialog.getText(
            self,
            "Inserir NF-e",
            "Informe o numero da NF-e:"
            if sap_homologation
            else "Leia ou informe a chave de acesso da NF-e:",
        )
        if not accepted:
            return
        key = "".join(char for char in key if char.isdigit())
        if sap_homologation:
            if not key:
                QMessageBox.warning(self, "NF-e", "Informe o numero da NF-e.")
                return
        elif len(key) != 44:
            QMessageBox.warning(self, "NF-e", "A chave deve conter 44 digitos.")
            return
        certificate_password = environment_certificate_password(self.controller.config)
        sefaz = distribution_settings(self.controller.config)
        certificate_path = sefaz.get("certificate_path") or self.controller.config.get(
            "certificate_path", ""
        )
        if (
            not sap_homologation
            and bool(sefaz.get("enabled", True))
            and certificate_path
            and not certificate_password
        ):
            certificate_password, accepted = QInputDialog.getText(
                self,
                "Certificado digital",
                "Digite a senha do certificado A1 para baixar o XML na SEFAZ:",
                QLineEdit.EchoMode.Password,
            )
            if not accepted:
                return
        if not self._start_worker_safe():
            return

        def operation():
            return self.controller.import_transport_invoice(
                transport, key, certificate_password
            )

        self._worker = AppSheetWorker(operation, parent=self)
        def completed(_result):
            self._reload_after_mutation()
            if callable(on_success):
                on_success()

        self._worker.succeeded.connect(completed)
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _refresh_transport_detail(
        self,
        transport: dict,
        dialog: TerminalDetailDialog,
        source: str = "both",
    ):
        if not self._start_worker_safe():
            return

        def operation():
            if source == "sap":
                return self.controller.consult_transport_invoices_on_sap(transport)
            if source == "xml":
                return self.controller.refresh_transport_invoices_from_xml(transport)
            return self.controller.sync_transport_detail(transport)

        self._worker = AppSheetWorker(operation, parent=self)
        self._worker.succeeded.connect(
            lambda result: self._on_transport_refresh_done(result, dialog)
        )
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _on_transport_refresh_done(self, result, dialog):
        dialog.refresh_data(result.get("transport") if isinstance(result, dict) else result)
        self._show_table_refresh_result(result)

    def _add_transport_photo(self, transport: dict, dialog: TerminalDetailDialog):
        path, _selected_filter = QFileDialog.getOpenFileName(
            self,
            "Adicionar registro fotográfico",
            "",
            "Arquivos de imagem (*.jpg *.jpeg *.png *.webp *.bmp)",
        )
        if not path:
            return
        description, accepted = QInputDialog.getText(
            self,
            "Registro fotográfico",
            "Descrição da imagem (opcional):",
        )
        if not accepted or not self._start_worker_safe():
            return
        self._worker = AppSheetWorker(
            lambda: self.controller.add_transport_photo(transport, path, description),
            parent=self,
        )
        self._worker.succeeded.connect(lambda _result: dialog.refresh_data())
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _delete_transport_photo(self, photo: dict, dialog: TerminalDetailDialog):
        answer = QMessageBox.question(
            self,
            "Excluir registro fotográfico",
            "Excluir o registro fotográfico selecionado?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes or not self._start_worker_safe():
            return
        self._worker = AppSheetWorker(
            lambda: self.controller.delete_transport_photo(photo), parent=self
        )
        self._worker.succeeded.connect(lambda _result: dialog.refresh_data())
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _delete_related_record(self, table_name: str, record: dict, on_success=None):
        answer = QMessageBox.question(
            self,
            "Excluir registro",
            f"Excluir o registro selecionado de '{table_name}'?",
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes or not self._start_worker_safe():
            return
        self._worker = AppSheetWorker(
            lambda: self.controller.delete_rows(table_name, [record]),
            parent=self,
        )
        self._worker.succeeded.connect(
            lambda _r: self._after_specific_mutation(on_success)
        )
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _edit_record(self, record: dict):
        table_name = self._active_table_name()
        if not table_name:
            return
        self._edit_specific_record(table_name, record)

    def _edit_specific_record(self, table_name: str, record: dict, on_success=None):
        table = self.controller.get_table(table_name)
        if table is None:
            return
        dialog = TerminalRecordDialog(
            table,
            record=record,
            parent=self,
            formula_engine=self.controller.formula_engine,
            ref_options_loader=self.controller.ref_options,
        )
        if dialog.exec() != QDialog.Accepted:
            return
        if not self._start_worker_safe():
            return

        def operation():
            return self.controller.edit_rows(table_name, [dialog.values()])

        self._worker = AppSheetWorker(operation, parent=self)
        self._worker.succeeded.connect(
            lambda _r: self._after_specific_mutation(on_success)
        )
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _add_related_record(self, table_name: str, parent_record: dict, on_success=None):
        if table_name == "Imagens":
            self._add_lot_event_image(parent_record)
            if callable(on_success):
                on_success()
            else:
                self._reload_after_mutation()
            return
        table = self.controller.get_table(table_name)
        if table is None:
            return
        initial = self.controller.related_initial_values(table_name, parent_record)
        dialog = TerminalRecordDialog(
            table,
            initial_values=initial,
            parent=self,
            prepare_new_row=self.controller.prepare_new_row,
            formula_engine=self.controller.formula_engine,
            ref_options_loader=self.controller.ref_options,
        )
        if dialog.exec() != QDialog.Accepted:
            return
        if not self._start_worker_safe():
            return

        self._worker = AppSheetWorker(
            lambda: self.controller.add_rows(table_name, [dialog.values()]),
            parent=self,
        )
        self._worker.succeeded.connect(
            lambda _r: self._after_specific_mutation(on_success)
        )
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _after_specific_mutation(self, on_success=None):
        if callable(on_success):
            on_success()
            return
        self._reload_after_mutation()

    def _register_schedule_stage(
        self,
        agendamento: dict,
        stage: str,
        *,
        detail_table: str = "",
        on_success=None,
    ):
        if not self._start_worker_safe():
            return
        self._worker = AppSheetWorker(
            lambda: self.controller.register_appointment_stage(agendamento, stage),
            parent=self,
        )

        def completed(result):
            if callable(on_success):
                if (
                    detail_table == "Agendamentos"
                    and isinstance(result, dict)
                    and result.get("agendamento")
                ):
                    on_success(result.get("agendamento"))
                else:
                    on_success()
            else:
                self._reload_after_mutation()
            QMessageBox.information(self, "Agendamento", "Etapa registrada.")

        self._worker.succeeded.connect(completed)
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _add_record(self):
        table_name = self._active_table_name()
        if not table_name:
            return
        table = self.controller.get_table(table_name)
        if table is None:
            return
        dialog = TerminalRecordDialog(
            table,
            parent=self,
            prepare_new_row=self.controller.prepare_new_row,
            formula_engine=self.controller.formula_engine,
            ref_options_loader=self.controller.ref_options,
        )
        if dialog.exec() != QDialog.Accepted:
            return
        if not self._start_worker_safe():
            return

        def operation():
            return self.controller.add_rows(table_name, [dialog.values()])

        self._worker = AppSheetWorker(operation, parent=self)
        self._worker.succeeded.connect(lambda _r: self._reload_after_mutation())
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _add_inventory_event(self, action: str):
        if action == "import_sap":
            self._import_sap_lotes_spreadsheet()
            return
        event_type_by_action = {
            "entry": "Entrada",
            "exit": "Saida",
            "anomaly": "Anomalia",
            "reclass": "Reclassificação",
            "movement": "Movimentacao",
        }
        event_type = event_type_by_action.get(action)
        if not event_type:
            return
        table_name = "Eventos do Lote"
        table = self.controller.get_table(table_name)
        if table is None:
            QMessageBox.warning(self, "Estoque", f"Tabela '{table_name}' não encontrada.")
            return
        selected = self.table_view.selected_record() or {}
        lot = str(selected.get("Lote") or "").strip()
        initial = {"Tipo Evento": event_type}
        if lot:
            for column in ("Lote", "Lotes", "LoteColetado", "LoteRef"):
                if table.column(column) is not None:
                    initial[column] = lot
                    break
            sap_ref = str(selected.get("SapRef") or selected.get("Row Id") or "").strip()
            if sap_ref and table.column("SapRef") is not None:
                initial["SapRef"] = sap_ref
        dialog = TerminalRecordDialog(
            table,
            initial_values=initial,
            parent=self,
            prepare_new_row=self.controller.prepare_new_row,
            formula_engine=self.controller.formula_engine,
            ref_options_loader=self.controller.ref_options,
        )
        if dialog.exec() != QDialog.Accepted or not self._start_worker_safe():
            return

        values = dialog.values()

        def operation():
            return self.controller.register_lot_event(values)

        self._worker = AppSheetWorker(operation, parent=self)
        self._worker.succeeded.connect(
            lambda event: self._after_inventory_event_saved(event, event_type)
        )
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _import_sap_lotes_spreadsheet(self):
        path, _selected = QFileDialog.getOpenFileName(
            self,
            "Importar planilha SAP (Registros)",
            "",
            "Planilhas Excel (*.xlsx *.xlsm);;Todos os arquivos (*.*)",
        )
        if not path:
            return
        if not self._start_worker_safe():
            return

        def operation():
            return self.controller.import_sap_lotes_spreadsheet(path)

        self._worker = AppSheetWorker(operation, parent=self)
        self._worker.succeeded.connect(self._on_sap_lotes_import_succeeded)
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _on_sap_lotes_import_succeeded(self, result):
        payload = result if isinstance(result, dict) else {}
        summary = (
            f"Linhas lidas: {payload.get('rows_read', 0)}\n"
            f"Lotes novos: {payload.get('lotes_added', 0)}\n"
            f"Lotes atualizados: {payload.get('lotes_updated', 0)}\n"
            f"Notas Fiscais novas: {payload.get('nfs_added', 0)}\n"
            f"Notas Fiscais atualizadas: {payload.get('nfs_updated', 0)}\n"
            f"Historico NF do lote novos: {payload.get('lote_nf_links_added', 0)}\n"
            f"Historico NF do lote atualizados: {payload.get('lote_nf_links_updated', 0)}\n"
            f"Vinculos Transportes do Lote novos: {payload.get('links_added', 0)}\n"
            f"Vinculos atualizados: {payload.get('links_updated', 0)}\n"
            f"Transportes de descarga encontrados: {payload.get('transports_matched', 0)}"
        )
        QMessageBox.information(
            self,
            "Importacao SAP",
            "Planilha importada para Lotes Operacionais.\n\n" + summary,
        )
        if self._current_view:
            if self._is_gallery_drill():
                self._load_table_view(self._current_view, table_override=self._drill_table)
            else:
                self._show_view(self._current_view)

    def _after_inventory_event_saved(self, event, event_type: str):
        event = event if isinstance(event, dict) else {}
        if event_type == "Reclassificação":
            event = self._prompt_reclassificacao_lote_change(event)
        if event_type in {"Anomalia", "Reclassificação"}:
            self._collect_event_images(event)
        self._reload_after_mutation()

    def _prompt_reclassificacao_lote_change(self, event: dict) -> dict:
        if not isinstance(event, dict) or not event:
            return event
        original = str(event.get("Lote") or event.get("Lotes") or "").strip()
        answer = QMessageBox.question(
            self,
            "Reclassificação",
            "Houve alteração do número do lote?"
            + (f"\n\nLote atual: {original}" if original else ""),
            QMessageBox.Yes | QMessageBox.No,
            QMessageBox.No,
        )
        if answer != QMessageBox.Yes:
            return event
        novo_lote, accepted = QInputDialog.getText(
            self,
            "Novo lote",
            "Informe o novo número do lote:",
            text="",
        )
        if not accepted:
            return event
        novo_lote = str(novo_lote or "").strip()
        if not novo_lote:
            QMessageBox.warning(self, "Reclassificação", "Informe o novo lote.")
            return event
        if original and novo_lote == original:
            QMessageBox.information(
                self,
                "Reclassificação",
                "O novo lote e igual ao atual. Nenhuma alteracao foi feita em Lotes Operacionais.",
            )
            return event
        try:
            result = self.controller.apply_reclassificacao_lote_change(event, novo_lote)
        except Exception as exc:
            QMessageBox.warning(self, "Reclassificação", str(exc))
            return event
        updated = result.get("event") if isinstance(result, dict) else None
        QMessageBox.information(
            self,
            "Reclassificação",
            f"Lote atualizado em Lotes Operacionais:\n{original} → {novo_lote}",
        )
        return updated if isinstance(updated, dict) else event

    def _collect_event_images(self, event: dict):
        if not isinstance(event, dict) or not event:
            return
        tipo = str(event.get("Tipo Evento") or event.get("TipoEvento") or "").strip()
        while True:
            answer = QMessageBox.question(
                self,
                "Imagens do evento",
                "Adicionar imagem a este evento?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes,
            )
            if answer != QMessageBox.Yes:
                break
            path, _selected_filter = QFileDialog.getOpenFileName(
                self,
                "Selecionar imagem",
                "",
                "Arquivos de imagem (*.jpg *.jpeg *.png *.webp *.bmp)",
            )
            if not path:
                continue
            tipo_anomalia = ""
            if tipo.casefold().startswith("anom"):
                tipo_anomalia, accepted = QInputDialog.getItem(
                    self,
                    "Tipo de anomalia",
                    "Tipo de anomalia:",
                    list(TIPOS_ANOMALIA),
                    0,
                    False,
                )
                if not accepted:
                    continue
                if not str(tipo_anomalia or "").strip():
                    QMessageBox.warning(
                        self, "Imagens", "Informe o tipo de anomalia para a evidencia."
                    )
                    continue
            description, accepted = QInputDialog.getText(
                self,
                "Imagens",
                "Descrição da imagem (opcional):",
            )
            if not accepted:
                continue
            try:
                self.controller.add_lot_event_image(
                    event,
                    path,
                    tipo_anomalia=tipo_anomalia,
                    description=description,
                )
            except Exception as exc:
                QMessageBox.warning(self, "Imagens", str(exc))
                break

    def _add_lot_event_image(self, parent_record: dict):
        event = dict(parent_record or {})
        if not str(event.get("EventoId") or "").strip():
            choices = ["Anomalia", "Reclassificação"]
            tipo, accepted = QInputDialog.getItem(
                self,
                "Imagens",
                "Tipo de evento:",
                choices,
                0,
                False,
            )
            if not accepted:
                return
            table = self.controller.get_table("Eventos do Lote")
            if table is None:
                QMessageBox.warning(self, "Imagens", "Tabela Eventos do Lote não encontrada.")
                return
            initial = {
                "Tipo Evento": tipo,
                "Lote": str(parent_record.get("Lote") or "").strip(),
                "SapRef": str(
                    parent_record.get("Row Id") or parent_record.get("SapRef") or ""
                ).strip(),
            }
            record_dialog = TerminalRecordDialog(
                table,
                initial_values=initial,
                parent=self,
                prepare_new_row=self.controller.prepare_new_row,
                formula_engine=self.controller.formula_engine,
                ref_options_loader=self.controller.ref_options,
            )
            if record_dialog.exec() != QDialog.Accepted:
                return
            try:
                event = self.controller.register_lot_event(record_dialog.values())
            except Exception as exc:
                QMessageBox.warning(self, "Imagens", str(exc))
                return
            if tipo == "Reclassificação":
                event = self._prompt_reclassificacao_lote_change(event)
        self._collect_event_images(event)

    def _refresh_table_row(self, table_name: str, row: dict):
        source = "both"
        if table_name in {"Notas Fiscais Transporte"}:
            selected_source = self._select_invoice_refresh_source()
            if not selected_source:
                return
            source = selected_source
        if not self._start_worker_safe():
            return

        def operation():
            if table_name in {"Notas Fiscais Transporte"}:
                return self.controller.refresh_invoice_from_table(table_name, row, source=source)
            if table_name in {"Lotes Operacionais"}:
                return self.controller.refresh_lot_from_table(table_name, row)
            raise ValueError("Esta tabela nao possui atualizacao automatica por linha.")

        self.status_label.setText("Atualizando linha...")
        self._worker = AppSheetWorker(operation, parent=self)
        self._worker.succeeded.connect(self._on_table_row_refresh_done)
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _on_table_row_refresh_done(self, result):
        self._show_table_refresh_result(result)
        if self._current_view:
            if self._is_gallery_drill():
                self._load_table_view(self._current_view, table_override=self._drill_table)
            else:
                self._show_view(self._current_view)

    def _show_table_refresh_result(self, result):
        if not isinstance(result, dict):
            QMessageBox.information(self, "Atualizar", "Atualizacao concluida.")
            return
        rows = result.get("sap_rows") or []
        errors = result.get("sap_errors") or []
        ok_count = sum(1 for row in rows if getattr(row, "ok", False))
        action = str(result.get("sap_action") or "Atualizacao")
        details = []
        if rows:
            details.append(f"SAP: {ok_count}/{len(rows)} linha(s) OK")
        if result.get("xml_updated"):
            xml_count = result.get("xml_updated_count")
            details.append(
                f"XML atualizado: {xml_count}" if xml_count is not None else "XML atualizado"
            )
        if result.get("lots"):
            details.append(f"Lotes atualizados: {len(result.get('lots') or [])}")
        if errors:
            details.append(f"Erros: {len(errors)}")
        QMessageBox.information(
            self,
            "Atualizar",
            f"{action} concluida." + (f"\n{'; '.join(details)}" if details else ""),
        )

    def _select_invoice_refresh_source(self) -> str | None:
        value, accepted = QInputDialog.getItem(
            self,
            "Atualizar NF",
            "Atualizar por:",
            ["Pelo SAP", "Pelo XML", "SAP e XML"],
            0,
            False,
        )
        if not accepted:
            return None
        return {
            "Pelo SAP": "sap",
            "Pelo XML": "xml",
            "SAP e XML": "both",
        }.get(value, "sap")

    def _ensure_inventory_filter_options(self):
        self._ensure_advanced_filter_options("Estoque Atual")

    def _ensure_advanced_filter_options(self, table_name: str):
        table = str(table_name or "").strip()
        if table not in ADVANCED_FILTER_TABLES:
            return

        defaults = self._default_filter_options(table)
        cached = None
        try:
            cached = self.controller.advanced_filter_options_cached(table)
        except Exception:
            cached = None
        if cached:
            self.table_view.set_advanced_filter_options(table, cached)
            return

        self.table_view.set_advanced_filter_options(table, defaults)
        worker = self._filter_options_workers.get(table)
        if worker is not None and worker.isRunning():
            return

        def operation(target=table):
            return self.controller.advanced_filter_options(target)

        worker = AppSheetWorker(operation, parent=self)
        self._filter_options_workers[table] = worker
        worker.succeeded.connect(
            lambda options, t=table: self._on_advanced_filter_options_loaded(t, options)
        )
        worker.failed.connect(
            lambda _message, t=table, d=defaults: self.table_view.set_advanced_filter_options(
                t, d
            )
        )
        worker.finished_safe.connect(
            lambda *_args, t=table: self._on_filter_options_worker_finished(t)
        )
        worker.start()

        if table == "Estoque Atual":
            self._inventory_options_worker = worker

    def _default_filter_options(self, table_name: str) -> dict:
        if table_name == "Estoque Atual":
            return {
                "status_fiscal": ["AG", "RE"],
                "status_operacional": ["Expedido", "NOK", "OK", "SAP"],
                "clientes": [],
                "materiais": [],
                "descricoes": [],
            }
        if table_name == "Clientes":
            return {"clientes": [], "cidades": [], "ufs": []}
        if table_name == "Motoristas":
            return {"nomes": [], "empresas": [], "situacoes": []}
        if table_name == "Transportes Terminal":
            return {
                "status": [],
                "operacoes": [],
                "transportadoras": [],
                "destinos": [],
                "motoristas": [],
            }
        if table_name == "Eventos do Lote":
            return {
                "tipos_evento": [],
                "status": [],
                "origens": [],
                "localizacoes": [],
            }
        if table_name == "Transportadores":
            return {"nomes": [], "municipios": [], "ufs": []}
        if table_name == "Transportes":
            return {
                "tipos_operacao": [],
                "status": [],
                "transportadoras": [],
                "destinos": [],
                "motoristas": [],
            }
        if table_name == "Veiculos":
            return {
                "tipos": [],
                "marcas": [],
                "status": [],
                "proprietarios": [],
                "carrocerias": [],
            }
        if table_name in {
            "Checklist Normalizado",
            "Checklist Entrada Operacional",
            "Checklist Saida Operacional",
            "Checklist Veiculo Operacional",
        }:
            return {
                "tipos": [],
                "status": [],
                "resultados": [],
                "responsaveis": [],
            }
        # Padrao Estoque Atual (AmbShell / generico)
        return {"status": [], "prioridades": [], "responsaveis": []}

    def _on_inventory_filter_options_loaded(self, options):
        self._on_advanced_filter_options_loaded("Estoque Atual", options)

    def _on_advanced_filter_options_loaded(self, table_name: str, options):
        active = self._drill_table or (
            self._current_view.table if self._current_view else None
        )
        if str(active or "") == table_name:
            self.table_view.set_advanced_filter_options(table_name, options or {})

    def _on_inventory_options_worker_finished(self):
        self._on_filter_options_worker_finished("Estoque Atual")

    def _on_filter_options_worker_finished(self, table_name: str):
        worker = self._filter_options_workers.pop(table_name, None)
        if worker is not None:
            worker.deleteLater()
        if table_name == "Estoque Atual" and self._inventory_options_worker is worker:
            self._inventory_options_worker = None

    def _reload_after_mutation(self):
        QMessageBox.information(self, "Terminal", "Registro salvo.")
        if self._current_view:
            if self._is_gallery_drill():
                self._load_table_view(self._current_view, table_override=self._drill_table)
            else:
                self._show_view(self._current_view)

    def _start_worker_safe(self) -> bool:
        if self._worker is not None and self._worker.isRunning():
            QMessageBox.information(self, "Terminal", "Aguarde a operação atual.")
            return False
        return True

    def _on_worker_finished(self):
        worker = self.sender()
        if worker is not None:
            worker.deleteLater()
        if self._worker is worker:
            self._worker = None
        self.sync_button.setEnabled(True)

    def _on_failed(self, message: str):
        self.sync_button.setEnabled(True)
        self.status_label.setText("Erro")
        QMessageBox.critical(self, "Terminal", message)
