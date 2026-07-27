"""Base compartilhada dos paineis de filtro avancado (estilo Estoque Atual)."""

from __future__ import annotations

from datetime import date, datetime

from PySide6.QtCore import QDate, QDateTime, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QCompleter,
    QDateEdit,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from app.services.appsheet.schedule_service import parse_appsheet_datetime
from app.ui.components.filter_multi_select import FilterMultiSelect

# Compat: antigo sentinela Qt (min date) — nao usar em campos novos.
EMPTY_DATE = QDate(1752, 9, 14)
EMPTY_LABELS = {"", "(todos)", "todos", "—"}
_BLANK_DATE_LABELS = frozenset({"", "—", "-", "–"})


class OptionalDateEdit(QDateEdit):
    """QDateEdit com estado vazio real: mostra "—" e abre o calendario no mes atual.

    O truque antigo (minimumDate=1752 + specialValueText) fazia o popup abrir
    em setembro de 1752. Aqui a data interna fica em QDate.currentDate() enquanto
    o campo esta vazio, so para o calendario; o valor do filtro so existe depois
    que o usuario escolhe ou digita uma data.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self._empty = True
        self.setCalendarPopup(True)
        self.setDisplayFormat("dd/MM/yyyy")
        self.setMinimumDate(QDate(1900, 1, 1))
        self.setMaximumDate(QDate(2100, 12, 31))
        super().setDate(QDate.currentDate())
        self.dateChanged.connect(self._on_date_changed)
        calendar = self.calendarWidget()
        if calendar is not None:
            calendar.clicked.connect(self._on_calendar_clicked)
        self._refresh_display()

    def is_empty(self) -> bool:
        return bool(self._empty)

    def clear(self) -> None:
        self._empty = True
        self.blockSignals(True)
        super().setDate(QDate.currentDate())
        self.blockSignals(False)
        self._refresh_display()

    def setDate(self, value: QDate) -> None:  # noqa: N802 — API Qt
        if not value.isValid() or value == EMPTY_DATE:
            self.clear()
            return
        self._empty = False
        super().setDate(value)
        self._refresh_display()

    def date_or_none(self) -> date | None:
        if self._empty or not self.date().isValid():
            return None
        return self.date().toPython()

    def textFromDateTime(self, dt: QDateTime) -> str:  # noqa: N802
        if self._empty:
            return "—"
        return super().textFromDateTime(dt)

    def dateTimeFromText(self, text: str) -> QDateTime:  # noqa: N802
        cleaned = str(text or "").strip()
        if cleaned in _BLANK_DATE_LABELS:
            self._empty = True
            return QDateTime(QDate.currentDate(), self.time())
        self._empty = False
        return super().dateTimeFromText(text)

    def _on_date_changed(self, _value: QDate) -> None:
        if self._empty:
            self._empty = False
            self._refresh_display()

    def _on_calendar_clicked(self, value: QDate) -> None:
        # Clique no dia atual (ja setado internamente) nao dispara dateChanged.
        if not value.isValid():
            return
        self._empty = False
        super().setDate(value)
        self._refresh_display()

    def _refresh_display(self) -> None:
        line = self.lineEdit()
        if line is None:
            return
        line.blockSignals(True)
        line.setText(self.textFromDateTime(self.dateTime()))
        line.blockSignals(False)

# Tabelas que usam painel avancado (consultar sem texto + Filtros → Aplicar)
ADVANCED_FILTER_TABLES: frozenset[str] = frozenset(
    {
        "Estoque Atual",
        "Clientes",
        "Motoristas",
        "Transportes Terminal",
        "Eventos do Lote",
        "Transportadores",
        "Transportes",
        "Veiculos",
        "Checklist Normalizado",
        "Checklist Entrada Operacional",
        "Checklist Saida Operacional",
        "Checklist Veiculo Operacional",
        "Materiais em Transito",
        "Inventario Rotativo",
        "Reconciliacao SAP",
        "SAP Fiori Operacoes",
        "Equipamentos Indicadores",
        "Alertas Preventiva",
        "Pecas Criticas Alertas",
        # Cadastros / operacao ainda sem painel dedicado
        "Requisitos AMB2026 Expedire",
        "Homologacao Expedire",
        "Homologacoes",
        "Manutencoes",
        "Inspecoes",
        "Checklists Empilhadeiras",
        "Pecas Criticas",
        "Documentos",
        "Movimentacoes",
        "Operadores Ativos",
        "Users",
        "Prioridades Materiais",
        "Produtos",
        "Notas Fiscais Transporte",
        "Janelas",
        "Equipamentos",
    }
)

# Shells AMB entram dinamicamente para herdar o mesmo padrao de filtro.
try:
    from app.services.appsheet.amb_workspace import AMB_SHELL_TABLES

    ADVANCED_FILTER_TABLES = ADVANCED_FILTER_TABLES | AMB_SHELL_TABLES
except Exception:
    pass



class AdvancedFilterPanel(QFrame):
    """Painel base: combos pesquisaveis, datas e Aplicar/Limpar."""

    filters_changed = Signal()

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setObjectName("FilterPanel")
        self._catalog_loaded = False
        self._title = title
        self._root = QVBoxLayout(self)
        self._root.setContentsMargins(12, 10, 12, 10)
        self._root.setSpacing(8)

        title_label = QLabel(title)
        title_label.setObjectName("FilterPanelTitle")
        self._root.addWidget(title_label)

        self._build_fields(self._root)

        actions = QHBoxLayout()
        actions.addStretch()
        self.clear_button = QPushButton("Limpar")
        self.clear_button.clicked.connect(self.clear_filters)
        self.apply_button = QPushButton("Aplicar filtros")
        self.apply_button.setObjectName("AppSheetPrimaryButton")
        self.apply_button.clicked.connect(self.filters_changed.emit)
        actions.addWidget(self.clear_button)
        actions.addWidget(self.apply_button)
        self._root.addLayout(actions)

    def _build_fields(self, root: QVBoxLayout) -> None:
        raise NotImplementedError

    def set_catalog_options(self, options: dict | None) -> None:
        raise NotImplementedError

    def populate_values(self, rows: list[dict]) -> None:
        """Fallback a partir das linhas carregadas; catalogo tem prioridade."""
        return

    def selected_filters(self) -> dict:
        raise NotImplementedError

    def clear_filters(self) -> None:
        raise NotImplementedError

    def apply_to_rows(self, rows: list[dict]) -> list[dict]:
        filters = self.selected_filters()
        if not self._has_active_filters(filters):
            return list(rows)
        return [row for row in rows if self._row_matches(row, filters)]

    def _has_active_filters(self, filters: dict) -> bool:
        return any(bool(value) for value in filters.values())

    def _row_matches(self, row: dict, filters: dict) -> bool:
        raise NotImplementedError

    def _searchable_combo(self, placeholder: str) -> QComboBox:
        combo = QComboBox()
        combo.setEditable(True)
        combo.setInsertPolicy(QComboBox.NoInsert)
        combo.setMinimumWidth(140)
        combo.setMaxVisibleItems(16)
        line = combo.lineEdit()
        if line is not None:
            line.setPlaceholderText(placeholder)
            line.setClearButtonEnabled(True)
        completer = QCompleter(combo.model(), combo)
        completer.setCompletionMode(QCompleter.PopupCompletion)
        completer.setCaseSensitivity(Qt.CaseInsensitive)
        completer.setFilterMode(Qt.MatchContains)
        combo.setCompleter(completer)
        return combo

    def _multi_select(self, placeholder: str) -> FilterMultiSelect:
        widget = FilterMultiSelect(placeholder=placeholder)
        widget.setMinimumWidth(140)
        return widget

    def _date_edit(self) -> OptionalDateEdit:
        return OptionalDateEdit()

    def _fill_combo(self, combo: QComboBox, values: list[str]) -> None:
        current = self._combo_text(combo)
        unique: list[str] = []
        seen: set[str] = set()
        for raw in values:
            value = str(raw or "").strip()
            if not value:
                continue
            key = value.casefold()
            if key in seen:
                continue
            seen.add(key)
            unique.append(value)
        combo.blockSignals(True)
        combo.clear()
        combo.addItem("")
        for value in unique:
            combo.addItem(value)
        if current and current.casefold() not in EMPTY_LABELS:
            index = combo.findText(current, Qt.MatchFixedString)
            if index < 0:
                combo.addItem(current)
                index = combo.findText(current, Qt.MatchFixedString)
            combo.setCurrentIndex(index if index >= 0 else 0)
            if combo.lineEdit() is not None:
                combo.lineEdit().setText(current)
        else:
            combo.setCurrentIndex(0)
            if combo.lineEdit() is not None:
                combo.lineEdit().clear()
        completer = combo.completer()
        if completer is not None:
            completer.setModel(combo.model())
        combo.blockSignals(False)

    def _reset_combos(self, *combos: QComboBox) -> None:
        for combo in combos:
            combo.blockSignals(True)
            combo.setCurrentIndex(0)
            if combo.lineEdit() is not None:
                combo.lineEdit().clear()
            combo.blockSignals(False)

    def _fill_multi(self, widget: FilterMultiSelect, values: list[str]) -> None:
        # Nao substituir catalogo ja carregado por lista vazia (defaults
        # iniciais / falha parcial do worker); isso apagava a selecao.
        if not values and widget.options():
            return
        current = widget.selected_values()
        widget.set_options(values)
        if current:
            widget.set_selected_values(current)

    def _reset_multis(self, *widgets: FilterMultiSelect) -> None:
        for widget in widgets:
            widget.clear_selection(emit=False)

    def _reset_dates(self, *edits: QDateEdit) -> None:
        for edit in edits:
            if isinstance(edit, OptionalDateEdit):
                edit.clear()
            else:
                edit.setDate(QDate.currentDate())

    @classmethod
    def _combo_text(cls, combo: QComboBox) -> str:
        text = str(combo.currentText() or "").strip()
        if text.casefold() in EMPTY_LABELS:
            return ""
        return text

    @staticmethod
    def _cell(row: dict, *columns: str) -> str:
        for column in columns:
            text = str(row.get(column) or "").strip()
            if text:
                return text
        return ""

    @classmethod
    def _exact_ci(cls, row: dict, expected: str, *columns: str) -> bool:
        if not expected:
            return True
        return cls._cell(row, *columns).casefold() == expected.casefold()

    @classmethod
    def _in_ci(cls, row: dict, expected: list[str] | str | None, *columns: str) -> bool:
        values = cls._as_value_list(expected)
        if not values:
            return True
        cell = cls._cell(row, *columns).casefold()
        if not cell:
            return False
        wanted = {value.casefold() for value in values}
        return cell in wanted

    @classmethod
    def _contains(cls, row: dict, needle: str, *columns: str) -> bool:
        if not needle:
            return True
        return needle.casefold() in cls._cell(row, *columns).casefold()

    @classmethod
    def _contains_any(cls, row: dict, needles: list[str] | str | None, *columns: str) -> bool:
        values = cls._as_value_list(needles)
        if not values:
            return True
        cell = cls._cell(row, *columns).casefold()
        if not cell:
            return False
        return any(needle.casefold() in cell for needle in values)

    @staticmethod
    def _as_value_list(value: list[str] | str | None) -> list[str]:
        if value is None:
            return []
        if isinstance(value, str):
            text = value.strip()
            return [text] if text else []
        result: list[str] = []
        for item in value:
            text = str(item or "").strip()
            if text:
                result.append(text)
        return result

    @staticmethod
    def _date_or_none(edit: QDateEdit) -> date | None:
        if isinstance(edit, OptionalDateEdit):
            return edit.date_or_none()
        value = edit.date()
        if value == EMPTY_DATE or not value.isValid():
            return None
        return value.toPython()

    @staticmethod
    def _date_in_range(raw_value, start: date | None, end: date | None) -> bool:
        if start is None and end is None:
            return True
        parsed = parse_appsheet_datetime(raw_value)
        if parsed is None:
            return False
        day = parsed.date() if isinstance(parsed, datetime) else parsed
        if start is not None and day < start:
            return False
        if end is not None and day > end:
            return False
        return True

    @classmethod
    def _date_in_range_columns(
        cls,
        row: dict,
        start: date | None,
        end: date | None,
        *columns: str,
    ) -> bool:
        if start is None and end is None:
            return True
        for column in columns:
            raw = row.get(column)
            if raw in (None, ""):
                continue
            if cls._date_in_range(raw, start, end):
                return True
            # valor presente mas fora do intervalo
            return False
        return False
