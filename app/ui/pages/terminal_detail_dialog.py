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
from app.ui.workers.appsheet_worker import AppSheetWorker


class TerminalDetailDialog(QDialog):
    """Visualização de detalhe com referências clicáveis."""

    open_related = Signal(object, dict)  # TableReference, source_record
    edit_requested = Signal()
    add_invoice_requested = Signal()
    refresh_requested = Signal()
    add_photo_requested = Signal()
    delete_photo_requested = Signal(dict)
    export_checklist_pdf_requested = Signal()
    add_related_requested = Signal(object, dict)
    edit_related_requested = Signal(str, dict)
    delete_related_requested = Signal(str, dict)
    related_detail_requested = Signal(str, dict)
    schedule_stage_requested = Signal(dict, str)
    loading_allocation_requested = Signal(dict)
    alter_loading_requested = Signal(dict, dict)  # programacao, transport
    release_loading_schedule_requested = Signal(dict, dict)  # programacao, transport
    unrelease_loading_schedule_requested = Signal(dict, dict)  # programacao, transport
    delete_requested = Signal()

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
        self._tabs: QTabWidget | None = None
        self._related_workers: list[AppSheetWorker] = []
        self._related_generation = 0
        self.setWindowTitle(f"Detalhe — {table.name}")
        self.resize(900, 700)
        self._build_ui()

    def _build_ui(self, layout: QVBoxLayout | None = None):
        if layout is None:
            layout = QVBoxLayout(self)

        title = QLabel(self._title_text())
        title.setStyleSheet("font-size: 16px; font-weight: 700; color: #1a2332;")
        layout.addWidget(title)

        self._invalidate_related_workers()

        tabs = QTabWidget()
        tabs.blockSignals(True)
        tabs.addTab(self._build_main_tab(), "Dados")
        for reference in references_for(self.table.name):
            tab = self._build_related_tab(reference, defer_load=True)
            tabs.addTab(tab, reference.label)
        tabs.blockSignals(False)
        tabs.currentChanged.connect(self._on_tab_changed)
        self._tabs = tabs
        layout.addWidget(tabs, 1)

        buttons = QDialogButtonBox()
        edit_btn = buttons.addButton("Editar", QDialogButtonBox.ActionRole)
        edit_btn.clicked.connect(self._on_edit)
        if self.table.name == "Agendamentos":
            self._add_stage_buttons(buttons, lambda stage: self.schedule_stage_requested.emit(self.record, stage))
        if self.table.name == "Programações":
            loading_btn = buttons.addButton("Montar nova carga", QDialogButtonBox.ActionRole)
            loading_btn.clicked.connect(self._on_loading_allocation)
            delete_btn = buttons.addButton("Excluir programação", QDialogButtonBox.ActionRole)
            delete_btn.clicked.connect(self._on_delete)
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
        self._invalidate_related_workers()
        self._tabs = None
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
        if self.table.name == "Agendamentos":
            columns = (
                "DataAgendada",
                "InicioPrevisto",
                "Data/Hora",
                "Data prevista",
                "AgendamentoId",
            )
        elif self.table.name == "Programações":
            columns = (
                "Nome Cliente",
                "Cliente",
                "Data de Carregamento",
            )
        else:
            columns = (
                "Lote",
                "LoteId",
                "NumeroTransporte",
                "Transporte",
                "Nome Motorista",
                "NF",
                "NotaFiscal",
                "Lotes",
                "Nome",
                "Status",
            )
        for column in columns:
            value = self.record.get(f"__display__{column}", self.record.get(column))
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

        from app.services.appsheet.table_views import DETAIL_COLUMNS, DISPLAY_COLUMNS

        preferred = detail_columns_for(self.table.name, all_names)
        has_explicit_columns = self.table.name in DETAIL_COLUMNS or self.table.name in DISPLAY_COLUMNS
        if not preferred:
            preferred = display_columns_for(self.table.name, all_names)
        shown = set(preferred)
        ordered = list(preferred)
        if not has_explicit_columns:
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
            if _hide_detail_identifier(name) or is_hidden_column(name, self.table.name):
                continue
            display = column_display_name(self.table.name, name)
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
            if is_image_column(name, type_info):
                form.addRow(display, build_image_value_widget(value))
                continue
            text = format_display_value(value, type_info)
            label = QLabel(text)
            label.setTextInteractionFlags(Qt.TextSelectableByMouse)
            label.setWordWrap(True)
            form.addRow(display, label)

        scroll.setWidget(form_host)
        outer.addWidget(scroll)
        return host

    def _build_related_tab(
        self,
        reference: TableReference,
        *,
        rows: list[dict] | None = None,
        defer_load: bool = False,
        error: str | None = None,
    ) -> QWidget:
        host = QWidget()
        layout = QVBoxLayout(host)
        host._reference = reference
        host._loaded = not defer_load
        host._loading = False

        if defer_load:
            info = QLabel("Abra esta aba para carregar os registros vinculados.")
            info.setStyleSheet("color: #5c6778; font-size: 12px;")
            layout.addWidget(info)
            host._status_label = info
            host._related_count = 0
            return host

        info = QLabel("Registros vinculados ao item selecionado.")
        info.setStyleSheet("color: #5c6778; font-size: 12px;")
        layout.addWidget(info)

        table = DataTable()
        layout.addWidget(table, 1)

        if error:
            err = QLabel(f"Erro ao carregar referências: {error}")
            err.setStyleSheet("color: #b91c1c;")
            layout.addWidget(err)
            host._related_count = 0
            return host

        if rows is None and callable(self.related_loader):
            try:
                rows = list(self.related_loader(reference, self.record) or [])
            except Exception as exc:
                err = QLabel(f"Erro ao carregar referências: {exc}")
                err.setStyleSheet("color: #b91c1c;")
                layout.addWidget(err)
                host._related_count = 0
                return host

        rows = list(rows or [])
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
            _record_identity(row)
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

        table.cellDoubleClicked.connect(
            lambda _row, _column, ref=reference, data=rows, widget=table: (
                self._emit_related_detail(ref.target_table, data, widget)
            )
        )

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
        if reference.reverse:
            add_btn = QPushButton("Adicionar")
            add_btn.clicked.connect(
                lambda checked=False, ref=reference: self.add_related_requested.emit(
                    ref,
                    self.record,
                )
            )
            actions.addWidget(add_btn)
        if rows:
            edit_btn = QPushButton("Editar selecionado")
            edit_btn.clicked.connect(
                lambda checked=False, ref=reference, data=rows, widget=table: (
                    self._emit_edit_related(ref.target_table, data, widget)
                )
            )
            actions.addWidget(edit_btn)
            detail_btn = QPushButton("Abrir detalhe")
            detail_btn.clicked.connect(
                lambda checked=False, ref=reference, data=rows, widget=table: (
                    self._emit_related_detail(ref.target_table, data, widget)
                )
            )
            actions.addWidget(detail_btn)
        if reference.target_table == "Agendamentos" and rows:
            for label, stage in _SCHEDULE_STAGE_ACTIONS:
                button = QPushButton(label)
                button.clicked.connect(
                    lambda checked=False, data=rows, widget=table, name=stage: (
                        self._emit_schedule_stage(data, widget, name)
                    )
                )
                actions.addWidget(button)
        if (
            self.table.name == "Programações"
            and reference.target_table == "Transportes"
            and rows
        ):
            alter_btn = QPushButton("Alterar carga")
            alter_btn.setObjectName("AppSheetPrimaryButton")
            alter_btn.clicked.connect(
                lambda checked=False, data=rows, widget=table: self._emit_alter_loading(
                    data, widget
                )
            )
            actions.addWidget(alter_btn)
            release_btn = QPushButton("Disponibilizar para agendamento")
            release_btn.clicked.connect(
                lambda checked=False, data=rows, widget=table: (
                    self._emit_release_loading_schedule(data, widget)
                )
            )
            actions.addWidget(release_btn)
            unrelease_btn = QPushButton("Indisponibilizar para agendamento")
            unrelease_btn.clicked.connect(
                lambda checked=False, data=rows, widget=table: (
                    self._emit_unrelease_loading_schedule(data, widget)
                )
            )
            actions.addWidget(unrelease_btn)
        open_btn = QPushButton("Abrir na grade filtrada")
        open_btn.clicked.connect(
            lambda checked=False, ref=reference: self._emit_open_related(ref)
        )
        actions.addWidget(open_btn)
        if reference.reverse and rows:
            delete_btn = QPushButton("Excluir selecionado")
            delete_btn.clicked.connect(
                lambda checked=False, ref=reference, data=rows, widget=table: self._emit_delete_related(
                    ref.target_table, data, widget
                )
            )
            actions.addWidget(delete_btn)
        actions.addStretch()
        layout.addLayout(actions)
        return host

    def _on_tab_changed(self, index: int):
        if self._tabs is None or index <= 0:
            return
        host = self._tabs.widget(index)
        if host is None:
            return
        reference = getattr(host, "_reference", None)
        if reference is None or getattr(host, "_loaded", False) or getattr(host, "_loading", False):
            return
        self._start_related_load(host, reference)

    def _start_related_load(self, host: QWidget, reference: TableReference):
        host._loading = True
        generation = self._related_generation
        status = getattr(host, "_status_label", None)
        if status is not None:
            status.setText("Carregando registros vinculados…")

        def operation():
            if not callable(self.related_loader):
                return []
            return list(self.related_loader(reference, self.record) or [])

        worker = AppSheetWorker(operation, parent=self)
        worker.succeeded.connect(
            lambda rows, gen=generation, ref=reference: self._on_related_loaded(
                gen, ref, rows
            )
        )
        worker.failed.connect(
            lambda message, gen=generation, ref=reference: self._on_related_failed(
                gen, ref, message
            )
        )
        worker.finished_safe.connect(lambda w=worker: self._on_related_worker_finished(w))
        self._related_workers.append(worker)
        worker.start()

    def _on_related_loaded(self, generation: int, reference: TableReference, rows):
        if generation != self._related_generation:
            return
        self._replace_related_tab(reference, rows=list(rows or []))

    def _on_related_failed(self, generation: int, reference: TableReference, message: str):
        if generation != self._related_generation:
            return
        self._replace_related_tab(reference, rows=[], error=str(message))

    def _index_for_reference(self, reference: TableReference) -> int:
        if self._tabs is None:
            return -1
        for index in range(self._tabs.count()):
            host = self._tabs.widget(index)
            current = getattr(host, "_reference", None) if host is not None else None
            if current is None:
                continue
            if (
                current.target_table == reference.target_table
                and current.label == reference.label
                and current.source_column == reference.source_column
                and current.target_column == reference.target_column
            ):
                return index
        return -1

    def _replace_related_tab(
        self,
        reference: TableReference,
        *,
        rows: list[dict],
        error: str | None = None,
    ):
        if self._tabs is None:
            return
        index = self._index_for_reference(reference)
        if index < 0:
            return
        new_tab = self._build_related_tab(
            reference,
            rows=rows,
            defer_load=False,
            error=error,
        )
        count = getattr(new_tab, "_related_count", 0)
        label = reference.label
        if count:
            label = f"{reference.label} ({count})"
        current = self._tabs.currentIndex()
        old = self._tabs.widget(index)
        self._tabs.blockSignals(True)
        self._tabs.removeTab(index)
        self._tabs.insertTab(index, new_tab, label)
        if current == index:
            self._tabs.setCurrentIndex(index)
        self._tabs.blockSignals(False)
        if old is not None:
            old.deleteLater()

    def _invalidate_related_workers(self):
        self._related_generation += 1
        for worker in list(self._related_workers):
            try:
                worker.succeeded.disconnect()
            except (TypeError, RuntimeError):
                pass
            try:
                worker.failed.disconnect()
            except (TypeError, RuntimeError):
                pass
        self._related_workers.clear()

    def _on_related_worker_finished(self, worker: AppSheetWorker):
        if worker in self._related_workers:
            self._related_workers.remove(worker)
        worker.deleteLater()

    def _emit_open_related(self, reference: TableReference):
        self.open_related.emit(reference, self.record)
        self.accept()

    def _on_edit(self):
        self.edit_requested.emit()
        self.accept()

    def _on_loading_allocation(self):
        self.loading_allocation_requested.emit(self.record)

    def _emit_alter_loading(self, rows: list[dict], table: DataTable):
        selected = self._selected_related_row(rows, table)
        if selected is None:
            return
        self.alter_loading_requested.emit(self.record, selected)

    def _emit_release_loading_schedule(self, rows: list[dict], table: DataTable):
        selected = self._selected_related_row(rows, table)
        if selected is None:
            return
        self.release_loading_schedule_requested.emit(self.record, selected)

    def _emit_unrelease_loading_schedule(self, rows: list[dict], table: DataTable):
        selected = self._selected_related_row(rows, table)
        if selected is None:
            return
        self.unrelease_loading_schedule_requested.emit(self.record, selected)

    def _on_delete(self):
        self.delete_requested.emit()
        self.accept()

    @staticmethod
    def _add_stage_buttons(buttons: QDialogButtonBox, callback):
        for label, stage in _SCHEDULE_STAGE_ACTIONS:
            button = buttons.addButton(label, QDialogButtonBox.ActionRole)
            button.clicked.connect(lambda checked=False, name=stage: callback(name))

    def _emit_delete_photo(self, rows: list[dict], table: DataTable):
        selected = self._selected_related_row(rows, table)
        if selected is not None:
            self.delete_photo_requested.emit(selected)

    def _emit_delete_related(self, target_table: str, rows: list[dict], table: DataTable):
        selected = self._selected_related_row(rows, table)
        if selected is None:
            return
        if target_table == "Fotos Transporte":
            self.delete_photo_requested.emit(selected)
            return
        self.delete_related_requested.emit(target_table, selected)

    def _emit_edit_related(self, target_table: str, rows: list[dict], table: DataTable):
        selected = self._selected_related_row(rows, table)
        if selected is not None:
            self.edit_related_requested.emit(target_table, selected)

    def _emit_related_detail(self, target_table: str, rows: list[dict], table: DataTable):
        selected = self._selected_related_row(rows, table)
        if selected is not None:
            self.related_detail_requested.emit(target_table, selected)

    def _emit_schedule_stage(self, rows: list[dict], table: DataTable, stage: str):
        selected = self._selected_related_row(rows, table)
        if selected is not None:
            self.schedule_stage_requested.emit(selected, stage)

    @staticmethod
    def _selected_related_row(rows: list[dict], table: DataTable) -> dict | None:
        row_index = table.currentRow()
        item = table.item(row_index, 0) if row_index >= 0 else None
        selected_id = item.data(RECORD_ID_ROLE) if item is not None else None
        if selected_id in (None, "") and 0 <= row_index < len(rows):
            return rows[row_index]
        for row in rows:
            row_id = _record_identity(row)
            if selected_id not in (None, "") and str(row_id) == str(selected_id):
                return row
        return None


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


def _record_identity(row: dict):
    return (
        row.get("AgendamentoEventoId")
        or row.get("FotoId")
        or row.get("NotaFiscalId")
        or row.get("AgendamentoId")
        or row.get("TransporteId")
        or row.get("TransporteMotoristaId")
        or row.get("TransporteVeiculoId")
        or row.get("ColetaId")
        or row.get("ChecklistId")
        or row.get("EventoId")
        or row.get("JanelaId")
        or row.get("VeiculoId")
        or row.get("MotoristaId")
        or row.get("CPF")
        or row.get("CNPJ")
        or row.get("Row Id")
        or row.get("Row ID")
        or row.get("_Id")
        or row.get("Key")
        or row.get("Chave")
        or row.get("Numero")
        or row.get("Lote")
        or row.get("Lotes")
    )


_SCHEDULE_STAGE_ACTIONS = (
    ("Chegada", "chegada"),
    ("Inicio", "inicio"),
    ("Fim", "fim"),
    ("Liberacao", "liberacao"),
)
