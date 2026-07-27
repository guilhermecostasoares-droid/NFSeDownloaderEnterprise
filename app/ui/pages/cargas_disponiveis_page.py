"""Cargas de carregamento pendentes de agendamento de janela."""

from __future__ import annotations

from datetime import date, datetime

from PySide6.QtCore import QDate, QSettings, Qt, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCalendarWidget,
    QComboBox,
    QCompleter,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.ui.components.data_table import DataTable
from app.ui.components.view_filter_panels import TransportesFilterPanel

LOT_PENDING_COLUMNS: tuple[tuple[str, str], ...] = (
    ("transporte", "Transporte"),
    ("status", "Status"),
    ("data_prevista", "Data prevista"),
    ("transportadora", "Transportadora"),
    ("destino", "Destino"),
    ("volumes", "Volumes"),
    ("peso", "Peso"),
    ("observacoes", "Observacoes"),
)

DEFAULT_PENDING_COLUMNS = tuple(key for key, _label in LOT_PENDING_COLUMNS)


class CargasDisponiveisPage(QWidget):
    """Fila de cargas liberadas para agendar janela (lista + filtros estilo estoque)."""

    changed = Signal()

    def __init__(self, controller, parent=None, *, embedded: bool = False):
        super().__init__(parent)
        self.controller = controller
        self._embedded = embedded
        self._rows: list[dict] = []
        self._visible: list[dict] = []
        self._record_by_key: dict[str, dict] = {}
        self._settings = QSettings("Expedire", "CargasPendentes")
        self._columns = list(self._load_columns())
        self.setObjectName("CargasDisponiveisPage")
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0 if self._embedded else 16, 0 if self._embedded else 12, 0 if self._embedded else 16, 0 if self._embedded else 16)
        layout.setSpacing(10)

        header = QHBoxLayout()
        title = QLabel("Pendentes de agendamento")
        title.setObjectName("AppSheetViewTitle")
        header.addWidget(title, 1)

        self.columns_button = QPushButton("Colunas")
        self.columns_menu = QMenu(self.columns_button)
        self.columns_button.setMenu(self.columns_menu)
        header.addWidget(self.columns_button)

        self.refresh_button = QPushButton("Atualizar")
        self.refresh_button.clicked.connect(self.refresh)
        header.addWidget(self.refresh_button)
        layout.addLayout(header)

        search_row = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filtrar transporte, destino, transportadora...")
        self.search.textChanged.connect(self._apply_filters)
        search_row.addWidget(self.search, 1)
        self.filters_toggle = QPushButton("Filtros")
        self.filters_toggle.setCheckable(True)
        self.filters_toggle.setToolTip("Mostrar ou ocultar filtros avancados")
        self.filters_toggle.toggled.connect(self._on_filters_toggled)
        search_row.addWidget(self.filters_toggle)
        layout.addLayout(search_row)

        self.filter_panel = TransportesFilterPanel(self)
        self.filter_panel.filters_changed.connect(self._apply_filters)
        self.filter_panel.hide()
        layout.addWidget(self.filter_panel)

        controls = QHBoxLayout()
        controls.addWidget(QLabel("Ordenar"))
        self.sort_column_combo = QComboBox()
        self.sort_column_combo.setMinimumWidth(160)
        self.sort_order_combo = QComboBox()
        self.sort_order_combo.addItem("Crescente", "asc")
        self.sort_order_combo.addItem("Decrescente", "desc")
        self.sort_column_combo.currentIndexChanged.connect(self._apply_filters)
        self.sort_order_combo.currentIndexChanged.connect(self._apply_filters)
        controls.addWidget(self.sort_column_combo)
        controls.addWidget(self.sort_order_combo)
        controls.addStretch()
        layout.addLayout(controls)

        self.table = DataTable([label for _key, label in LOT_PENDING_COLUMNS])
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.itemSelectionChanged.connect(self._update_actions)
        self.table.doubleClicked.connect(self._schedule_selected)
        layout.addWidget(self.table, 1)

        actions = QHBoxLayout()
        self.fleet_button = QPushButton("Informar frota")
        self.fleet_button.clicked.connect(self._assign_fleet)
        self.schedule_button = QPushButton("Agendar janela")
        self.schedule_button.setObjectName("AppSheetPrimaryButton")
        self.schedule_button.clicked.connect(self._schedule_selected)
        self.unrelease_button = QPushButton("Indisponibilizar")
        self.unrelease_button.clicked.connect(self._unrelease_selected)
        actions.addWidget(self.fleet_button)
        actions.addWidget(self.schedule_button)
        actions.addWidget(self.unrelease_button)
        actions.addStretch()
        layout.addLayout(actions)

        self.status_label = QLabel("Nenhuma carga carregada.")
        layout.addWidget(self.status_label)

        self._rebuild_columns_menu()
        self._rebuild_sort_combo()
        # Padrao: Data prevista crescente
        index = self.sort_column_combo.findData("data_prevista")
        if index >= 0:
            self.sort_column_combo.setCurrentIndex(index)
        self.sort_order_combo.setCurrentIndex(0)
        self._update_actions()

    def showEvent(self, event):
        super().showEvent(event)
        if not self._embedded:
            self.refresh()

    def refresh(self):
        try:
            self._rows = self.controller.loading_transports_awaiting_schedule()
        except Exception as error:  # noqa: BLE001
            QMessageBox.critical(self, "Pendentes de agendamento", str(error))
            self._rows = []
        self.filter_panel.populate_values(self._rows)
        self._apply_filters()
        self.changed.emit()

    def _on_filters_toggled(self, checked: bool):
        self.filter_panel.setVisible(checked)

    def _display_map(self, transport: dict) -> dict[str, object]:
        return {
            "transporte": self.controller._first_value(
                transport, "NumeroTransporte", "TransporteId"
            ),
            "status": self.controller._first_value(transport, "Status"),
            "data_prevista": self.controller._first_value(
                transport, "DataPrevista", "DataAgendamento"
            ),
            "transportadora": self._transportadora_label(transport),
            "destino": self.controller._first_value(transport, "Destino", "Cliente"),
            "volumes": self.controller._first_value(transport, "Volumes"),
            "peso": self.controller._first_value(transport, "PesoPrevisto", "Peso"),
            "observacoes": self.controller._first_value(
                transport, "Observacoes", "Observação"
            ),
            "_data_sort": self._parse_date_sort(
                self.controller._first_value(transport, "DataPrevista", "DataAgendamento")
            ),
        }

    @staticmethod
    def _parse_date_sort(value: str):
        text = str(value or "").strip()
        if not text:
            return datetime.max
        for fmt in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%d/%m/%Y", "%Y-%m-%d"):
            try:
                return datetime.strptime(text.split(".")[0], fmt)
            except ValueError:
                continue
        return datetime.max

    def _transportadora_label(self, transport: dict) -> str:
        key = self.controller._first_value(transport, "Transportadora")
        if not key:
            return ""
        for option in self.controller.transportadora_options():
            if self.controller._normalize_ref(option.get("key")) == self.controller._normalize_ref(key):
                return str(option.get("label") or key)
        return key

    def _filtered_rows(self) -> list[dict]:
        rows = list(self._rows)
        rows = self.filter_panel.apply_to_rows(rows)
        needle = self.search.text().strip().casefold()
        if needle:
            filtered = []
            for row in rows:
                display = self._display_map(row)
                haystack = " ".join(str(display.get(key) or "") for key, _ in LOT_PENDING_COLUMNS)
                if needle in haystack.casefold():
                    filtered.append(row)
            rows = filtered
        return rows

    def _apply_filters(self):
        rows = self._filtered_rows()
        sort_key = str(self.sort_column_combo.currentData() or "data_prevista")
        ascending = self.sort_order_combo.currentData() != "desc"
        decorated = []
        for row in rows:
            display = self._display_map(row)
            if sort_key == "data_prevista":
                sort_value = display.get("_data_sort")
            else:
                sort_value = str(display.get(sort_key) or "").casefold()
            decorated.append((sort_value, row, display))
        decorated.sort(key=lambda item: (item[0] is None, item[0]), reverse=not ascending)

        self._visible = [item[1] for item in decorated]
        self._record_by_key = {}
        table_rows = []
        sort_rows = []
        record_ids = []
        visible_keys = [key for key in self._columns if key in dict(LOT_PENDING_COLUMNS)] or list(
            DEFAULT_PENDING_COLUMNS
        )
        headers = [dict(LOT_PENDING_COLUMNS)[key] for key in visible_keys]
        self.table.setColumnCount(len(headers))
        self.table.setHorizontalHeaderLabels(headers)
        for row, display in ((item[1], item[2]) for item in decorated):
            key = str(
                row.get("TransporteId") or row.get("NumeroTransporte") or id(row)
            ).strip()
            self._record_by_key[key] = row
            table_rows.append([display.get(column, "") for column in visible_keys])
            sort_rows.append(
                [
                    display.get("_data_sort") if column == "data_prevista" else display.get(column, "")
                    for column in visible_keys
                ]
            )
            record_ids.append(key)
        self.table.set_data(table_rows, sort_rows=sort_rows, record_ids=record_ids)
        self.status_label.setText(
            f"{len(self._visible)} de {len(self._rows)} carga(s) pendente(s) de agendamento."
        )
        self._update_actions()

    def _selected_transport(self) -> dict | None:
        row = self.table.selected_row()
        if row is None:
            return None
        key = self.table.record_id_at_row(row)
        if key and key in self._record_by_key:
            return self._record_by_key[key]
        if 0 <= row < len(self._visible):
            return self._visible[row]
        return None

    def _update_actions(self):
        enabled = self._selected_transport() is not None
        self.fleet_button.setEnabled(enabled)
        self.schedule_button.setEnabled(enabled)
        self.unrelease_button.setEnabled(enabled)

    def _schedule_selected(self):
        transport = self._selected_transport()
        if not transport:
            QMessageBox.information(self, "Agendar", "Selecione uma carga.")
            return
        window = select_schedule_window(self, self.controller, "Carregamento", transport)
        if not window:
            return
        try:
            self.controller.schedule_transport_window(
                transport,
                window,
                operation="Carregamento",
            )
        except Exception as error:  # noqa: BLE001
            QMessageBox.critical(self, "Agendar", str(error))
            return
        QMessageBox.information(
            self,
            "Agendar",
            "Carga agendada. Alternando para Cargas agendadas voce ve data e hora na agenda.",
        )
        current = self.controller.service.find_transport(transport, enrich=False) or transport
        if not self.controller._first_value(current, "Transportadora") or not self.controller._first_value(
            current, "MotoristaId", "MotoristaAtualId"
        ):
            answer = QMessageBox.question(
                self,
                "Frota",
                "Deseja informar transportadora, motorista e placas agora?",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.Yes,
            )
            if answer == QMessageBox.Yes:
                self._assign_fleet(current)
        self.refresh()

    def _assign_fleet(self, transport: dict | None = None):
        current = transport or self._selected_transport()
        if not current:
            QMessageBox.information(self, "Frota", "Selecione uma carga.")
            return
        details = prompt_fleet_details(self, self.controller, current)
        if details is None:
            return
        try:
            self.controller.assign_loading_transport_fleet(current, **details)
        except Exception as error:  # noqa: BLE001
            QMessageBox.critical(self, "Frota", str(error))
            return
        QMessageBox.information(self, "Frota", "Dados da frota gravados no transporte.")
        self.refresh()

    def _unrelease_selected(self):
        transport = self._selected_transport()
        if not transport:
            QMessageBox.information(self, "Indisponibilizar", "Selecione uma carga.")
            return
        number = self.controller._first_value(transport, "NumeroTransporte", "TransporteId")
        answer = QMessageBox.question(
            self,
            "Indisponibilizar",
            (
                f"Remover a carga {number} da fila de agendamento?\n"
                "Ela voltara para o status Separada fisicamente."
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
        self.refresh()

    def _load_columns(self) -> list[str]:
        stored = self._settings.value("visible_columns", list(DEFAULT_PENDING_COLUMNS))
        if isinstance(stored, str):
            stored = [stored]
        valid = [key for key in list(stored or []) if key in dict(LOT_PENDING_COLUMNS)]
        return valid or list(DEFAULT_PENDING_COLUMNS)

    def _rebuild_columns_menu(self):
        self.columns_menu.clear()
        for key, label in LOT_PENDING_COLUMNS:
            action = QAction(label, self.columns_menu)
            action.setCheckable(True)
            action.setChecked(key in self._columns)
            action.toggled.connect(
                lambda checked, column=key: self._toggle_column(column, checked)
            )
            self.columns_menu.addAction(action)

    def _toggle_column(self, column: str, visible: bool):
        all_keys = [key for key, _label in LOT_PENDING_COLUMNS]
        if visible and column not in self._columns:
            self._columns = [key for key in all_keys if key in self._columns or key == column]
        elif not visible and column in self._columns and len(self._columns) > 1:
            self._columns.remove(column)
        self._settings.setValue("visible_columns", self._columns)
        self._rebuild_columns_menu()
        self._rebuild_sort_combo()
        self._apply_filters()

    def _rebuild_sort_combo(self):
        current = self.sort_column_combo.currentData()
        self.sort_column_combo.blockSignals(True)
        self.sort_column_combo.clear()
        labels = dict(LOT_PENDING_COLUMNS)
        for key in self._columns:
            self.sort_column_combo.addItem(labels[key], key)
        if current in self._columns:
            self.sort_column_combo.setCurrentIndex(self._columns.index(current))
        elif "data_prevista" in self._columns:
            self.sort_column_combo.setCurrentIndex(self._columns.index("data_prevista"))
        self.sort_column_combo.blockSignals(False)


def prompt_release_for_scheduling(parent, controller) -> tuple[date, str] | None:
    """Pede data inicial e transportadora opcional para disponibilizar a carga."""
    from PySide6.QtCore import QDate
    from PySide6.QtWidgets import QDateEdit

    dialog = QDialog(parent)
    dialog.setWindowTitle("Disponibilizar para agendamento")
    form = QFormLayout(dialog)
    release_date = QDateEdit()
    release_date.setCalendarPopup(True)
    release_date.setDate(QDate.currentDate())
    transportadora = _searchable_combo(
        controller.transportadora_options(),
        placeholder="Opcional; vazio libera para todos",
    )
    form.addRow("Data inicial *", release_date)
    form.addRow("Transportadora", transportadora)
    buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    form.addRow(buttons)
    if dialog.exec() != QDialog.Accepted:
        return None
    qdate = release_date.date()
    if not qdate.isValid():
        QMessageBox.warning(dialog, "Agendamento", "Informe a data inicial.")
        return None
    return (
        date(qdate.year(), qdate.month(), qdate.day()),
        _combo_value(transportadora),
    )


def select_schedule_window(parent, controller, operation: str, transport: dict) -> dict | None:
    dialog = QDialog(parent)
    dialog.setWindowTitle(f"Agenda de {operation.lower()}")
    dialog.resize(520, 520)

    layout = QVBoxLayout(dialog)
    title = QLabel("Escolha o dia e uma janela disponivel.")
    title.setObjectName("SectionHint")
    layout.addWidget(title)

    calendar = QCalendarWidget()
    calendar.setMinimumDate(QDate.currentDate())
    initial = controller._first_value(transport, "DataPrevista", "DataAgendamento")
    if initial:
        try:
            day, month, year = [int(part) for part in str(initial).split()[0].split("/")]
            calendar.setSelectedDate(QDate(year, month, day))
        except Exception:
            pass
    layout.addWidget(calendar)

    slots_label = QLabel("Janelas disponiveis")
    slots_label.setObjectName("SectionHint")
    layout.addWidget(slots_label)

    slots_list = QListWidget()
    layout.addWidget(slots_list)

    buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    layout.addWidget(buttons)

    def selected_day() -> date:
        qdate = calendar.selectedDate()
        return date(qdate.year(), qdate.month(), qdate.day())

    def reload_slots():
        slots_list.clear()
        try:
            windows = controller.available_windows(
                operation,
                selected_day(),
                transport=transport,
            )
        except Exception as error:
            item = QListWidgetItem(f"Erro ao carregar janelas: {error}")
            item.setFlags(item.flags() & ~Qt.ItemIsEnabled)
            slots_list.addItem(item)
            return
        if not windows:
            item = QListWidgetItem("Nenhuma janela disponivel neste dia.")
            item.setFlags(item.flags() & ~Qt.ItemIsEnabled)
            slots_list.addItem(item)
            return
        for window in windows:
            item = QListWidgetItem(str(window.get("Label") or window.get("Hora") or "Janela"))
            item.setData(Qt.UserRole, window)
            slots_list.addItem(item)
        slots_list.setCurrentRow(0)

    def accept_if_selected():
        item = slots_list.currentItem()
        if not item or not item.data(Qt.UserRole):
            QMessageBox.information(
                dialog,
                f"Agenda de {operation.lower()}",
                "Selecione uma janela disponivel.",
            )
            return
        dialog.accept()

    calendar.selectionChanged.connect(reload_slots)
    buttons.accepted.connect(accept_if_selected)
    buttons.rejected.connect(dialog.reject)
    reload_slots()

    if dialog.exec() != QDialog.Accepted:
        return None
    current = slots_list.currentItem()
    return current.data(Qt.UserRole) if current else None


def prompt_fleet_details(parent, controller, transport: dict) -> dict | None:
    dialog = QDialog(parent)
    dialog.setWindowTitle("Informar frota do transporte")
    dialog.resize(520, 280)
    form = QFormLayout(dialog)

    has_carrier = bool(controller._first_value(transport, "Transportadora"))
    carrier_combo = _searchable_combo(
        controller.transportadora_options(),
        placeholder="Selecione a transportadora",
    )
    if has_carrier:
        carrier_combo.setCurrentText(controller._first_value(transport, "Transportadora"))
        carrier_combo.setEnabled(False)
    motorista_combo = _searchable_combo(
        controller.motorista_options(),
        placeholder="Digite nome ou CPF do motorista",
    )
    cavalo_combo = _searchable_combo(
        controller.veiculo_options(),
        placeholder="Placa do cavalo",
    )
    carreta1_combo = _searchable_combo(
        controller.veiculo_options(),
        placeholder="Placa da carreta 1 (opcional)",
    )
    carreta2_combo = _searchable_combo(
        controller.veiculo_options(),
        placeholder="Placa da carreta 2 (opcional)",
    )

    if not has_carrier:
        form.addRow("Transportadora *", carrier_combo)
    else:
        form.addRow("Transportadora", carrier_combo)
    form.addRow("Motorista *", motorista_combo)
    form.addRow("Cavalo *", cavalo_combo)
    form.addRow("Carreta 1", carreta1_combo)
    form.addRow("Carreta 2", carreta2_combo)

    buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    form.addRow(buttons)

    if dialog.exec() != QDialog.Accepted:
        return None

    carrier = "" if has_carrier else _combo_value(carrier_combo)
    motorista = _combo_value(motorista_combo)
    cavalo = _combo_value(cavalo_combo)
    if not has_carrier and not carrier:
        QMessageBox.warning(dialog, "Frota", "Informe a transportadora.")
        return prompt_fleet_details(parent, controller, transport)
    if not motorista:
        QMessageBox.warning(dialog, "Frota", "Informe o motorista.")
        return prompt_fleet_details(parent, controller, transport)
    if not cavalo:
        QMessageBox.warning(dialog, "Frota", "Informe a placa do cavalo.")
        return prompt_fleet_details(parent, controller, transport)
    return {
        "transportadora": carrier,
        "motorista_id": motorista,
        "cavalo": cavalo,
        "carreta1": _combo_value(carreta1_combo),
        "carreta2": _combo_value(carreta2_combo),
    }


def _searchable_combo(options: list[dict], *, placeholder: str = "") -> QComboBox:
    combo = QComboBox()
    combo.setEditable(True)
    combo.setInsertPolicy(QComboBox.NoInsert)
    combo.addItem("", "")
    labels = []
    for option in options:
        key = str(option.get("key") or "").strip()
        label = str(option.get("label") or key).strip()
        combo.addItem(label, key)
        labels.append(label)
    completer = QCompleter(labels, combo)
    completer.setCaseSensitivity(Qt.CaseInsensitive)
    completer.setFilterMode(Qt.MatchContains)
    completer.setCompletionMode(QCompleter.PopupCompletion)
    combo.setCompleter(completer)
    if placeholder:
        combo.lineEdit().setPlaceholderText(placeholder)
    return combo


def _combo_value(combo: QComboBox) -> str:
    data = combo.currentData()
    if data:
        return str(data).strip()
    return str(combo.currentText() or "").strip()
