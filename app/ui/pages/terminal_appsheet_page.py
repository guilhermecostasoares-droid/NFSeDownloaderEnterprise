"""Shell Terminal estilo AppSheet: header + rail de views + conteúdo."""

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
from app.services.sefaz_nfe_distribution_service import (
    distribution_settings,
    environment_certificate_password,
)
from app.ui.pages.appsheet_view_widgets import (
    AppSheetGalleryView,
    AppSheetGroupedListView,
    AppSheetPlaceholderView,
    AppSheetTableView,
)
from app.ui.pages.terminal_detail_dialog import TerminalDetailDialog
from app.ui.pages.terminal_programacoes_page import TerminalProgramacoesPage
from app.ui.pages.terminal_record_dialog import TerminalRecordDialog
from app.ui.pages.terminal_schedule_page import TerminalSchedulePage
from app.ui.workers.appsheet_worker import AppSheetWorker


class TerminalAppSheetPage(QWidget):
    """UX principal do Terminal espelhando o AppSheet TSGJML-Terminal."""

    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self._worker = None
        self._current_view: AppSheetView | None = None
        self._drill_table: str | None = None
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

        self.rail_toggle = QPushButton("Menu")
        self.rail_toggle.setObjectName("SecondaryButton")
        self.rail_toggle.setToolTip("Exibir ou ocultar as telas do Terminal")
        self.rail_toggle.clicked.connect(self._toggle_rail)
        header_layout.addWidget(self.rail_toggle)

        brand = QLabel("TSGJML - Terminal")
        brand.setObjectName("AppSheetBrand")
        header_layout.addWidget(brand)

        self.search = QLineEdit()
        self.search.setObjectName("AppSheetSearch")
        self.search.setPlaceholderText("Procurar Home")
        self.search.returnPressed.connect(self._apply_search)
        header_layout.addWidget(self.search, 1)

        self.sync_button = QPushButton("Atualizar SQLite")
        self.sync_button.setObjectName("AppSheetPrimaryButton")
        self.sync_button.clicked.connect(self._sync_current_view)
        header_layout.addWidget(self.sync_button)

        self.status_label = QLabel("Pronto")
        self.status_label.setObjectName("AppSheetStatus")
        header_layout.addWidget(self.status_label)
        root.addWidget(header)

        if not self.controller.is_configured():
            warning = QLabel(
                "Banco SQLite local indisponivel. Verifique o arquivo de dados."
            )
            warning.setWordWrap(True)
            warning.setObjectName("AppSheetWarning")
            root.addWidget(warning)

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)

        self.rail = QListWidget()
        self.rail.setObjectName("AppSheetRail")
        self.rail.setFixedWidth(220)
        self.rail.setSpacing(2)
        self.rail.currentItemChanged.connect(self._on_rail_changed)
        body.addWidget(self.rail)
        self.rail.hide()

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

    def _toggle_rail(self):
        self.rail.setVisible(not self.rail.isVisible())
        self.rail_toggle.setText("Ocultar menu" if self.rail.isVisible() else "Menu")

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

    def _show_view(self, view: AppSheetView):
        self._current_view = view
        self._drill_table = None
        self.search.setPlaceholderText(f"Procurar {view.label}")
        kind = view.kind
        self.stack.setCurrentIndex(self._page_index.get(kind, 4))

        if kind == "home":
            self.status_label.setText("Home")
            self.home_page._show_filter_prompt()
            return
        if kind == "calendar":
            self.status_label.setText("Programações")
            self.programacoes_page._show_filter_prompt()
            return
        if kind == "placeholder":
            self.placeholder.set_title(view.label)
            self.status_label.setText(view.label)
            return
        if kind == "gallery":
            self.gallery_view.set_title(view.label)
            self.gallery_view.set_cards(list(view.gallery_targets))
            self.status_label.setText(view.label)
            return
        if kind in {"table", "grouped_list"}:
            self.table_view.set_inventory_mode(view.id == "estoque_atual")
            self._drill_table = view.table
            self._show_table_filter_prompt(view)

    def _load_table_view(self, view: AppSheetView, *, table_override: str | None = None):
        table_name = table_override or view.table
        if not table_name:
            return
        self._drill_table = table_name
        search = self.search.text().strip()
        if not search:
            self._show_table_filter_prompt(view, table_name=table_name)
            return
        self.status_label.setText(f"Lendo {table_name}...")
        if not self._start_worker_safe():
            return

        def operation():
            return self.controller.fetch_rows(
                table_name,
                limit=500,
                search_text=search,
            )

        self._worker = AppSheetWorker(operation, parent=self)
        self._worker.succeeded.connect(
            lambda rows, v=view, t=table_name: self._on_rows_loaded(v, t, rows)
        )
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _on_rows_loaded(self, view: AppSheetView, table_name: str, rows):
        rows = list(rows or [])
        columns = list(view.display_columns)
        if not columns and rows:
            columns = [k for k in rows[0].keys() if not str(k).startswith("_")][:10]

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
            )

        cached = self.controller.has_local_data(table_name)
        suffix = "cache" if cached else "sem cache — sincronize"
        self.status_label.setText(f"{len(rows)} · {suffix}")

    def _show_table_filter_prompt(
        self,
        view: AppSheetView,
        *,
        table_name: str | None = None,
    ):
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
                list(view.display_columns),
                table_def=table,
                filter_columns=[],
            )
        self.status_label.setText(
            "Informe uma busca no topo e pressione Enter para carregar dados."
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
        self.search.setPlaceholderText(f"Procurar {label}")
        self._load_table_view(self._current_view, table_override=table_name)

    def _apply_search(self):
        if not self._current_view:
            return
        if not self.search.text().strip():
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

    def _sync_current_view(self):
        if not self._current_view:
            return
        if not self.controller.is_configured():
            QMessageBox.warning(self, "Terminal", "Banco SQLite não configurado.")
            return
        if not self._start_worker_safe():
            return

        tables = sync_tables_for_view(self._current_view)
        if self._drill_table and self._drill_table not in tables:
            tables = [self._drill_table]
        if not tables:
            QMessageBox.information(self, "Terminal", "Nenhuma tabela para atualizar.")
            return

        self.status_label.setText("Atualizando SQLite...")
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
        self.status_label.setText("Sync OK")
        if self._current_view and self._current_view.kind == "home":
            self.home_page._show_filter_prompt()
        elif self._current_view and self._current_view.kind == "calendar":
            self.programacoes_page._show_filter_prompt()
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

        try:
            self.controller.ensure_related_tables(table_name)
        except Exception:
            pass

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
        dialog.export_checklist_pdf_requested.connect(
            lambda r=record, name=table_name: self._export_detail_checklist_pdf(name, r)
        )
        dialog.exec()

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

    def _refresh_transport_detail(self, transport: dict, dialog: TerminalDetailDialog):
        if not self._start_worker_safe():
            return
        self._worker = AppSheetWorker(
            lambda: self.controller.sync_transport_detail(transport), parent=self
        )
        self._worker.succeeded.connect(lambda result: dialog.refresh_data(result))
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _add_transport_photo(self, transport: dict, dialog: TerminalDetailDialog):
        path, _selected_filter = QFileDialog.getOpenFileName(
            self,
            "Adicionar registro fotográfico",
            "",
            "Imagens (*.jpg *.jpeg *.png *.webp *.bmp)",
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

    def _edit_record(self, record: dict):
        table_name = self._active_table_name()
        if not table_name:
            return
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
        self._worker.succeeded.connect(lambda _r: self._reload_after_mutation())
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
        table_by_action = {
            "entry": "Coletas",
            "exit": "Coletas",
            "anomaly": "Avarias",
            "movement": "Coletas",
        }
        table_name = table_by_action.get(action)
        if not table_name:
            return
        table = self.controller.get_table(table_name)
        if table is None:
            QMessageBox.warning(self, "Estoque", f"Tabela '{table_name}' não encontrada.")
            return
        selected = self.table_view.selected_record() or {}
        lot = str(selected.get("Lote") or "").strip()
        initial = {}
        if table_name == "Coletas":
            initial["TipoEvento"] = {
                "entry": "Entrada",
                "exit": "Saida",
                "movement": "Movimentacao",
            }[action]
        if lot:
            for column in ("Lote", "Lotes", "LoteColetado", "LoteRef"):
                if table.column(column) is not None:
                    initial[column] = lot
                    break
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

        def operation():
            result = self.controller.add_rows(table_name, [dialog.values()])
            return result

        self._worker = AppSheetWorker(operation, parent=self)
        self._worker.succeeded.connect(lambda _r: self._reload_after_mutation())
        self._worker.failed.connect(self._on_failed)
        self._worker.finished_safe.connect(self._on_worker_finished)
        self._worker.start()

    def _refresh_table_row(self, table_name: str, row: dict):
        if not self._start_worker_safe():
            return

        def operation():
            if table_name in {"Notas Fiscais Transporte", "Entradas"}:
                return self.controller.refresh_invoice_from_table(table_name, row)
            if table_name in {"Base de Lotes", "Entrada de lotes"}:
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
            details.append("XML atualizado")
        if result.get("lots"):
            details.append(f"Lotes atualizados: {len(result.get('lots') or [])}")
        if errors:
            details.append(f"Erros: {len(errors)}")
        QMessageBox.information(
            self,
            "Atualizar",
            f"{action} concluida." + (f"\n{'; '.join(details)}" if details else ""),
        )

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
