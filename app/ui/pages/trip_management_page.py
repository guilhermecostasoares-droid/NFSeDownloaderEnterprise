from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)


class TripFromCtePage(QWidget):
    FIELD_LABELS = {
        "trip_number": "Numero viagem",
        "operation_origin": "Origem operacional",
        "origin_address": "Endereco origem",
        "origin_city": "Cidade origem",
        "origin_state": "UF origem",
        "destination_address": "Endereco destino",
        "destination_city": "Cidade destino",
        "destination_state": "UF destino",
        "tractor_plate": "Placa cavalo",
        "trailer_plates": "Placas carretas",
        "driver_name": "Motorista",
        "driver_document": "CPF motorista",
        "distance_km": "Distancia km",
        "planned_departure_at": "Saida prevista",
        "planned_arrival_at": "Chegada prevista",
        "cargo_value": "Valor carga",
        "freight_value": "Valor frete",
        "weight": "Peso",
        "volumes": "Volumes",
    }

    def __init__(self, controller):
        super().__init__()
        self.controller = controller
        self.fields: dict[str, QLineEdit | QTextEdit] = {}
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(14)
        title = QLabel("Criar viagem a partir do CT-e")
        title.setStyleSheet("font-size: 22px; font-weight: 700; color: #18212F;")
        subtitle = QLabel("Carrega os dados do CT-e e solicita apenas os campos que ainda faltam para MDF-e, CIOT e contrato terceiro.")
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet("color: #5c6778; font-size: 13px;")
        layout.addWidget(title)
        layout.addWidget(subtitle)

        selector = QHBoxLayout()
        self.cte_id = QLineEdit()
        self.cte_id.setPlaceholderText("ID do CT-e")
        self.load_button = QPushButton("Carregar CT-e")
        selector.addWidget(QLabel("CT-e ID"))
        selector.addWidget(self.cte_id, 1)
        selector.addWidget(self.load_button)
        layout.addLayout(selector)

        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet("color: #5c6778; font-size: 12px;")
        layout.addWidget(self.status_label)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        for key, label in self.FIELD_LABELS.items():
            widget = QLineEdit()
            self.fields[key] = widget
            form.addRow(label, widget)
        notes = QTextEdit()
        notes.setFixedHeight(90)
        self.fields["notes"] = notes
        form.addRow("Observacoes", notes)
        layout.addLayout(form, 1)

        actions = QHBoxLayout()
        self.create_button = QPushButton("Criar viagem")
        actions.addStretch()
        actions.addWidget(self.create_button)
        layout.addLayout(actions)

        self.load_button.clicked.connect(self._load_cte)
        self.create_button.clicked.connect(self._create_trip)

    def _load_cte(self):
        try:
            suggestion = self.controller.suggest_trip_from_cte(int(self.cte_id.text()))
        except Exception as error:
            QMessageBox.critical(self, "CT-e", str(error))
            return
        values = suggestion.get("values") or {}
        for key, widget in self.fields.items():
            value = values.get(key, "")
            if isinstance(widget, QTextEdit):
                widget.setPlainText(str(value or ""))
            else:
                widget.setText(str(value or ""))
        missing = suggestion.get("missing_fields") or []
        self.status_label.setText(
            "Campos pendentes: " + ", ".join(missing)
            if missing
            else "CT-e contem os dados principais para criar a viagem."
        )

    def _create_trip(self):
        try:
            cte_id = int(self.cte_id.text())
            trip_id = self.controller.create_trip_from_cte(cte_id, self._values())
            QMessageBox.information(self, "Viagem", f"Viagem criada: ID {trip_id}.")
        except Exception as error:
            QMessageBox.critical(self, "Viagem", str(error))

    def _values(self) -> dict:
        values = {}
        for key, widget in self.fields.items():
            if isinstance(widget, QTextEdit):
                values[key] = widget.toPlainText()
            else:
                values[key] = widget.text()
        return values
