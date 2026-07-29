from __future__ import annotations

from PySide6.QtCore import QDate, QDateTime, Qt, QTime
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateEdit,
    QDateTimeEdit,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from app.ui.components.data_table import DataTable

MODAL_OPTIONS = [
    ("Rodoviario", "01"),
    ("Aereo", "02"),
    ("Aquaviario", "03"),
    ("Ferroviario", "04"),
    ("Dutoviario", "05"),
    ("Multimodal", "06"),
]

SERVICE_TYPE_OPTIONS = [
    ("Normal", "0"),
    ("Subcontratacao", "1"),
    ("Redespacho", "2"),
    ("Redespacho intermediario", "3"),
    ("Servico vinculado multimodal", "4"),
]

CTE_TYPE_OPTIONS = [
    ("Normal", "0"),
    ("Complementar", "1"),
    ("Anulacao", "2"),
    ("Substituto", "3"),
]

TAKER_ROLE_OPTIONS = [
    ("Remetente", "remetente"),
    ("Destinatario", "destinatario"),
    ("Expedidor", "expedidor"),
    ("Recebedor", "recebedor"),
    ("Outros", "outros"),
]

INVOICE_REUSE_OPTIONS = [
    ("Bloquear mesma filial", "block_same_branch"),
    ("Permitir mesma filial", "allow_same_branch"),
]


