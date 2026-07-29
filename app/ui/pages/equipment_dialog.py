from __future__ import annotations

from datetime import datetime

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.services.equipment_governance_service import (
    EQUIPMENT_TABLE_HEADERS,
    FORKLIFT_CHECKLIST_ITEMS,
)
from app.ui.components.data_table import DataTable


class EquipmentDialog(QDialog):
    def __init__(self, equipment=None, parent=None, *, controller=None):
        super().__init__(parent)
        self.equipment = equipment
        self.controller = controller
        self.setWindowTitle("Equipamento")
        self.resize(620, 520)
        self._build_ui()
        if equipment is not None:
            self._load_equipment(equipment)

    def _build_ui(self):
        layout = QVBoxLayout(self)

        self.tabs = QTabWidget()
        self.tabs.addTab(self._build_identification_tab(), "Identificacao")
        self.tabs.addTab(self._build_control_tab(), "Governanca")
        if self.equipment is not None and self.controller is not None:
            for table_name, label in (
                ("Manutencoes", "Manutenções"),
                ("Inspecoes", "Inspeções"),
                ("Homologacoes", "Homologacoes"),
                ("Checklists Empilhadeiras", "Checklists"),
                ("Pecas Criticas", "Pecas criticas"),
                ("Documentos", "Documentos"),
                ("Movimentacoes", "Movimentações"),
            ):
                self.tabs.addTab(
                    EquipmentRelatedTab(
                        self.controller,
                        table_name,
                        self.equipment.equipment_id,
                        self,
                    ),
                    label,
                )
            self.tabs.currentChanged.connect(self._load_current_related_tab)
        layout.addWidget(self.tabs, 1)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _load_current_related_tab(self, index: int):
        widget = self.tabs.widget(index)
        if hasattr(widget, "ensure_loaded"):
            widget.ensure_loaded()

    def _build_identification_tab(self):
        tab = QWidget()
        form = QFormLayout(tab)
        self.equipment_type = QComboBox()
        self.equipment_type.addItems(["Empilhadeira", "Ponte Rolante", "Paleteira", "Carregador"])
        self.code = QLineEdit()
        self.description = QLineEdit()
        self.manufacturer = QLineEdit()
        self.model = QLineEdit()
        self.serial = QLineEdit()
        self.year = QLineEdit()
        self.capacity_kg = QLineEdit()

        form.addRow("Tipo", self.equipment_type)
        form.addRow("Codigo", self.code)
        form.addRow("Descricao", self.description)
        form.addRow("Fabricante", self.manufacturer)
        form.addRow("Modelo", self.model)
        form.addRow("Serie", self.serial)
        form.addRow("Ano", self.year)
        form.addRow("Capacidade kg", self.capacity_kg)
        return tab

    def _build_control_tab(self):
        tab = QWidget()
        form = QFormLayout(tab)
        self.cost_center = QLineEdit()
        self.current_location = QLineEdit()
        self.responsible = QLineEdit()
        self.status = QComboBox()
        self.status.addItems(["Ativo", "Inativo", "Em manutencao", "Interditado"])
        self.criticality = QComboBox()
        self.criticality.addItems(["Baixa", "Media", "Alta"])
        self.hourmeter = QLineEdit()
        self.last_inspection = QLineEdit()
        self.next_preventive = QLineEdit()
        self.notes = QPlainTextEdit()
        self.notes.setFixedHeight(100)

        form.addRow("Centro de custo", self.cost_center)
        form.addRow("Localizacao atual", self.current_location)
        form.addRow("Responsavel", self.responsible)
        form.addRow("Status", self.status)
        form.addRow("Criticidade", self.criticality)
        form.addRow("Horimetro atual", self.hourmeter)
        form.addRow("Ultima inspecao", self.last_inspection)
        form.addRow("Proxima preventiva", self.next_preventive)
        form.addRow("Observacoes", self.notes)
        return tab

    def _load_equipment(self, equipment):
        self.equipment_type.setCurrentText(equipment.equipment_type or "Empilhadeira")
        self.code.setText(equipment.code)
        self.description.setText(equipment.description)
        self.manufacturer.setText(equipment.manufacturer)
        self.model.setText(equipment.model)
        self.serial.setText(equipment.serial)
        self.year.setText(equipment.year)
        self.capacity_kg.setText(equipment.capacity_kg)
        self.cost_center.setText(equipment.cost_center)
        self.current_location.setText(equipment.current_location)
        self.responsible.setText(equipment.responsible)
        self.status.setCurrentText(equipment.status or "Ativo")
        self.criticality.setCurrentText(equipment.criticality or "Media")
        self.hourmeter.setText(equipment.hourmeter)
        self.last_inspection.setText(equipment.last_inspection)
        self.next_preventive.setText(equipment.next_preventive)
        self.notes.setPlainText(equipment.notes)

    def values(self) -> dict:
        return {
            "Tipo": self.equipment_type.currentText(),
            "Codigo": self.code.text(),
            "Descricao": self.description.text(),
            "Fabricante": self.manufacturer.text(),
            "Modelo": self.model.text(),
            "Serie": self.serial.text(),
            "Ano": self.year.text(),
            "CapacidadeKg": self.capacity_kg.text(),
            "CentroCusto": self.cost_center.text(),
            "LocalizacaoAtual": self.current_location.text(),
            "Responsavel": self.responsible.text(),
            "Status": self.status.currentText(),
            "Criticidade": self.criticality.currentText(),
            "HorimetroAtual": self.hourmeter.text(),
            "UltimaInspecao": self.last_inspection.text(),
            "ProximaPreventiva": self.next_preventive.text(),
            "Observacoes": self.notes.toPlainText(),
        }


