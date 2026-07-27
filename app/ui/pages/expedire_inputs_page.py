from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from app.ui.workers.appsheet_worker import AppSheetWorker


class ExpedireInputsPage(QWidget):
    """Tela de carga inicial por modelos de planilha."""

    def __init__(self, *, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self._worker: AppSheetWorker | None = None
        self._specs = list(self.controller.input_specs())
        self.setObjectName("ExpedireInputsPage")
        self._build_ui()
        self._select_first()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(34, 30, 34, 30)
        layout.setSpacing(18)

        eyebrow = QLabel("CONSOLIDACAO INICIAL")
        eyebrow.setObjectName("MenuEyebrow")
        title = QLabel("Inputs do Expedire")
        title.setObjectName("MenuTitle")
        subtitle = QLabel(
            "Baixe o modelo correto, preencha a planilha e importe para consolidar "
            "cadastros, operacao, fiscal e governanca."
        )
        subtitle.setWordWrap(True)
        subtitle.setObjectName("MenuSubtitle")
        layout.addWidget(eyebrow)
        layout.addWidget(title)
        layout.addWidget(subtitle)

        body = QHBoxLayout()
        body.setSpacing(18)

        self.list_widget = QListWidget()
        self.list_widget.setObjectName("InputTemplateList")
        self.list_widget.setMinimumWidth(310)
        self.list_widget.currentRowChanged.connect(self._on_spec_changed)
        for spec in self._specs:
            item = QListWidgetItem(f"{spec.tag}  |  {spec.label}")
            item.setData(Qt.ItemDataRole.UserRole, spec.template_id)
            self.list_widget.addItem(item)
        body.addWidget(self.list_widget, 0)

        panel = QFrame()
        panel.setObjectName("InputDetailPanel")
        panel_layout = QVBoxLayout(panel)
        panel_layout.setContentsMargins(22, 20, 22, 20)
        panel_layout.setSpacing(14)

        self.tag_label = QLabel("")
        self.tag_label.setObjectName("InputTag")
        self.title_label = QLabel("")
        self.title_label.setObjectName("InputTitle")
        self.description_label = QLabel("")
        self.description_label.setWordWrap(True)
        self.description_label.setObjectName("InputDescription")

        panel_layout.addWidget(self.tag_label)
        panel_layout.addWidget(self.title_label)
        panel_layout.addWidget(self.description_label)

        self.sheet_table = QTableWidget(0, 4)
        self.sheet_table.setObjectName("InputSheetTable")
        self.sheet_table.setHorizontalHeaderLabels(
            ["Aba", "Tabela destino", "Obrigatorios", "Colunas"]
        )
        self.sheet_table.verticalHeader().setVisible(False)
        self.sheet_table.horizontalHeader().setStretchLastSection(True)
        self.sheet_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.sheet_table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        panel_layout.addWidget(self.sheet_table, 1)

        actions = QHBoxLayout()
        actions.setSpacing(10)
        self.download_button = QPushButton("Baixar modelo")
        self.download_button.setObjectName("SecondaryButton")
        self.download_button.clicked.connect(self._download_template)
        self.import_button = QPushButton("Importar planilha")
        self.import_button.setObjectName("PrimaryButton")
        self.import_button.clicked.connect(self._import_template)
        actions.addStretch()
        actions.addWidget(self.download_button)
        actions.addWidget(self.import_button)
        panel_layout.addLayout(actions)

        self.status_label = QLabel("Selecione um modelo para iniciar.")
        self.status_label.setObjectName("InputStatus")
        panel_layout.addWidget(self.status_label)

        body.addWidget(panel, 1)
        layout.addLayout(body, 1)

    def _select_first(self):
        if self.list_widget.count():
            self.list_widget.setCurrentRow(0)

    def _current_spec(self):
        row = self.list_widget.currentRow()
        if row < 0 or row >= len(self._specs):
            return None
        return self._specs[row]

    def _on_spec_changed(self, _row: int):
        spec = self._current_spec()
        if spec is None:
            return
        self.tag_label.setText(spec.tag.upper())
        self.title_label.setText(spec.label)
        self.description_label.setText(spec.description)
        self.status_label.setText(f"Modelo esperado: {spec.file_name}")
        self.sheet_table.setRowCount(len(spec.sheets))
        for row, sheet in enumerate(spec.sheets):
            values = (
                sheet.sheet_name,
                sheet.target_table,
                ", ".join(sheet.required),
                ", ".join(sheet.columns),
            )
            for column, value in enumerate(values):
                item = QTableWidgetItem(value)
                item.setToolTip(value)
                self.sheet_table.setItem(row, column, item)
        self.sheet_table.resizeColumnsToContents()

    def _download_template(self):
        spec = self._current_spec()
        if spec is None:
            return
        target, _ = QFileDialog.getSaveFileName(
            self,
            "Salvar modelo",
            str(Path.home() / "Downloads" / spec.file_name),
            "Planilhas Excel (*.xlsx)",
        )
        if not target:
            return
        try:
            path = self.controller.copy_input_template(spec.template_id, target)
        except Exception as exc:  # noqa: BLE001 - mensagem operacional
            QMessageBox.critical(self, "Modelo indisponivel", str(exc))
            return
        self.status_label.setText(f"Modelo salvo em {path}")

    def _import_template(self):
        spec = self._current_spec()
        if spec is None:
            return
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Selecionar planilha preenchida",
            str(Path.home() / "Downloads"),
            "Planilhas Excel (*.xlsx *.xlsm)",
        )
        if not path:
            return
        self._set_busy(True, "Importando planilha...")

        def operation():
            return self.controller.import_input_workbook(spec.template_id, path)

        self._worker = AppSheetWorker(operation, parent=self)
        self._worker.succeeded.connect(self._on_import_succeeded)
        self._worker.failed.connect(self._on_import_failed)
        self._worker.finished_safe.connect(lambda: self._set_busy(False))
        self._worker.start()

    def _set_busy(self, busy: bool, message: str | None = None):
        self.download_button.setEnabled(not busy)
        self.import_button.setEnabled(not busy)
        self.list_widget.setEnabled(not busy)
        if message:
            self.status_label.setText(message)

    def _on_import_succeeded(self, result: dict):
        imported = result.get("imported") or {}
        details = "; ".join(
            f"{table}: {count}" for table, count in imported.items()
        )
        total = int(result.get("total_rows") or 0)
        self.status_label.setText(f"Importacao concluida. {total} linhas. {details}")
        QMessageBox.information(
            self,
            "Importacao concluida",
            f"{total} linhas importadas para a base do Expedire.",
        )

    def _on_import_failed(self, message: str):
        self.status_label.setText(f"Falha na importacao: {message}")
        QMessageBox.critical(self, "Falha na importacao", message)