class _CteBasePage(QWidget):
    def __init__(self, controller, title: str, subtitle: str):
        super().__init__()
        self.controller = controller
        self.title_text = title
        self.subtitle_text = subtitle
        self.fields: dict[str, object] = {}

    def _build_shell(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)

        header = QFrame()
        header.setObjectName("EnterpriseFormHeader")
        header_layout = QVBoxLayout(header)
        header_layout.setContentsMargins(14, 12, 14, 12)
        title = QLabel(self.title_text)
        title.setObjectName("EnterpriseFormTitle")
        subtitle = QLabel(self.subtitle_text)
        subtitle.setObjectName("EnterpriseFormSubtitle")
        subtitle.setWordWrap(True)
        header_layout.addWidget(title)
        header_layout.addWidget(subtitle)
        layout.addWidget(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        host = QWidget()
        self.form_layout = QVBoxLayout(host)
        self.form_layout.setContentsMargins(0, 0, 8, 0)
        self.form_layout.setSpacing(12)
        scroll.setWidget(host)
        layout.addWidget(scroll, 1)

        self.actions_layout = QHBoxLayout()
        self.actions_layout.setSpacing(8)
        self.actions_layout.addStretch()
        layout.addLayout(self.actions_layout)
        return layout

    def _section(self, title: str, fields: list[tuple]) -> QGroupBox:
        box = QGroupBox(title)
        box.setObjectName("EnterpriseFormSection")
        grid = QGridLayout(box)
        grid.setContentsMargins(12, 16, 12, 12)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)
        position = 0
        for spec in fields:
            key, label, kind, *extra = spec
            widget = self._make_widget(key, kind, extra)
            self.fields[key] = widget
            span = 4 if kind in {"multiline", "wide_text"} else 1
            row = position // 4
            column = position % 4
            if column + span > 4:
                position += 4 - column
                row = position // 4
                column = 0
            grid.addWidget(self._field_block(label, widget), row, column, 1, span)
            position += span
        self.form_layout.addWidget(box)
        return box

    def _field_block(self, label: str, widget: QWidget) -> QWidget:
        block = QWidget()
        block.setObjectName("EnterpriseFieldBlock")
        layout = QVBoxLayout(block)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)
        caption = QLabel(label)
        caption.setObjectName("EnterpriseFieldLabel")
        layout.addWidget(caption)
        layout.addWidget(widget)
        return block

    def _make_widget(self, key: str, kind: str, extra: list):
        kind = self._effective_widget_kind(key, kind)
        if kind == "choice":
            widget = QComboBox()
            for option in extra[0]:
                if isinstance(option, tuple):
                    text, value = option
                else:
                    text = value = option
                widget.addItem(text, value)
            return widget
        if kind == "bool":
            return QCheckBox()
        if kind in {"multiline", "wide_text"}:
            widget = QTextEdit()
            widget.setFixedHeight(96 if kind == "multiline" else 118)
            if extra:
                widget.setPlaceholderText(str(extra[0]))
            return widget
        if kind == "date":
            widget = QDateEdit()
            widget.setCalendarPopup(True)
            widget.setDisplayFormat("yyyy-MM-dd")
            widget.setMinimumDate(QDate(1900, 1, 1))
            widget.setSpecialValueText("")
            widget.setMinimumHeight(30)
            value = str(extra[0]) if extra else ""
            parsed = QDate.fromString(value[:10], "yyyy-MM-dd")
            widget.setDate(parsed if parsed.isValid() else widget.minimumDate())
            return widget
        if kind == "datetime":
            widget = QDateTimeEdit()
            widget.setCalendarPopup(True)
            widget.setDisplayFormat("yyyy-MM-dd HH:mm")
            widget.setMinimumDateTime(QDateTime(QDate(1900, 1, 1), QTime(0, 0)))
            widget.setSpecialValueText("")
            widget.setMinimumHeight(30)
            value = str(extra[0]) if extra else ""
            parsed = QDateTime.fromString(value[:16].replace("T", " "), "yyyy-MM-dd HH:mm")
            widget.setDateTime(parsed if parsed.isValid() else widget.minimumDateTime())
            return widget
        if kind in {"money", "decimal", "integer"}:
            widget = QDoubleSpinBox()
            widget.setRange(-999999999.99, 999999999.99)
            widget.setDecimals(0 if kind == "integer" else 2 if kind == "money" else 3)
            widget.setSingleStep(1)
            widget.setMinimumHeight(30)
            value = str(extra[0]) if extra else "0"
            try:
                widget.setValue(float(value.replace(".", "").replace(",", ".") if "," in value else value))
            except ValueError:
                widget.setValue(0)
            return widget
        widget = QLineEdit()
        value = str(extra[0]) if extra else ""
        if value:
            widget.setText(value)
        widget.setMinimumHeight(30)
        return widget

    @classmethod
    def _effective_widget_kind(cls, key: str, kind: str) -> str:
        if kind != "text":
            return kind
        text = key.casefold()
        if text in {"date_from", "date_to"} or text.endswith("_date"):
            return "date"
        if text.endswith("_at") or any(token in text for token in ("departure_at", "arrival_at")):
            return "datetime"
        if any(token in text for token in ("amount", "value", "valor", "freight", "cargo", "total")):
            return "money"
        if any(token in text for token in ("weight", "peso", "volumes")):
            return "decimal"
        if any(token in text for token in ("limit", "max_batches")):
            return "integer"
        return "text"

    def _add_action(self, label: str, *, primary: bool = False) -> QPushButton:
        button = QPushButton(label)
        button.setObjectName("AppSheetPrimaryButton" if primary else "SecondaryButton")
        self.actions_layout.addWidget(button)
        return button

    def _values(self) -> dict:
        result = {}
        for key, widget in self.fields.items():
            if isinstance(widget, QComboBox):
                result[key] = widget.currentData()
            elif isinstance(widget, QCheckBox):
                result[key] = widget.isChecked()
            elif isinstance(widget, QTextEdit):
                result[key] = widget.toPlainText()
            elif isinstance(widget, QDateEdit):
                result[key] = "" if widget.date() == widget.minimumDate() else widget.date().toString("yyyy-MM-dd")
            elif isinstance(widget, QDateTimeEdit):
                result[key] = (
                    ""
                    if widget.dateTime() == widget.minimumDateTime()
                    else widget.dateTime().toString("yyyy-MM-ddTHH:mm:ss")
                )
            elif isinstance(widget, QDoubleSpinBox):
                result[key] = int(widget.value()) if widget.decimals() == 0 else widget.value()
            elif isinstance(widget, QLineEdit):
                result[key] = widget.text()
        return result

    def _load_profiles(self, combo: QComboBox):
        combo.clear()
        combo.addItem("Sem perfil", "")
        for profile in self.controller.list_cte_profiles():
            label = f"{profile.get('id')} - {profile.get('name')}"
            combo.addItem(label, profile.get("id"))

    def _create_profile_from_certificate(self, combo: QComboBox | None = None):
        try:
            suggestion = self.controller.suggest_cte_profile_from_certificate()
        except Exception as error:
            QMessageBox.critical(self, "Perfil CT-e pelo A1", str(error))
            return
        from app.ui.pages.erp_foundation_page import ErpRecordDialog, MODULES

        config = {
            **MODULES["cte_profiles"],
            "title": "Criar perfil CT-e pelo certificado A1",
            "subtitle": (
                "Dados sugeridos pelo certificado instalado. Confira e complete IE, CFOP, CST "
                "e municipios antes de gravar."
            ),
        }
        dialog = ErpRecordDialog(
            config,
            record=suggestion,
            parent=self,
            controller=self.controller,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            profile_id = self.controller.create_cte_profile(dialog.values())
        except Exception as error:
            QMessageBox.critical(self, "Perfil CT-e pelo A1", str(error))
            return
        if combo is not None:
            self._load_profiles(combo)
            index = combo.findData(profile_id)
            if index >= 0:
                combo.setCurrentIndex(index)
        QMessageBox.information(self, "Perfil CT-e pelo A1", f"Perfil criado: ID {profile_id}.")


class CteManualPage(_CteBasePage):
    def __init__(self, controller):
        super().__init__(
            controller,
            "CT-e manual",
            "Criacao de rascunho CT-e em homologacao com preenchimento integral pelo operador.",
        )
        self._build_ui()

    def _build_ui(self):
        self._build_shell()
        self._section(
            "Perfil e documento",
            [
                ("profile_id", "Perfil", "choice", []),
                ("document_number", "Numero rascunho", "text"),
                ("transport_number", "Numero transporte", "text"),
                ("vehicle_plate", "Placa veiculo", "text"),
            ],
        )
        self.profile_combo = self.fields["profile_id"]
        self._load_profiles(self.profile_combo)
        self._section(
            "Emitente e regras fiscais",
            [
                ("issuer_cnpj", "CNPJ emitente", "text"),
                ("issuer_state_registration", "IE emitente", "text"),
                ("uf", "UF", "text", "MG"),
                ("series", "Serie", "text", "1"),
                ("cfop", "CFOP", "text"),
                ("cst", "CST", "text"),
                ("modal", "Modal", "choice", MODAL_OPTIONS),
                ("service_type", "Tipo servico", "choice", SERVICE_TYPE_OPTIONS),
                ("cte_type", "Tipo CT-e", "choice", CTE_TYPE_OPTIONS),
            ],
        )
        self._section(
            "Participantes",
            [
                ("service_taker_id", "Tomador ID", "text"),
                ("service_taker_document", "CNPJ/CPF tomador", "text"),
                ("service_taker_role", "Papel tomador", "choice", TAKER_ROLE_OPTIONS),
                ("sender_document", "CNPJ/CPF remetente", "text"),
                ("recipient_document", "CNPJ/CPF destinatario", "text"),
            ],
        )
        self._section(
            "Valores e origem/destino",
            [
                ("freight_value", "Valor frete", "text"),
                ("cargo_value", "Valor carga", "text"),
                ("gross_weight", "Peso bruto", "text"),
                ("volumes", "Volumes", "text"),
                ("origin_municipality_code", "Municipio origem IBGE", "text"),
                ("destination_municipality_code", "Municipio destino IBGE", "text"),
            ],
        )
        self._section(
            "Observacoes",
            [("general_observations", "Observacoes gerais", "multiline")],
        )
        self.form_layout.addStretch()
        self.refresh_button = self._add_action("Recarregar perfis")
        self.certificate_profile_button = self._add_action("Criar perfil pelo A1")
        self.create_button = self._add_action("Criar rascunho CT-e", primary=True)
        self.create_button.clicked.connect(self._create)
        self.certificate_profile_button.clicked.connect(lambda: self._create_profile_from_certificate(self.profile_combo))
        self.refresh_button.clicked.connect(lambda: self._load_profiles(self.profile_combo))

    def _create(self):
        try:
            document_id = self.controller.create_cte_manual_draft(self._values())
            QMessageBox.information(self, "CT-e manual", f"Rascunho CT-e criado: ID {document_id}.")
        except Exception as error:
            QMessageBox.critical(self, "CT-e manual", str(error))


class CteBatchPage(_CteBasePage):
    def __init__(self, controller):
        super().__init__(
            controller,
            "CT-e em lote por NF-e",
            "Criacao em lote por chave de NF-e, com um CT-e por nota ou CT-e unico consolidado e rateio do frete.",
        )
        self.preview_result: dict[str, object] = {}
        self._build_ui()

    def _build_ui(self):
        layout = self._build_shell()
        self._section(
            "1. NF-e para consulta",
            [
                ("access_keys", "Chaves NF-e", "wide_text", "Cole uma chave de NF-e por linha."),
            ],
        )
        self._section(
            "2. Perfil e regra fiscal",
            [
                ("profile_id", "Perfil", "choice", []),
                ("mode", "Modo", "choice", [("Um CT-e para cada NF-e", "one_per_invoice"), ("Um CT-e para todas as NF-e", "single_cte")]),
                ("allocation_method", "Rateio", "choice", [("Por peso da NF-e", "invoice_weight"), ("Por volume da NF-e", "volume")]),
                ("invoice_reuse_policy", "Reuso NF-e x CT-e", "choice", INVOICE_REUSE_OPTIONS),
            ],
        )
        self.profile_combo = self.fields["profile_id"]
        self._load_profiles(self.profile_combo)
        self._section(
            "3. Conferencia e complemento",
            [
                ("total_freight_value", "Valor total frete", "text"),
                ("transport_number", "Numero transporte", "text"),
                ("vehicle_plate", "Placa veiculo", "text"),
                ("service_taker_id", "Tomador ID", "text"),
                ("service_taker_document", "CNPJ/CPF tomador", "text"),
                ("service_taker_role", "Papel tomador", "choice", TAKER_ROLE_OPTIONS),
            ],
        )
        self._section(
            "4. Emitente e parametros fiscais",
            [
                ("cfop", "CFOP", "text"),
                ("cst", "CST", "text"),
                ("issuer_cnpj", "CNPJ emitente", "text"),
                ("issuer_state_registration", "IE emitente", "text"),
                ("uf", "UF", "text", "MG"),
                ("series", "Serie", "text", "1"),
                ("origin_municipality_code", "Municipio origem IBGE", "text"),
                ("destination_municipality_code", "Municipio destino IBGE", "text"),
            ],
        )
        self._section(
            "5. Rateio conferido",
            [
                ("freight_values_text", "Valores por CT-e", "wide_text", "Clique em Gerar previa. Depois confira/edite o ultimo valor de cada linha antes de criar.\nFormato: chave|numero NF|peso NF-e|volumes|valor CT-e"),
            ],
        )
        self._section(
            "Observacoes",
            [("general_observations", "Observacoes gerais", "multiline")],
        )
        self.form_layout.addStretch()
        self.refresh_button = self._add_action("Recarregar perfis")
        self.certificate_profile_button = self._add_action("Criar perfil pelo A1")
        self.preview_button = self._add_action("1. Consultar NF-e e preencher")
        self.create_button = self._add_action("2. Confirmar rascunhos CT-e", primary=True)
        self.create_button.setEnabled(False)
        self.result_label = QLabel("")
        self.result_label.setWordWrap(True)
        self.result_label.setStyleSheet("color: #5c6778; font-size: 12px;")
        layout.addWidget(self.result_label)
        self.preview_table = DataTable(["Chave", "NF", "Emitente", "Destino", "Peso", "Volumes", "Frete CT-e", "XML"])
        layout.addWidget(self.preview_table, 1)
        self.preview_button.clicked.connect(self._preview)
        self.create_button.clicked.connect(self._create)
        self.certificate_profile_button.clicked.connect(lambda: self._create_profile_from_certificate(self.profile_combo))
        self.refresh_button.clicked.connect(lambda: self._load_profiles(self.profile_combo))

    def _preview(self):
        values = self._values()
        keys = str(values.pop("access_keys", "") or "")
        try:
            result = self.controller.preview_cte_batch_from_nfe_keys(keys, values)
            self.preview_result = result
            self._apply_autofill(result.get("autofill") or {})
            lines = []
            for item in result.get("items", []):
                lines.append(
                    "|".join(
                        [
                            str(item.get("access_key") or ""),
                            str(item.get("invoice_number") or ""),
                            f"{float(item.get('invoice_weight') or 0):.3f}",
                            f"{float(item.get('volumes') or 0):.3f}",
                            f"{float(item.get('suggested_freight') or 0):.2f}",
                        ]
                    )
                )
            self.fields["freight_values_text"].setPlainText("\n".join(lines))
            self._set_preview_rows(result.get("items") or [])
            message = (
                f"NF-e consultadas: {result.get('invoice_count')}. "
                f"Peso bruto total: {float(result.get('gross_weight') or 0):.3f}. "
                f"Volumes: {float(result.get('volumes') or 0):.3f}. "
                "Confira os campos, complete transporte/observacoes e confirme os rascunhos."
            )
            if result.get("errors"):
                message += " Pendencias: " + "; ".join(result["errors"])
            self.result_label.setText(message)
            self.create_button.setEnabled(True)
        except Exception as error:
            self.preview_result = {}
            self.create_button.setEnabled(False)
            QMessageBox.critical(self, "Previa CT-e", str(error))

    def _create(self):
        if not self.preview_result:
            QMessageBox.information(self, "CT-e em lote", "Consulte as chaves NF-e antes de criar os rascunhos.")
            return
        values = self._values()
        keys = str(values.pop("access_keys", "") or "")
        try:
            result = self.controller.create_cte_batch_from_nfe_keys(keys, values)
            docs = ", ".join(str(item) for item in result.get("created_documents", []))
            message = (
                f"Lote {result.get('batch_id')} criado. "
                f"NF-e importadas: {result.get('invoice_count')}. CT-e: {docs}."
            )
            if result.get("errors"):
                message += "\nPendencias: " + "\n".join(result["errors"])
            self.result_label.setText(message)
            QMessageBox.information(self, "CT-e em lote", message)
            self._ask_create_trip(result.get("created_documents") or [])
        except Exception as error:
            QMessageBox.critical(self, "CT-e em lote", str(error))

    def _apply_autofill(self, values: dict) -> None:
        for key, value in (values or {}).items():
            if key in {"mode", "allocation_method", "invoice_reuse_policy"}:
                continue
            widget = self.fields.get(key)
            if widget is None or value in (None, ""):
                continue
            if isinstance(widget, QComboBox):
                index = widget.findData(value)
                if index >= 0:
                    widget.setCurrentIndex(index)
            elif isinstance(widget, QDoubleSpinBox):
                try:
                    widget.setValue(float(value))
                except (TypeError, ValueError):
                    pass
            elif isinstance(widget, QLineEdit) and not widget.text().strip():
                widget.setText(str(value))

    def _set_preview_rows(self, items: list[dict]) -> None:
        self.preview_table.set_data(
            [
                [
                    item.get("access_key", ""),
                    item.get("invoice_number", ""),
                    item.get("issuer_name", ""),
                    item.get("recipient_name", ""),
                    f"{float(item.get('invoice_weight') or 0):.3f}",
                    f"{float(item.get('volumes') or 0):.3f}",
                    f"{float(item.get('suggested_freight') or 0):.2f}",
                    item.get("xml_status", ""),
                ]
                for item in items
            ]
        )

    def _ask_create_trip(self, document_ids: list) -> None:
        if not document_ids:
            return
        answer = QMessageBox.question(
            self,
            "Criar viagem",
            "Deseja criar uma viagem com os dados dos CT-e gerados?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.Yes,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        first_document_id = int(document_ids[0])
        try:
            from app.ui.pages.erp_foundation_page import MODULES, ErpRecordDialog

            suggestion = self.controller.suggest_trip_from_fiscal_document(first_document_id)
            config = {**MODULES["trips"], "title": "Criar viagem dos CT-e"}
            dialog = ErpRecordDialog(
                config,
                record=suggestion.get("values") or {},
                parent=self,
                controller=self.controller,
            )
            if dialog.exec() != QDialog.DialogCode.Accepted:
                return
            trip_id = self.controller.create_trip_from_fiscal_document(first_document_id, dialog.values())
            QMessageBox.information(self, "Viagem", f"Viagem criada: ID {trip_id}.")
        except Exception as error:
            QMessageBox.critical(self, "Criar viagem", str(error))


class CteSyncPage(_CteBasePage):
    def __init__(self, controller):
        super().__init__(
            controller,
            "Sincronizar CT-e emitidos",
            "Busca historico por filial/CNPJ, ambiente, serie e periodo usando XML, consulta por chave e distribuicao DF-e.",
        )
        self.current_rows = []
        self._build_ui()
        self._load_tenants()

    def _build_ui(self):
        layout = self._build_shell()
        self._section(
            "Empresa e filial",
            [
                ("company_id", "Empresa", "choice", []),
                ("branch_id", "Filial", "choice", []),
                ("issuer_cnpj", "CNPJ filial", "text"),
                ("environment", "Ambiente", "choice", [("Homologacao", "homologacao"), ("Producao", "producao")]),
            ],
        )
        self.company_combo = self.fields["company_id"]
        self.branch_combo = self.fields["branch_id"]
        self.company_combo.currentIndexChanged.connect(self._reload_branches)
        self.environment = self.fields["environment"]
        self._section(
            "Consulta fiscal",
            [
                ("uf", "UF", "text", "MG"),
                ("provider", "Provedor", "text"),
                ("series", "Serie", "text"),
                ("date_from", "Periodo inicial", "text"),
                ("date_to", "Periodo final", "text"),
                ("max_batches", "Lotes NSU max.", "text", "1"),
                ("xml_scan_limit", "Limite XML", "text", "2000"),
            ],
        )
        if isinstance(self.fields["date_from"], QLineEdit):
            self.fields["date_from"].setPlaceholderText("AAAA-MM-DD")
        if isinstance(self.fields["date_to"], QLineEdit):
            self.fields["date_to"].setPlaceholderText("AAAA-MM-DD")
        self._section(
            "Arquivos e chaves",
            [
                ("xml_folder", "Pasta XML", "text"),
                ("access_keys", "Chaves CT-e", "wide_text", "Opcional: cole uma chave de CT-e por linha para consultar/atualizar."),
                ("certificate_password", "Senha A1", "text"),
            ],
        )
        self.xml_folder = self.fields["xml_folder"]
        self.certificate_password = self.fields["certificate_password"]
        self.certificate_password.setEchoMode(QLineEdit.EchoMode.Password)
        self._section(
            "Operacoes",
            [
                ("distribution_enabled", "Usar distribuicao DF-e por NSU", "bool"),
                ("query_enabled", "Consultar chaves informadas", "bool"),
            ],
        )
        self.fields["query_enabled"].setChecked(True)
        self.form_layout.addStretch()

        self.choose_xml_button = self._add_action("Escolher pasta")
        self.refresh_button = self._add_action("Atualizar lista")
        self.sync_button = self._add_action("Sincronizar", primary=True)

        self.status_label = QLabel("")
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet("color: #5c6778; font-size: 12px;")
        layout.addWidget(self.status_label)
        self.table = DataTable(["ID", "Numero", "Serie", "Ambiente", "Chave", "Protocolo", "Valor", "Status"])
        layout.addWidget(self.table, 1)

        self.choose_xml_button.clicked.connect(self._choose_xml_folder)
        self.sync_button.clicked.connect(self._sync)
        self.refresh_button.clicked.connect(self._refresh)

    def _load_tenants(self):
        self.company_combo.clear()
        for company in self.controller.list_companies():
            self.company_combo.addItem(company.get("name") or company.get("company_id"), company.get("company_id"))
        self._reload_branches()

    def _reload_branches(self):
        company_id = str(self.company_combo.currentData() or "")
        self.branch_combo.clear()
        for branch in self.controller.list_branches(company_id):
            self.branch_combo.addItem(branch.get("name") or branch.get("branch_id"), branch.get("branch_id"))

    def _choose_xml_folder(self):
        folder = QFileDialog.getExistingDirectory(self, "Pasta com XMLs de CT-e")
        if folder:
            self.xml_folder.setText(folder)

    def _sync(self):
        values = self._values()
        company_id = str(values.pop("company_id", "") or "")
        branch_id = str(values.pop("branch_id", "") or "")
        if company_id and branch_id:
            self.controller.switch_tenant(company_id, branch_id)
        options = {
            "issuer_cnpj": values.get("issuer_cnpj"),
            "environment": values.get("environment"),
            "uf": values.get("uf"),
            "provider": values.get("provider"),
            "series": values.get("series"),
            "date_from": values.get("date_from"),
            "date_to": values.get("date_to"),
            "xml_folder": values.get("xml_folder"),
            "access_keys": values.get("access_keys"),
            "distribution_enabled": values.get("distribution_enabled"),
            "query_enabled": values.get("query_enabled"),
            "max_batches": values.get("max_batches"),
            "xml_scan_limit": values.get("xml_scan_limit"),
        }
        try:
            result = self.controller.sync_issued_ctes(
                options,
                certificate_password=str(values.get("certificate_password") or ""),
            )
            self.status_label.setText(
                f"Sincronizacao concluida. Estado ID {result.get('state_id')}. "
                f"CT-e importados/atualizados: {result.get('imported_count')}. "
                + ("\n".join(result.get("errors") or []))
            )
            self._set_rows(result.get("documents") or [])
        except Exception as error:
            QMessageBox.critical(self, "Sincronizar CT-e", str(error))

    def _refresh(self):
        rows = self.controller.list_records("transport_fiscal_document", filters={"document_type": "CT-e"}, limit=500)
        self._set_rows(rows)
        self.status_label.setText(f"{len(rows)} CT-e carregado(s) da filial ativa.")

    def _set_rows(self, rows):
        self.current_rows = list(rows or [])
        self.table.set_data(
            [
                [
                    row.get("id", ""),
                    row.get("document_number", ""),
                    row.get("series", ""),
                    row.get("environment", ""),
                    row.get("access_key", ""),
                    row.get("protocol", ""),
                    row.get("total_amount", ""),
                    row.get("status", ""),
                ]
                for row in self.current_rows
            ],
            record_ids=[row.get("id") for row in self.current_rows],
        )