class EquipmentRelatedRecordDialog(QDialog):
    def __init__(
        self,
        table_name: str,
        equipment_id: str,
        record=None,
        parent=None,
        current_user: dict | None = None,
    ):
        super().__init__(parent)
        self.table_name = table_name
        self.equipment_id = equipment_id
        self.current_user = current_user or {}
        self.record = self._with_defaults(dict(record or {}))
        self.fields = {}
        self.setWindowTitle(f"{table_name} do equipamento")
        self.resize(760, 700)

        layout = QVBoxLayout(self)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        form_host = QWidget()
        form = QFormLayout(form_host)
        form.setFieldGrowthPolicy(QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        form.setVerticalSpacing(10)
        headers = EQUIPMENT_TABLE_HEADERS[table_name]
        key_column = headers[0]
        for header in headers:
            if header in {key_column, "EquipamentoId"}:
                continue
            field = self._build_field(header)
            self.fields[header] = field
            form.addRow(self._field_label(header), field)
        scroll.setWidget(form_host)
        layout.addWidget(scroll, 1)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def values(self):
        values = dict(self.record)
        values["EquipamentoId"] = self.equipment_id
        for header, field in self.fields.items():
            values[header] = self._field_value(field)
        return values

    def _build_field(self, header: str):
        current = str(self.record.get(header) or "")
        if self.table_name == "Checklists Empilhadeiras" and header.startswith("Item"):
            return self._build_checklist_response_field(current)
        if header == "EstadoDecisao":
            field = QComboBox()
            field.addItems(["", "Submetido", "Aprovado", "Aprovado com restricao", "Reprovado"])
            field.setCurrentText(current)
            return field
        if header == "ResultadoGeral":
            field = QComboBox()
            field.addItems(["", "Aprovado", "Reprovado", "Parcial", "Interditado"])
            field.setCurrentText(current)
            return field
        if header == "Criticidade":
            field = QComboBox()
            field.addItems(["", "Baixa", "Media", "Alta"])
            field.setCurrentText(current)
            return field
        if header in {"Observacoes", "Parecer", "NaoConformidades", "AcaoRecomendada"}:
            field = QPlainTextEdit()
            field.setPlainText(current)
            field.setMinimumHeight(80)
            return field
        field = QLineEdit()
        field.setText(current)
        return field

    def _with_defaults(self, values: dict) -> dict:
        if values:
            return values
        now = datetime.now()
        user_name = str(
            self.current_user.get("name")
            or self.current_user.get("Nome")
            or self.current_user.get("username")
            or ""
        ).strip()
        result = dict(values)
        for column in EQUIPMENT_TABLE_HEADERS.get(self.table_name, []):
            if result.get(column) not in (None, ""):
                continue
            if column == "DataHora":
                result[column] = now.strftime("%d/%m/%Y %H:%M:%S")
            elif column in {
                "DataSubmissao",
                "DataInspecao",
                "DataAbertura",
                "UltimaConferencia",
            }:
                result[column] = now.strftime("%d/%m/%Y")
            elif column in {"Responsavel", "Operador"} and user_name:
                result[column] = user_name
            elif column == "Filial":
                result[column] = str(self.current_user.get("Filial") or "TSG - JML")
            elif column == "EstadoDecisao":
                result[column] = "Submetido"
            elif column == "Status":
                result[column] = "Aberto"
        return result

    def _field_label(self, header: str):
        if self.table_name == "Checklists Empilhadeiras" and header.startswith("Item"):
            index = _item_index(header)
            if index is not None and index < len(FORKLIFT_CHECKLIST_ITEMS):
                label = QLabel(f"{index + 1}. {FORKLIFT_CHECKLIST_ITEMS[index]}")
                label.setWordWrap(True)
                label.setMinimumWidth(320)
                label.setStyleSheet("font-weight: 600; color: #18212F;")
                return label
        return header

    @staticmethod
    def _build_checklist_response_field(current: str):
        field = QWidget()
        layout = QHBoxLayout(field)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(18)

        group = QButtonGroup(field)
        group.setExclusive(True)
        for value in ("S", "N", "P", "NA"):
            checkbox = QCheckBox(value)
            checkbox.setMinimumWidth(48)
            group.addButton(checkbox)
            layout.addWidget(checkbox)
            if current.strip().upper() == value:
                checkbox.setChecked(True)
        layout.addStretch()
        field._checklist_button_group = group
        return field

    @staticmethod
    def _field_value(field) -> str:
        group = getattr(field, "_checklist_button_group", None)
        if group is not None:
            checked = group.checkedButton()
            return checked.text().strip() if checked is not None else ""
        if isinstance(field, QComboBox):
            return field.currentText().strip()
        if isinstance(field, QPlainTextEdit):
            return field.toPlainText().strip()
        return field.text().strip()


def _item_index(header: str) -> int | None:
    try:
        return int(header.replace("Item", "")) - 1
    except ValueError:
        return None


class EquipmentRelatedTab(QWidget):
    def __init__(self, controller, table_name: str, equipment_id: str, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.table_name = table_name
        self.equipment_id = equipment_id
        self.rows = []
        self.headers = EQUIPMENT_TABLE_HEADERS[table_name]
        self._loaded = False
        self._build_ui()

    def ensure_loaded(self):
        if not self._loaded:
            self.refresh()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        actions = QHBoxLayout()
        actions.addStretch()
        actions_config = [
            ("Adicionar", self.add_record),
            ("Editar", self.edit_record),
            ("Excluir", self.delete_record),
            ("Atualizar", self.refresh),
        ]
        if self.table_name == "Checklists Empilhadeiras":
            actions_config.insert(3, ("Exportar PDF", self.export_pdf))
        for text, handler in actions_config:
            button = QPushButton(text)
            button.clicked.connect(handler)
            actions.addWidget(button)
        layout.addLayout(actions)
        display_headers = [h for h in self.headers if h not in {self.headers[0], "EquipamentoId"}]
        self.table = DataTable(display_headers)
        self.table.doubleClicked.connect(self.edit_record)
        layout.addWidget(self.table, 1)

    def refresh(self):
        try:
            self.rows = list(self.controller.find_related(self.table_name, self.equipment_id))
        except Exception as error:
            self.rows = []
            QMessageBox.critical(self, self.table_name, str(error))
        display_headers = [h for h in self.headers if h not in {self.headers[0], "EquipamentoId"}]
        self.table.set_data(
            [[row.get(header, "") for header in display_headers] for row in self.rows],
            record_ids=[str(row.get(self.headers[0]) or "") for row in self.rows],
        )
        self._loaded = True

    def _selected(self):
        row_index = self.table.selected_row()
        record_id = self.table.record_id_at_row(row_index)
        return next(
            (row for row in self.rows if str(row.get(self.headers[0]) or "") == str(record_id)),
            None,
        )

    def add_record(self):
        dialog = EquipmentRelatedRecordDialog(
            self.table_name,
            self.equipment_id,
            parent=self,
            current_user=self._current_user(),
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.controller.add_related(self.table_name, self.equipment_id, dialog.values())
            self.refresh()
        except Exception as error:
            QMessageBox.critical(self, self.table_name, str(error))

    def edit_record(self, *_args):
        record = self._selected()
        if record is None:
            QMessageBox.information(self, self.table_name, "Selecione um registro.")
            return
        dialog = EquipmentRelatedRecordDialog(
            self.table_name,
            self.equipment_id,
            record=record,
            parent=self,
            current_user=self._current_user(),
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.controller.edit_related(self.table_name, dialog.values())
            self.refresh()
        except Exception as error:
            QMessageBox.critical(self, self.table_name, str(error))

    def delete_record(self):
        record = self._selected()
        if record is None:
            QMessageBox.information(self, self.table_name, "Selecione um registro.")
            return
        answer = QMessageBox.question(
            self,
            self.table_name,
            "Deseja excluir o registro selecionado?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.controller.delete_related(self.table_name, record)
            self.refresh()
        except Exception as error:
            QMessageBox.critical(self, self.table_name, str(error))

    def export_pdf(self):
        record = self._selected()
        if record is None:
            QMessageBox.information(self, self.table_name, "Selecione um checklist.")
            return
        try:
            path = self.controller.export_forklift_checklist_pdf(record)
            self.refresh()
            QMessageBox.information(self, "Checklist", f"PDF gerado:\n{path}")
        except Exception as error:
            QMessageBox.critical(self, "Checklist", str(error))

    def _current_user(self) -> dict:
        config = getattr(self.controller, "config", None)
        if hasattr(config, "get"):
            user = config.get("current_user", {})
            return user if isinstance(user, dict) else {}
        if isinstance(config, dict):
            user = config.get("current_user", {})
            return user if isinstance(user, dict) else {}
        return {}
