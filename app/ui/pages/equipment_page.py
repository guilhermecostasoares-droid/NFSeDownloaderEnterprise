from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.ui.components.data_table import DataTable
from app.ui.pages.equipment_dialog import EquipmentDialog

TABLE_HEADERS = [
    "Codigo",
    "Tipo",
    "Descricao",
    "Status",
    "Criticidade",
    "Localizacao",
    "Responsavel",
    "Horimetro",
    "Prox. preventiva",
]


class EquipmentPage(QWidget):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.current_records = []
        self.setObjectName("EquipmentPage")
        self._build_ui()
        self._connect_events()
        self._show_filter_prompt()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)

        header = QHBoxLayout()
        title_block = QVBoxLayout()
        title = QLabel("Governanca de Equipamentos")
        title.setStyleSheet("font-size: 22px; font-weight: 700; color: #1a2332;")
        subtitle = QLabel("Cadastro e acompanhamento dos equipamentos operacionais do Expedire.")
        subtitle.setStyleSheet("color: #5c6778; font-size: 13px;")
        subtitle.setWordWrap(True)
        title_block.addWidget(title)
        title_block.addWidget(subtitle)
        header.addLayout(title_block, 1)

        self.count_badge = QLabel("0 equipamentos")
        self.count_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.count_badge.setStyleSheet(
            "background: #eef4fc; color: #2e86de; font-weight: 600; "
            "padding: 8px 16px; border-radius: 20px; min-width: 130px;"
        )
        header.addWidget(self.count_badge)
        layout.addLayout(header)

        toolbar = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText("Buscar por codigo, descricao, localizacao ou responsavel...")
        self.search_edit.setMinimumHeight(38)
        self.search_edit.setClearButtonEnabled(True)
        self.status_filter = QComboBox()
        self.status_filter.addItem("Status: todos", "")
        for value in ("Ativo", "Inativo", "Em manutencao", "Interditado"):
            self.status_filter.addItem(f"Status: {value}", value)
        self.type_filter = QComboBox()
        self.type_filter.addItem("Tipo: todos", "")
        for value in ("Empilhadeira", "Ponte Rolante", "Caminhao", "Outro"):
            self.type_filter.addItem(f"Tipo: {value}", value)
        self.criticality_filter = QComboBox()
        self.criticality_filter.addItem("Criticidade: todas", "")
        for value in ("Alta", "Media", "Baixa"):
            self.criticality_filter.addItem(f"Criticidade: {value}", value)
        self.new_button = QPushButton("Novo")
        self.edit_button = QPushButton("Editar")
        self.delete_button = QPushButton("Excluir")
        self.refresh_button = QPushButton("Atualizar")
        for button in (self.new_button, self.edit_button, self.delete_button, self.refresh_button):
            button.setMinimumHeight(38)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
        toolbar.addWidget(self.search_edit, 1)
        toolbar.addWidget(self.status_filter)
        toolbar.addWidget(self.type_filter)
        toolbar.addWidget(self.criticality_filter)
        toolbar.addWidget(self.new_button)
        toolbar.addWidget(self.edit_button)
        toolbar.addWidget(self.delete_button)
        toolbar.addWidget(self.refresh_button)
        layout.addLayout(toolbar)

        self.table = DataTable(TABLE_HEADERS)
        self.table.setMinimumHeight(520)
        layout.addWidget(self.table, 1)

        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #5c6778; font-size: 12px;")
        layout.addWidget(self.status_label)

    def _connect_events(self):
        self.search_edit.returnPressed.connect(self.refresh)
        self.search_edit.textChanged.connect(self._on_search_changed)
        self.status_filter.currentIndexChanged.connect(self.refresh)
        self.type_filter.currentIndexChanged.connect(self.refresh)
        self.criticality_filter.currentIndexChanged.connect(self.refresh)
        self.new_button.clicked.connect(self.create_equipment)
        self.edit_button.clicked.connect(self.edit_selected)
        self.delete_button.clicked.connect(self.delete_selected)
        self.refresh_button.clicked.connect(self.refresh)
        self.table.doubleClicked.connect(self._edit_from_table)

    def _on_search_changed(self):
        if not self.search_edit.text().strip():
            if self._has_filters():
                self.refresh()
            else:
                self._show_filter_prompt()

    def _has_filters(self):
        return any(
            [
                self.search_edit.text().strip(),
                self.status_filter.currentData(),
                self.type_filter.currentData(),
                self.criticality_filter.currentData(),
            ]
        )

    def refresh(self):
        if not self.controller.is_configured():
            self.current_records = []
            self.table.set_data([])
            self.count_badge.setText("0 equipamentos")
            self.status_label.setText("Configure equipment_governance.spreadsheet_id para usar a governanca.")
            return
        if not self._has_filters():
            self._show_filter_prompt()
            return
        try:
            records = self.controller.list_equipments(
                term=self.search_edit.text().strip(),
                status=str(self.status_filter.currentData() or ""),
                equipment_type=str(self.type_filter.currentData() or ""),
                criticality=str(self.criticality_filter.currentData() or ""),
            )
        except Exception as error:
            self.current_records = []
            self.table.set_data([])
            self.status_label.setText(str(error))
            return
        self.current_records = records
        self.table.set_data(
            [
                [
                    record.code,
                    record.equipment_type,
                    record.description,
                    record.status,
                    record.criticality,
                    record.current_location,
                    record.responsible,
                    record.hourmeter,
                    record.next_preventive,
                ]
                for record in records
            ],
            record_ids=[record.equipment_id for record in records],
        )
        label = "equipamento" if len(records) == 1 else "equipamentos"
        self.count_badge.setText(f"{len(records)} {label}")
        self.status_label.setText(f"Exibindo {len(records)} {label}.")

    def _show_filter_prompt(self):
        self.current_records = []
        self.table.set_data([])
        self.count_badge.setText("0 equipamentos")
        self.status_label.setText(
            "Informe uma busca ou selecione status, tipo ou criticidade para carregar equipamentos."
        )

    def _selected(self):
        row = self.table.selected_row()
        record_id = self.table.record_id_at_row(row)
        if not record_id:
            return None
        return next((record for record in self.current_records if record.equipment_id == record_id), None)

    def create_equipment(self):
        dialog = EquipmentDialog(parent=self, controller=self.controller)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.controller.create_equipment(dialog.values())
            self.refresh()
            QMessageBox.information(self, "Equipamentos", "Equipamento cadastrado com sucesso.")
        except Exception as error:
            QMessageBox.critical(self, "Equipamentos", str(error))

    def edit_selected(self):
        record = self._selected()
        if record is None:
            QMessageBox.information(self, "Editar", "Selecione um equipamento.")
            return
        self.edit_equipment(record)

    def _edit_from_table(self):
        record = self._selected()
        if record is not None:
            self.edit_equipment(record)

    def edit_equipment(self, record):
        dialog = EquipmentDialog(record, self, controller=self.controller)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            self.controller.update_equipment(record.equipment_id, dialog.values())
            self.refresh()
            QMessageBox.information(self, "Equipamentos", "Equipamento atualizado com sucesso.")
        except Exception as error:
            QMessageBox.critical(self, "Equipamentos", str(error))

    def delete_selected(self):
        record = self._selected()
        if record is None:
            QMessageBox.information(self, "Excluir", "Selecione um equipamento.")
            return
        answer = QMessageBox.question(
            self,
            "Excluir equipamento",
            f"Deseja excluir {record.code} - {record.description}?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            self.controller.delete_equipment(record.equipment_id)
            self.refresh()
            QMessageBox.information(self, "Equipamentos", "Equipamento excluido com sucesso.")
        except Exception as error:
            QMessageBox.critical(self, "Equipamentos", str(error))
