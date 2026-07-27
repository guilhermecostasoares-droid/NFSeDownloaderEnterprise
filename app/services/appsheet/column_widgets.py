"""Widgets tipados AppSheet para formulários do Terminal."""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime
from typing import Any

from app.services.appsheet.appsheet_manifest import TableColumn
from app.services.appsheet.column_types import (
    YES_VALUES,
    AppSheetType,
    parse_number,
    serialize_widget_value,
)
from app.services.appsheet.schedule_service import parse_appsheet_datetime
from app.services.appsheet.table_views import is_id_column
from PySide6.QtCore import QDate, QDateTime, Qt, QTime
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QCompleter,
    QDateEdit,
    QDateTimeEdit,
    QDoubleSpinBox,
    QFileDialog,
    QHBoxLayout,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

RefOptionsLoader = Callable[[str, str], list[dict]]


def build_column_widget(
    column: TableColumn,
    *,
    value: Any = None,
    is_new: bool = True,
    ref_options_loader: RefOptionsLoader | None = None,
    on_changed: Callable[[str], None] | None = None,
) -> QWidget:
    """Cria o widget de edição correspondente ao tipo AppSheet da coluna."""
    info = column.resolved_type()
    appsheet_type = info.appsheet_type

    if appsheet_type == AppSheetType.REF and info.ref_table and info.ref_key:
        widget = _build_ref_combo(
            value,
            info.ref_table,
            info.ref_key,
            ref_options_loader,
        )
        if on_changed:
            widget.currentIndexChanged.connect(lambda _i, n=column.name: on_changed(n))
        return widget

    if appsheet_type == AppSheetType.ENUM_LIST:
        if info.ref_table and info.ref_key:
            return _build_ref_list(
                value,
                info.ref_table,
                info.ref_key,
                ref_options_loader,
            )
        widget = QLineEdit()
        widget.setText("" if value is None else str(value))
        widget.setPlaceholderText("Separe os valores por vírgula")
        return widget

    if appsheet_type == AppSheetType.YES_NO:
        widget = QCheckBox("Sim")
        widget.setChecked(_is_yes(value))
        return widget

    if appsheet_type == AppSheetType.ENUM and info.enum_values:
        widget = QComboBox()
        widget.addItem("(vazio)", "")
        for option in info.enum_values:
            widget.addItem(str(option), str(option))
        current = "" if value is None else str(value)
        index = widget.findData(current)
        if index < 0 and current:
            widget.addItem(current, current)
            index = widget.findData(current)
        widget.setCurrentIndex(index if index >= 0 else 0)
        return widget

    if appsheet_type == AppSheetType.COLOR:
        widget = QComboBox()
        options = list(info.enum_values) or [
            "Laranja",
            "Verde claro",
            "Verde escuro",
            "Amarelo",
            "Vermelho",
            "Azul claro",
            "Azul escuro",
            "Rosa",
            "Green",
            "Red",
            "Yellow",
            "Orange",
            "Blue",
            "Black",
            "White",
        ]
        widget.addItem("(vazio)", "")
        for option in options:
            widget.addItem(str(option), str(option))
        current = "" if value is None else str(value)
        index = widget.findData(current)
        if index < 0 and current:
            widget.addItem(current, current)
            index = widget.findData(current)
        widget.setCurrentIndex(index if index >= 0 else 0)
        return widget

    if appsheet_type == AppSheetType.DATE:
        parsed = parse_appsheet_datetime(value)
        widget = QDateEdit()
        widget.setCalendarPopup(True)
        widget.setDisplayFormat("dd/MM/yyyy")
        if parsed:
            widget.setDate(QDate(parsed.year, parsed.month, parsed.day))
        else:
            widget.setDate(QDate.currentDate())
        return widget

    if appsheet_type == AppSheetType.DATETIME:
        parsed = parse_appsheet_datetime(value)
        widget = QDateTimeEdit()
        widget.setCalendarPopup(True)
        widget.setDisplayFormat("dd/MM/yyyy HH:mm")
        if parsed:
            widget.setDateTime(
                QDateTime(
                    QDate(parsed.year, parsed.month, parsed.day),
                    QTime(parsed.hour, parsed.minute, parsed.second),
                )
            )
        else:
            widget.setDateTime(QDateTime.currentDateTime())
        return widget

    if appsheet_type == AppSheetType.TIME:
        parsed = parse_appsheet_datetime(value)
        widget = QTimeEdit()
        widget.setDisplayFormat("HH:mm")
        if parsed:
            widget.setTime(QTime(parsed.hour, parsed.minute, parsed.second))
        else:
            widget.setTime(QTime.currentTime())
        return widget

    if appsheet_type == AppSheetType.NUMBER:
        widget = QDoubleSpinBox()
        widget.setDecimals(3)
        widget.setMaximum(1_000_000_000)
        widget.setMinimum(-1_000_000_000)
        number = parse_number(value)
        widget.setValue(float(number or 0))
        return widget

    if appsheet_type == AppSheetType.LONG_TEXT:
        widget = QPlainTextEdit()
        widget.setPlainText("" if value is None else str(value))
        widget.setMinimumHeight(80)
        return widget

    if appsheet_type in {AppSheetType.IMAGE, AppSheetType.FILE}:
        return _build_file_picker(value, image_only=appsheet_type == AppSheetType.IMAGE)

    widget = QLineEdit()
    widget.setText("" if value is None else str(value))
    readonly = (
        appsheet_type in {AppSheetType.ID, AppSheetType.VIRTUAL}
        or is_id_column(column.name)
        or info.read_only
        or (column.name in {"_RowNumber", "_Id", "Row Id", "Row ID", "Key"} and not is_new)
    )
    if readonly:
        widget.setReadOnly(True)
        widget.setPlaceholderText(appsheet_type.value)
    elif appsheet_type == AppSheetType.EMAIL:
        widget.setPlaceholderText("email@dominio.com")
    else:
        widget.setPlaceholderText(appsheet_type.value)
    return widget


