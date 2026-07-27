from pathlib import Path

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.services.rps_builder import DEFAULT_MUNICIPAL_WS_URL
from app.ui.appearance import (
    DEFAULT_FONT_FAMILY,
    apply_app_font,
    available_font_families,
    read_font_settings,
)
from app.ui.managers.theme_manager import ThemeManager


class SettingsPage(QWidget):
    def __init__(self, config):
        super().__init__()
        self.config = config
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        title = QLabel("Configurações")
        title.setObjectName("PageTitle")
        title.setStyleSheet("font-size:22px; font-weight:bold;")
        layout.addWidget(title)

        tabs = QTabWidget()
        layout.addWidget(tabs, 1)

        general_tab = QWidget()
        general_layout = QVBoxLayout(general_tab)
        general_layout.setContentsMargins(0, 12, 0, 0)
        general_layout.setSpacing(16)

        appearance_tab = QWidget()
        appearance_layout = QVBoxLayout(appearance_tab)
        appearance_layout.setContentsMargins(0, 12, 0, 0)
        appearance_layout.setSpacing(16)

        nfse_tab = QWidget()
        nfse_layout = QVBoxLayout(nfse_tab)
        nfse_layout.setContentsMargins(0, 12, 0, 0)
        nfse_layout.setSpacing(16)

        sap_tab = QWidget()
        sap_layout = QVBoxLayout(sap_tab)
        sap_layout.setContentsMargins(0, 12, 0, 0)
        sap_layout.setSpacing(16)

        appearance = QGroupBox("Aparência")
        appearance_form = QFormLayout(appearance)

        self.theme_combo = QComboBox()
        self.theme_combo.addItem("Claro", "light")
        self.theme_combo.addItem("Escuro", "dark")
        theme = str(self.config.get("theme", "light") or "light").lower()
        self.theme_combo.setCurrentIndex(1 if theme.startswith("dark") else 0)
        appearance_form.addRow("Tema", self.theme_combo)

        family, size = read_font_settings(self.config)
        self.font_family = QComboBox()
        families = available_font_families()
        if family not in families:
            families = [family] + families
        self.font_family.addItems(families)
        idx = self.font_family.findText(family)
        self.font_family.setCurrentIndex(idx if idx >= 0 else 0)
        appearance_form.addRow("Fonte", self.font_family)

        self.font_size = QSpinBox()
        self.font_size.setRange(8, 22)
        self.font_size.setSuffix(" pt")
        self.font_size.setValue(size)
        appearance_form.addRow("Tamanho da fonte", self.font_size)

        self._font_preview = QLabel("Prévia: Expedire — Aa Bb Cc 0123")
        self.font_family.currentTextChanged.connect(self._update_font_preview)
        self.font_size.valueChanged.connect(self._update_font_preview)
        self._update_font_preview()
        appearance_form.addRow(self._font_preview)

        apply_font_btn = QPushButton("Aplicar fonte agora")
        apply_font_btn.clicked.connect(self._apply_font_now)
        appearance_form.addRow(apply_font_btn)
        appearance_layout.addWidget(appearance)
        appearance_layout.addStretch()
        tabs.addTab(appearance_tab, "Aparencia")

        general = QGroupBox("Geral")
        form = QFormLayout(general)
        folder_row = QHBoxLayout()
        self.folder = QLineEdit(self.config.get("download_folder", "downloads"))
        choose = QPushButton("Escolher...")
        choose.clicked.connect(self._choose_folder)
        folder_row.addWidget(self.folder)
        folder_row.addWidget(choose)
        form.addRow("Pasta dos downloads", folder_row)

        self.portal_timeout = QSpinBox()
        self.portal_timeout.setRange(5, 180)
        self.portal_timeout.setSuffix(" segundos")
        self.portal_timeout.setValue(int(self.config.get("timeout", 30000)) // 1000)
        form.addRow("Tempo máximo por ação", self.portal_timeout)

        self.login_timeout = QSpinBox()
        self.login_timeout.setRange(1, 30)
        self.login_timeout.setSuffix(" minutos")
        self.login_timeout.setValue(
            int(self.config.get("login_timeout", 300000)) // 60000
        )
        form.addRow("Tempo para concluir o login", self.login_timeout)
        general_layout.addWidget(general)
        general_layout.addStretch()
        tabs.addTab(general_tab, "Geral")

        national = QGroupBox("Emissão — prestador e webservices")
        national_form = QFormLayout(national)

        self.nfse_environment = QComboBox()
        self.nfse_environment.addItem("Produção", "producao")
        self.nfse_environment.addItem("Homologação (produção restrita)", "homologacao")
        env = str(self.config.get("nfse_environment", "producao") or "producao").lower()
        self.nfse_environment.setCurrentIndex(1 if env.startswith("homolog") else 0)
        national_form.addRow("Ambiente (SEFIN)", self.nfse_environment)

        self.provider_cnpj = QLineEdit(str(self.config.get("provider_cnpj", "") or ""))
        self.provider_cnpj.setPlaceholderText("Opcional — usa o CNPJ do certificado se vazio")
        national_form.addRow("CNPJ do prestador", self.provider_cnpj)

        self.provider_im = QLineEdit(str(self.config.get("provider_im", "") or ""))
        self.provider_im.setPlaceholderText("Obrigatória para webservice municipal")
        national_form.addRow("Inscrição municipal (IM)", self.provider_im)

        self.provider_name = QLineEdit(str(self.config.get("provider_name", "") or ""))
        self.provider_name.setPlaceholderText("Razão social do prestador")
        national_form.addRow("Razão social", self.provider_name)

        self.provider_municipality_code = QLineEdit(
            str(self.config.get("provider_municipality_code", "3136207") or "3136207")
        )
        self.provider_municipality_code.setPlaceholderText("Ex.: 3136207 João Monlevade")
        national_form.addRow("Código IBGE do município", self.provider_municipality_code)

        self.provider_regime_simples = QComboBox()
        self.provider_regime_simples.addItem("1 — Não optante", "1")
        self.provider_regime_simples.addItem("2 — MEI", "2")
        self.provider_regime_simples.addItem("3 — ME/EPP (Simples Nacional)", "3")
        regime = str(self.config.get("provider_regime_simples", "3") or "3")
        idx = max(0, self.provider_regime_simples.findData(regime))
        self.provider_regime_simples.setCurrentIndex(idx)
        national_form.addRow("Regime Simples Nacional", self.provider_regime_simples)

        self.provider_aliquota_iss = QLineEdit(
            str(self.config.get("provider_aliquota_iss", "2.00") or "2.00")
        )
        national_form.addRow("Alíquota ISS (%)", self.provider_aliquota_iss)

        self.provider_tot_trib_sn = QLineEdit(
            str(self.config.get("provider_tot_trib_sn", "6.00") or "6.00")
        )
        national_form.addRow("Alíquota total tributos SN (%)", self.provider_tot_trib_sn)

        self.dps_series = QLineEdit(str(self.config.get("dps_series", "1") or "1"))
        national_form.addRow("Série da DPS (nacional)", self.dps_series)

        self.dps_last_number = QSpinBox()
        self.dps_last_number.setRange(0, 10**9)
        self.dps_last_number.setValue(int(self.config.get("dps_last_number", 0) or 0))
        national_form.addRow("Último número DPS usado", self.dps_last_number)

        self.rps_series = QLineEdit(str(self.config.get("rps_series", "1") or "1"))
        national_form.addRow("Série do RPS (municipal)", self.rps_series)

        self.rps_last_number = QSpinBox()
        self.rps_last_number.setRange(0, 10**9)
        self.rps_last_number.setValue(int(self.config.get("rps_last_number", 0) or 0))
        rps_row = QHBoxLayout()
        rps_row.addWidget(self.rps_last_number, 1)
        self.detect_rps_button = QPushButton("Detectar nos XMLs")
        self.detect_rps_button.setToolTip(
            "Lê os XMLs em downloads/xml e preenche com o maior "
            "IdentificacaoRps/Numero encontrado."
        )
        self.detect_rps_button.clicked.connect(self._detect_last_rps)
        rps_row.addWidget(self.detect_rps_button)
        national_form.addRow("Último número RPS usado", rps_row)

        rps_hint = QLabel(
            "O próximo RPS enviado será (último + 1). "
            "Para descobrir o último: portal municipal "
            "(Notas emitidas / XML da última NFS-e → IdentificacaoRps/Numero), "
            "ou use “Detectar nos XMLs”. "
            "Se o webservice ainda retornar vazio com RPS alto, o problema "
            "provavelmente não é a numeração."
        )
        rps_hint.setWordWrap(True)
        rps_hint.setStyleSheet("color: #5c6778;")
        national_form.addRow(rps_hint)

        self.municipal_ws_url = QLineEdit(
            str(self.config.get("municipal_ws_url", DEFAULT_MUNICIPAL_WS_URL) or DEFAULT_MUNICIPAL_WS_URL)
        )
        self.municipal_ws_url.setPlaceholderText(DEFAULT_MUNICIPAL_WS_URL)
        national_form.addRow("URL WebService municipal", self.municipal_ws_url)

        hint = QLabel(
            "WebService municipal (João Monlevade): certificado A1 + IM do "
            "mesmo CNPJ do certificado. "
            "WebService Nacional (SEFIN): não disponível para JM (E0037)."
        )
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #5c6778;")
        national_form.addRow(hint)
        nfse_layout.addWidget(national)
        nfse_layout.addStretch()
        tabs.addTab(nfse_tab, "Emissao NFS-e")

        sap_terminal = self.config.get("sap_terminal_api", {}) or {}
        sap_group = QGroupBox("SAP/Fiori - Interfaces dos Terminais")
        sap_form = QFormLayout(sap_group)

        self.sap_api_enabled = QCheckBox("Ativar integracao por API")
        self.sap_api_enabled.setChecked(bool(sap_terminal.get("enabled", False)))
        self.sap_api_enabled.setToolTip(
            "Mantenha desligado ate receber habilitacao de usuario/credenciais AM. "
            "A UI de reconciliacao funciona mesmo com a flag desligada."
        )
        sap_form.addRow(self.sap_api_enabled)
        sap_hint = QLabel(
            "Sprint 2: use Metodologias > Reconciliacao SAP / Operacoes Fiori para acompanhar "
            "o status. Nao ative a API sem perfil liberado pela AM."
        )
        sap_hint.setWordWrap(True)
        sap_form.addRow(sap_hint)

        self.sap_api_environment = QComboBox()
        self.sap_api_environment.addItem("Homologacao", "homologacao")
        self.sap_api_environment.addItem("Producao", "producao")
        current_sap_environment = str(
            sap_terminal.get("environment") or "homologacao"
        ).strip().casefold()
        index = self.sap_api_environment.findData(current_sap_environment)
        self.sap_api_environment.setCurrentIndex(index if index >= 0 else 0)
        sap_form.addRow("Ambiente", self.sap_api_environment)

        current_url = str(
            sap_terminal.get("url")
            or "https://integrationqas.arcelormittal.com.br/RESTAdapter/TERMINAIS/ImportacaoEmMassa"
        )
        self.sap_api_homologation_url = QLineEdit(
            str(
                sap_terminal.get("homologation_url")
                or current_url
            )
        )
        sap_form.addRow("Endpoint homologacao", self.sap_api_homologation_url)

        self.sap_api_production_url = QLineEdit(str(sap_terminal.get("production_url") or ""))
        self.sap_api_production_url.setPlaceholderText("Informe a URL produtiva do SAP/Fiori")
        sap_form.addRow("Endpoint producao", self.sap_api_production_url)

        self.sap_api_origin = QLineEdit(str(sap_terminal.get("origin") or "TERMINAL"))
        sap_form.addRow("Origem", self.sap_api_origin)

        self.sap_api_terminal = QLineEdit(str(sap_terminal.get("terminal") or "TERMINAL"))
        sap_form.addRow("Terminal", self.sap_api_terminal)

        self.sap_api_node = QLineEdit(str(sap_terminal.get("node") or "BMG-TERMINAL"))
        sap_form.addRow("No", self.sap_api_node)

        self.sap_authorization_header = QLineEdit(
            str(sap_terminal.get("authorization_header") or "")
        )
        self.sap_authorization_header.setEchoMode(QLineEdit.Password)
        self.sap_authorization_header.setPlaceholderText("Basic ...")
        sap_form.addRow("Authorization", self.sap_authorization_header)

        self.sap_api_timeout = QSpinBox()
        self.sap_api_timeout.setRange(5, 300)
        self.sap_api_timeout.setSuffix(" segundos")
        self.sap_api_timeout.setValue(int(sap_terminal.get("timeout") or 60))
        sap_form.addRow("Tempo maximo API", self.sap_api_timeout)

        self.sap_auto_consult = QCheckBox("Consultar operacao C ao adicionar NF")
        self.sap_auto_consult.setChecked(
            bool(sap_terminal.get("auto_consult_on_invoice_add", True))
        )
        sap_form.addRow(self.sap_auto_consult)

        self.sap_upload_lots = QCheckBox("Enviar lotes consultados para a base SAP do Expedire")
        self.sap_upload_lots.setChecked(bool(sap_terminal.get("upload_consulted_lots", True)))
        sap_form.addRow(self.sap_upload_lots)

        self.sap_lots_table = QLineEdit(str(sap_terminal.get("sap_lots_table") or "Lotes Operacionais"))
        sap_form.addRow("Tabela de lotes SAP", self.sap_lots_table)

        sap_hint = QLabel(
            "A operacao C consulta todos os lotes da nota no SAP e atualiza "
            "a tabela configurada acima. R, E e B ficam disponiveis como eventos "
            "do Expedire para recebimento, expedicao e bloqueio."
        )
        sap_hint.setWordWrap(True)
        sap_hint.setStyleSheet("color: #5c6778;")
        sap_form.addRow(sap_hint)
        sap_layout.addWidget(sap_group)
        sap_layout.addStretch()
        tabs.addTab(sap_tab, "SAP/Fiori")

        save = QPushButton("Salvar configurações")
        save.clicked.connect(self._save)
        layout.addWidget(save)
        layout.addStretch()

    def _update_font_preview(self, *_args):
        from PySide6.QtGui import QFont

        family = self.font_family.currentText().strip() or DEFAULT_FONT_FAMILY
        self._font_preview.setFont(QFont(family, self.font_size.value()))

    def _apply_font_now(self):
        apply_app_font(
            family=self.font_family.currentText().strip() or DEFAULT_FONT_FAMILY,
            size=self.font_size.value(),
        )

    def _detect_last_rps(self):
        from app.services.rps_numbering import find_max_rps_in_folder

        folder = Path(self.config.get("xml_folder", "downloads/xml") or "downloads/xml")
        maximum = find_max_rps_in_folder(folder)
        if maximum <= 0:
            QMessageBox.information(
                self,
                "Detectar RPS",
                "Nenhum IdentificacaoRps/Numero encontrado em "
                f"{folder.resolve()}.\n\n"
                "Baixe XMLs de NFS-e já emitidas no portal ou informe "
                "manualmente o último RPS usado pelo sistema atual.",
            )
            return
        self.rps_last_number.setValue(maximum)
        QMessageBox.information(
            self,
            "Detectar RPS",
            f"Maior RPS encontrado nos XMLs: {maximum}.\n"
            f"O próximo envio usará {maximum + 1} (após salvar).",
        )

    def _choose_folder(self):
        folder = QFileDialog.getExistingDirectory(
            self,
            "Escolher pasta de downloads",
            self.folder.text(),
        )
        if folder:
            self.folder.setText(folder)

    def _save(self):
        root = Path(self.folder.text().strip() or "downloads").resolve()
        theme = self.theme_combo.currentData()
        font_family = self.font_family.currentText().strip() or DEFAULT_FONT_FAMILY
        font_size = self.font_size.value()
        updates = {
            "download_folder": str(root),
            "xml_folder": str(root / "xml"),
            "pdf_folder": str(root / "pdf"),
            "timeout": self.portal_timeout.value() * 1000,
            "login_timeout": self.login_timeout.value() * 60000,
            "theme": theme,
            "ui_font_family": font_family,
            "ui_font_size": font_size,
            "nfse_environment": self.nfse_environment.currentData(),
            "provider_cnpj": self.provider_cnpj.text().strip(),
            "provider_im": self.provider_im.text().strip(),
            "provider_name": self.provider_name.text().strip(),
            "provider_municipality_code": self.provider_municipality_code.text().strip()
            or "3136207",
            "provider_regime_simples": self.provider_regime_simples.currentData(),
            "provider_aliquota_iss": self.provider_aliquota_iss.text().strip()
            or "2.00",
            "provider_tot_trib_sn": self.provider_tot_trib_sn.text().strip()
            or "6.00",
            "dps_series": self.dps_series.text().strip() or "1",
            "dps_last_number": int(self.dps_last_number.value()),
            "rps_series": self.rps_series.text().strip() or "1",
            "rps_last_number": int(self.rps_last_number.value()),
            "municipal_ws_url": self.municipal_ws_url.text().strip(),
            "sap_terminal_api": {
                "enabled": self.sap_api_enabled.isChecked(),
                "environment": self.sap_api_environment.currentData(),
                "url": (
                    self.sap_api_production_url.text().strip()
                    if self.sap_api_environment.currentData() == "producao"
                    else self.sap_api_homologation_url.text().strip()
                ),
                "homologation_url": self.sap_api_homologation_url.text().strip(),
                "production_url": self.sap_api_production_url.text().strip(),
                "origin": self.sap_api_origin.text().strip() or "TERMINAL",
                "terminal": self.sap_api_terminal.text().strip() or "TERMINAL",
                "node": self.sap_api_node.text().strip() or "BMG-TERMINAL",
                "authorization_header": self.sap_authorization_header.text().strip(),
                "timeout": int(self.sap_api_timeout.value()),
                "auto_consult_on_invoice_add": self.sap_auto_consult.isChecked(),
                "upload_consulted_lots": self.sap_upload_lots.isChecked(),
                "sap_lots_table": self.sap_lots_table.text().strip() or "Lotes Operacionais",
            },
        }
        self.config.config.update(updates)
        self.config._local_config.update(updates)
        self.config.save()
        apply_app_font(family=font_family, size=font_size)
        ThemeManager.apply_named(theme)
        QMessageBox.information(self, "Configurações", "Configurações salvas.")
