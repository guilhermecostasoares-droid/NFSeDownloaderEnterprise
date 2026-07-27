from __future__ import annotations

import secrets
import uuid

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.services.appsheet.appsheet_manifest import TableDefinition
from app.services.appsheet.column_types import AppSheetType
from app.services.appsheet.column_widgets import (
    build_column_widget,
    read_column_widget,
    set_column_widget_value,
)
from app.services.appsheet.default_values import is_auto_managed_column
from app.services.appsheet.formula_engine import FormulaEngine
from app.services.appsheet.table_views import (
    column_display_name,
    form_columns_for,
    is_hidden_column,
    is_id_column,
    is_show_section_column,
)


def _generate_id(column_name: str) -> str:
    if column_name == "_Id":
        return secrets.token_hex(4)
    return str(uuid.uuid4())


class TerminalRecordDialog(QDialog):
    """Formulário dinâmico tipado (Date/Enum/YesNo/Ref/Number/Color)."""

    def __init__(
        self,
        table: TableDefinition,
        *,
        record: dict | None = None,
        initial_values: dict | None = None,
        parent=None,
        prepare_new_row=None,
        formula_engine: FormulaEngine | None = None,
        ref_options_loader=None,
    ):
        super().__init__(parent)
        self.table = table
        self._is_new = record is None
        self._fields: dict[str, QWidget] = {}
        self._formula_engine = formula_engine
        self._ref_options_loader = ref_options_loader
        self.setWindowTitle(f"{'Editar' if record else 'Novo'} — {table.name}")
        self.resize(760, 680)

        if self._is_new:
            if callable(prepare_new_row):
                self.record = prepare_new_row(table.name, {})
            else:
                self.record = {}
                for column in table.columns:
                    if is_id_column(column.name):
                        self.record[column.name] = _generate_id(column.name)
                for key_column in table.key_columns:
                    if key_column not in self.record:
                        self.record[key_column] = _generate_id(key_column)
            self.record.update(dict(initial_values or {}))
        else:
            self.record = dict(record or {})

        if self._formula_engine is not None:
            self.record = self._formula_engine.apply(table.name, self.record)

        self._build_ui()

    def _ordered_columns(self) -> list[str]:
        all_names = [column.name for column in self.table.columns]
        preferred = form_columns_for(self.table.name, all_names)
        if preferred:
            return preferred
        result: list[str] = []
        for column in self.table.columns:
            if is_hidden_column(column.name, self.table.name):
                continue
            if column.resolved_type().appsheet_type == AppSheetType.VIRTUAL:
                continue
            result.append(column.name)
        return result

    def _build_ui(self):
        layout = QVBoxLayout(self)

        info = QLabel(
            f"Cadastro: {self.table.name}."
        )
        info.setWordWrap(True)
        info.setStyleSheet("color: #5c6778; font-size: 12px;")
        layout.addWidget(info)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)

        form_host = QWidget()
        form = QFormLayout(form_host)
        form.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)

        for name in self._ordered_columns():
            display = column_display_name(self.table.name, name)
            if is_show_section_column(self.table.name, name):
                section = QLabel(display)
                section.setObjectName("AppSheetFormSection")
                section.setStyleSheet(
                    "font-weight: 700; font-size: 13px; color: #1e293b; "
                    "padding: 10px 0 2px 0; border-bottom: 1px solid #e2e8f0;"
                )
                form.addRow(section)
                continue

            column = self.table.column(name)
            if column is None:
                continue
            if column.resolved_type().appsheet_type == AppSheetType.VIRTUAL:
                continue
            if name.startswith("Related "):
                continue
            if (
                self._is_new
                and is_auto_managed_column(self.table, name)
                and self.record.get(name) not in (None, "")
            ):
                continue

            field = build_column_widget(
                column,
                value=self.record.get(column.name),
                is_new=self._is_new,
                ref_options_loader=self._ref_options_loader,
                on_changed=self._on_ref_changed if self._should_watch(column.name) else None,
            )
            if self._is_autofill_display_only(column.name):
                field.setEnabled(False)
            self._fields[column.name] = field
            type_label = column.resolved_type().appsheet_type.value
            label = f"{display} [{type_label}]" + (" *" if column.required else "")
            form.addRow(label, field)

            # Enum/combo sem on_changed nativo: conecta se for trigger de fórmula
            if (
                self._should_watch(column.name)
                and hasattr(field, "currentIndexChanged")
                and column.resolved_type().appsheet_type != AppSheetType.REF
            ):
                field.currentIndexChanged.connect(
                    lambda _i, n=column.name: self._on_ref_changed(n)
                )
            elif self._should_watch(column.name) and hasattr(field, "editingFinished"):
                field.editingFinished.connect(
                    lambda n=column.name: self._on_ref_changed(n)
                )

        if self.table.name == "Transportes":
            operation = self._fields.get("TipoOperacao")
            if hasattr(operation, "currentIndexChanged"):
                operation.currentIndexChanged.connect(self._apply_transport_rules)
            self._apply_transport_rules()

        scroll.setWidget(form_host)
        layout.addWidget(scroll, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _apply_transport_rules(self, *_args):
        if self.table.name != "Transportes":
            return
        operation_field = self._fields.get("TipoOperacao")
        destination = self._fields.get("Destino")
        if operation_field is None or destination is None:
            return
        if hasattr(operation_field, "currentData"):
            operation = str(operation_field.currentData() or operation_field.currentText())
        else:
            operation = str(getattr(operation_field, "text", lambda: "")())
        is_discharge = operation.strip().casefold() == "descarga"
        destination.setEnabled(not is_discharge)
        destination.setToolTip(
            "Destino fixo: Transportes São Geraldo"
            if is_discharge
            else "Selecione um ou mais destinos"
        )
        if is_discharge and hasattr(destination, "count"):
            fixed = "25284506000443"
            for index in range(destination.count()):
                item = destination.item(index)
                item.setSelected(str(item.data(Qt.UserRole) or "") == fixed)

    def _should_watch(self, column_name: str) -> bool:
        if self._formula_engine is None:
            return False
        return column_name in self._formula_engine.trigger_columns(self.table.name)

    def _is_autofill_display_only(self, column_name: str) -> bool:
        return self.table.name == "Prioridades Materiais" and column_name in {
            "Info1",
            "Quantidade em estoque",
        }

    def _on_ref_changed(self, column_name: str):
        if self._formula_engine is None:
            return
        values = self.values()
        updated = self._formula_engine.apply(
            self.table.name,
            values,
            changed_column=column_name,
        )
        for name, field in self._fields.items():
            if name == column_name:
                continue
            column = self.table.column(name)
            if column is None:
                continue
            new_value = updated.get(name)
            if new_value is None:
                continue
            set_column_widget_value(field, new_value, column)

    def values(self) -> dict:
        payload = {
            key: value
            for key, value in self.record.items()
            if not str(key).startswith("__")
        }
        for name, field in self._fields.items():
            column = self.table.column(name)
            if column is None:
                continue
            payload[name] = read_column_widget(field, column)
        if self._formula_engine is not None:
            payload = self._formula_engine.apply(self.table.name, payload)
        return payload