def read_column_widget(widget: QWidget, column: TableColumn) -> str:
    info = column.resolved_type()
    list_widget = _list_widget_from(widget)
    if list_widget is not None:
        values = []
        for index in range(list_widget.count()):
            item = list_widget.item(index)
            if item is None or not item.isSelected():
                continue
            values.append(str(item.data(Qt.UserRole) or item.text()).strip())
        values = [value for value in values if value]
        values.sort(key=str.casefold)
        return ", ".join(values)
    if isinstance(widget, QCheckBox):
        return serialize_widget_value(widget.isChecked(), info)
    if isinstance(widget, QComboBox):
        data = widget.currentData()
        if data not in (None, ""):
            return serialize_widget_value(data, info)
        text = widget.currentText().strip()
        return "" if text == "(vazio)" else serialize_widget_value(text, info)
    if isinstance(widget, QDateEdit):
        qdate = widget.date()
        if not qdate.isValid():
            return ""
        return serialize_widget_value(date(qdate.year(), qdate.month(), qdate.day()), info)
    if isinstance(widget, QDateTimeEdit):
        qdt = widget.dateTime()
        if not qdt.isValid():
            return ""
        qdate = qdt.date()
        qtime = qdt.time()
        return serialize_widget_value(
            datetime(
                qdate.year(),
                qdate.month(),
                qdate.day(),
                qtime.hour(),
                qtime.minute(),
                qtime.second(),
            ),
            info,
        )
    if isinstance(widget, QTimeEdit):
        qtime = widget.time()
        if not qtime.isValid():
            return ""
        return serialize_widget_value(
            datetime(1900, 1, 1, qtime.hour(), qtime.minute(), qtime.second()),
            info,
        )
    if isinstance(widget, QDoubleSpinBox):
        return serialize_widget_value(widget.value(), info)
    if isinstance(widget, QPlainTextEdit):
        return widget.toPlainText().strip()
    path_field = getattr(widget, "_path_field", None)
    if isinstance(path_field, QLineEdit):
        return path_field.text().strip()
    if isinstance(widget, QLineEdit):
        return widget.text().strip()
    return ""


def set_column_widget_value(widget: QWidget, value: Any, column: TableColumn) -> None:
    list_widget = _list_widget_from(widget)
    if list_widget is not None:
        selected = set(_split_enum_list(value))
        for index in range(list_widget.count()):
            item = list_widget.item(index)
            if item is None:
                continue
            item.setSelected(str(item.data(Qt.UserRole) or "") in selected)
        return
    if isinstance(widget, QCheckBox):
        widget.setChecked(_is_yes(value))
        return
    if isinstance(widget, QComboBox):
        text = "" if value is None else str(value)
        index = widget.findData(text)
        widget.blockSignals(True)
        if index >= 0:
            widget.setCurrentIndex(index)
        elif widget.isEditable():
            widget.setEditText(text)
        widget.blockSignals(False)
        return
    if isinstance(widget, QDateEdit):
        parsed = parse_appsheet_datetime(value)
        if parsed:
            widget.setDate(QDate(parsed.year, parsed.month, parsed.day))
        return
    if isinstance(widget, QDateTimeEdit):
        parsed = parse_appsheet_datetime(value)
        if parsed:
            widget.setDateTime(
                QDateTime(
                    QDate(parsed.year, parsed.month, parsed.day),
                    QTime(parsed.hour, parsed.minute, parsed.second),
                )
            )
        return
    if isinstance(widget, QTimeEdit):
        parsed = parse_appsheet_datetime(value)
        if parsed:
            widget.setTime(QTime(parsed.hour, parsed.minute, parsed.second))
        return
    if isinstance(widget, QDoubleSpinBox):
        number = parse_number(value)
        if number is not None:
            widget.setValue(float(number))
        return
    if isinstance(widget, QPlainTextEdit):
        widget.setPlainText("" if value is None else str(value))
        return
    path_field = getattr(widget, "_path_field", None)
    if isinstance(path_field, QLineEdit):
        path_field.setText("" if value is None else str(value))
        return
    if isinstance(widget, QLineEdit) and not widget.isReadOnly():
        widget.setText("" if value is None else str(value))


