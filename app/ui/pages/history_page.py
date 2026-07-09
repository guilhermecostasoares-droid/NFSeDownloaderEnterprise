from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from app.ui.components.data_table import DataTable


class HistoryPage(QWidget):
    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        layout = QVBoxLayout(self)
        title = QLabel("Histórico de downloads")
        title.setStyleSheet("font-size:22px; font-weight:bold;")
        layout.addWidget(title)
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
        self.controller.item_completed.connect(lambda _result: self.refresh())
        self.refresh()

    def refresh(self):
        rows = []
        for record in self.controller.history():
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
