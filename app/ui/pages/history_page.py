from datetime import datetime

from PySide6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from app.ui.components.data_table import DataTable


class HistoryPage(QWidget):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        layout = QVBoxLayout(self)
        title = QLabel("Histórico de downloads")
        title.setStyleSheet("font-size:22px; font-weight:bold;")
        layout.addWidget(title)

        filters = QHBoxLayout()
        self.search_edit = QLineEdit()
        self.search_edit.setPlaceholderText(
            "Buscar NFS-e, chave, NF cliente, município ou arquivo..."
        )
        self.search_edit.setClearButtonEnabled(True)
        self.executed_start_edit = QLineEdit()
        self.executed_start_edit.setPlaceholderText("Executado de (dd/mm/aaaa)")
        self.executed_end_edit = QLineEdit()
        self.executed_end_edit.setPlaceholderText("Executado até (dd/mm/aaaa)")
        self.issue_start_edit = QLineEdit()
        self.issue_start_edit.setPlaceholderText("Emissão de")
        self.issue_end_edit = QLineEdit()
        self.issue_end_edit.setPlaceholderText("Emissão até")
        self.status_filter = QComboBox()
        self.status_filter.addItem("Status: todos", "")
        for value in ("Concluído", "Erro", "Ignorado"):
            self.status_filter.addItem(f"Status: {value}", value)
        self.upload_status_filter = QComboBox()
        self.upload_status_filter.addItem("Upload: todos", "")
        for value in ("Sim", "Pendente", "Erro"):
            self.upload_status_filter.addItem(f"Upload: {value}", value)
        for widget in (
            self.search_edit,
            self.executed_start_edit,
            self.executed_end_edit,
            self.issue_start_edit,
            self.issue_end_edit,
            self.status_filter,
            self.upload_status_filter,
        ):
            filters.addWidget(widget)
        layout.addLayout(filters)

        self.refresh_button = QPushButton("Atualizar")
        self.refresh_button.clicked.connect(self.refresh)
        layout.addWidget(self.refresh_button)
        self.table = DataTable(
            [
                "Executado em",
                "Data de emissão",
                "Número NFS-e",
                "Município",
                "XML",
                "PDF",
                "Status",
                "Detalhes",
            ]
        )
        layout.addWidget(self.table)
        self.status_label = QLabel("")
        self.status_label.setStyleSheet("color: #5c6778; font-size: 12px;")
        layout.addWidget(self.status_label)

        for edit in (
            self.search_edit,
            self.executed_start_edit,
            self.executed_end_edit,
            self.issue_start_edit,
            self.issue_end_edit,
        ):
            edit.returnPressed.connect(self.refresh)
            edit.textChanged.connect(self._show_prompt_if_empty)
        self.status_filter.currentIndexChanged.connect(self.refresh)
        self.upload_status_filter.currentIndexChanged.connect(self.refresh)
        self.controller.item_completed.connect(lambda _result: self.refresh())
        self._show_filter_prompt()

    def refresh(self):
        try:
            filters = self._current_filters()
        except ValueError as error:
            QMessageBox.warning(self, "Histórico", str(error))
            return
        if not self._has_filters(filters):
            self._show_filter_prompt()
            return

        rows = []
        for record in self.controller.history(filters=filters, limit=500):
            date = record.data_execucao
            if hasattr(date, "strftime"):
                date = date.strftime("%d/%m/%Y %H:%M:%S")
            rows.append(
                [
                    date or "",
                    record.data_emissao.strftime("%d/%m/%Y")
                    if record.data_emissao
                    else "",
                    record.numero_nfse,
                    record.municipio,
                    "Sim" if record.xml else "Não",
                    "Sim" if record.pdf else "Não",
                    record.status,
                    record.detalhes,
                ]
            )
        self.table.set_data(rows)
        self.status_label.setText(
            f"Exibindo {len(rows)} registro(s) do histórico filtrado."
        )

    def _current_filters(self):
        return {
            "term": self.search_edit.text().strip(),
            "executed_start": self._parse_date(self.executed_start_edit.text()),
            "executed_end": self._parse_date(self.executed_end_edit.text()),
            "issue_start": self._parse_date(self.issue_start_edit.text()),
            "issue_end": self._parse_date(self.issue_end_edit.text()),
            "status": self.status_filter.currentData() or "",
            "upload_status": self.upload_status_filter.currentData() or "",
        }

    @staticmethod
    def _has_filters(filters):
        return any(str(value or "").strip() for value in filters.values())

    @staticmethod
    def _parse_date(value):
        text = str(value or "").strip()
        if not text:
            return ""
        for date_format in ("%d/%m/%Y", "%Y-%m-%d"):
            try:
                return datetime.strptime(text, date_format).date()
            except ValueError:
                pass
        raise ValueError(f"Data inválida: {text}. Use dd/mm/aaaa.")

    def _show_prompt_if_empty(self):
        try:
            filters = self._current_filters()
        except ValueError:
            return
        if not self._has_filters(filters):
            self._show_filter_prompt()

    def _show_filter_prompt(self):
        self.table.set_data([])
        self.status_label.setText(
            "Informe período, status, upload ou busca para carregar o histórico."
        )