def _build_ref_combo(
    value: Any,
    target_table: str,
    target_column: str,
    ref_options_loader: RefOptionsLoader | None,
) -> QComboBox:
    combo = QComboBox()
    combo.setEditable(True)
    combo.setInsertPolicy(QComboBox.NoInsert)
    combo.setDuplicatesEnabled(False)
    combo.addItem("(vazio)", "")
    options: list[dict] = []
    if callable(ref_options_loader):
        try:
            options = list(ref_options_loader(target_table, target_column) or [])
        except Exception:
            options = []
    options.sort(
        key=lambda item: str(item.get("label") or item.get("key") or "").casefold()
    )
    current = str(value or "").strip()
    seen = {""}
    for option in options:
        key = str(option.get("key") or "").strip()
        if not key or key in seen:
            continue
        seen.add(key)
        label = str(option.get("label") or key)
        combo.addItem(label, key)
    if current and current not in seen:
        combo.addItem(current, current)
    index = combo.findData(current)
    combo.setCurrentIndex(index if index >= 0 else 0)
    _enable_contains_completer(combo)
    return combo


def _build_file_picker(value: Any, *, image_only: bool) -> QWidget:
    widget = QWidget()
    layout = QHBoxLayout(widget)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(6)
    path = QLineEdit()
    path.setText("" if value is None else str(value))
    path.setPlaceholderText("Selecione uma imagem" if image_only else "Selecione um arquivo")
    button = QPushButton("...")
    button.setFixedWidth(38)

    def choose_file():
        filters = (
            "Arquivos de imagem (*.jpg *.jpeg *.png *.webp *.bmp);;Todos os arquivos (*.*)"
            if image_only
            else "Arquivos (*.pdf *.xml *.jpg *.jpeg *.png *.xlsx *.docx);;Todos os arquivos (*.*)"
        )
        selected, _selected_filter = QFileDialog.getOpenFileName(
            widget,
            "Selecionar arquivo",
            path.text().strip(),
            filters,
        )
        if selected:
            path.setText(selected)

    button.clicked.connect(choose_file)
    layout.addWidget(path, 1)
    layout.addWidget(button)
    widget._path_field = path
    return widget


def _build_ref_list(
    value: Any,
    target_table: str,
    target_column: str,
    ref_options_loader: RefOptionsLoader | None,
) -> QWidget:
    host = QWidget()
    layout = QVBoxLayout(host)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(4)

    search = QLineEdit()
    search.setPlaceholderText("Digite para filtrar a lista...")
    search.setClearButtonEnabled(True)
    layout.addWidget(search)

    list_widget = QListWidget()
    list_widget.setSelectionMode(QListWidget.MultiSelection)
    list_widget.setMinimumHeight(110)
    layout.addWidget(list_widget, 1)

    options: list[dict] = []
    if callable(ref_options_loader):
        try:
            options = list(ref_options_loader(target_table, target_column) or [])
        except Exception:
            options = []
    options.sort(
        key=lambda item: str(item.get("label") or item.get("key") or "").casefold()
    )
    selected = set(_split_enum_list(value))
    seen = set()
    for option in options:
        key = str(option.get("key") or "").strip()
        if not key or key in seen:
            continue
        seen.add(key)
        item = QListWidgetItem(str(option.get("label") or key))
        item.setData(Qt.UserRole, key)
        item.setSelected(key in selected)
        list_widget.addItem(item)
    for key in sorted(selected - seen, key=str.casefold):
        item = QListWidgetItem(key)
        item.setData(Qt.UserRole, key)
        item.setSelected(True)
        list_widget.addItem(item)

    def apply_filter(text: str):
        needle = str(text or "").strip().casefold()
        for index in range(list_widget.count()):
            item = list_widget.item(index)
            if item is None:
                continue
            label = item.text().casefold()
            key = str(item.data(Qt.UserRole) or "").casefold()
            visible = not needle or needle in label or needle in key
            item.setHidden(not visible)

    search.textChanged.connect(apply_filter)
    host._list_widget = list_widget
    host._search_field = search
    return host


def _list_widget_from(widget: QWidget | None) -> QListWidget | None:
    if isinstance(widget, QListWidget):
        return widget
    nested = getattr(widget, "_list_widget", None)
    return nested if isinstance(nested, QListWidget) else None


def _enable_contains_completer(combo: QComboBox) -> None:
    labels = [
        combo.itemText(index)
        for index in range(combo.count())
        if combo.itemText(index) and combo.itemText(index) != "(vazio)"
    ]
    completer = QCompleter(labels, combo)
    completer.setCaseSensitivity(Qt.CaseInsensitive)
    completer.setFilterMode(Qt.MatchContains)
    completer.setCompletionMode(QCompleter.PopupCompletion)
    combo.setCompleter(completer)


def _split_enum_list(value: Any) -> list[str]:
    if isinstance(value, (list, tuple, set)):
        return [str(item).strip() for item in value if str(item).strip()]
    text = str(value or "").strip().strip("[]")
    if not text:
        return []
    return [part.strip().strip('"') for part in text.replace(";", ",").split(",") if part.strip()]


def _is_yes(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() in YES_VALUES
