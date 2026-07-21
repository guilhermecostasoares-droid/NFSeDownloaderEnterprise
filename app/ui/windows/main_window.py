from PySide6.QtWidgets import (
    QHBoxLayout,
    QMainWindow,
    QVBoxLayout,
    QWidget,
)

from app.ui.components.header import Header
from app.ui.components.sidebar import Sidebar
from app.ui.components.statusbar import AppStatusBar
from app.ui.managers.navigation_manager import NavigationManager


class MainWindow(QMainWindow):

    def __init__(self, container, bridge):
        super().__init__()

        self.container = container
        self.bridge = bridge

        self._configure_window()
        self._create_ui()
        self._create_pages()
        self._connect_signals()

        self.navigation.show("main_menu")

    def _configure_window(self):
        self.setWindowTitle("Expedire Enterprise")
        self.resize(1500, 900)

    def _create_ui(self):
        self.central = QWidget()
        self.setCentralWidget(self.central)

        self.mainLayout = QHBoxLayout(self.central)
        self.mainLayout.setContentsMargins(0, 0, 0, 0)
        self.mainLayout.setSpacing(0)

        self.sidebar = Sidebar()
        self.mainLayout.addWidget(self.sidebar)

        self.contentLayout = QVBoxLayout()
        self.contentLayout.setContentsMargins(0, 0, 0, 0)
        self.contentLayout.setSpacing(0)
        self.mainLayout.addLayout(self.contentLayout)

        self.header = Header()
        current_user = self.container.config.get("current_user", {})
        user_name = current_user.get("name") if isinstance(current_user, dict) else ""
        if user_name:
            self.header.user.setText(user_name)
        self.contentLayout.addWidget(self.header)

        self.navigation = NavigationManager()
        self.contentLayout.addWidget(self.navigation.stack)

        self.status = AppStatusBar()
        self.setStatusBar(self.status)

    def _create_pages(self):
        from app.ui.pages.main_menu_page import MainMenuPage

        self.pages = {}
        self._page_factories = {
            "dashboard": self._create_dashboard_page,
            "issuer": self._create_issuer_page,
            "management": self._create_management_page,
            "equipment": self._create_equipment_page,
            "cadastros": self._create_cadastros_page,
            "history": self._create_history_page,
            "reports": self._create_reports_page,
            "settings": self._create_settings_page,
            "about": self._create_about_page,
        }

        self._register_page("main_menu", MainMenuPage())
        for name, page in self._build_module_pages().items():
            self._register_page(name, page)

    def _register_page(self, name: str, page):
        self.pages[name] = page
        self.navigation.add_page(name, page)

        if name == "dashboard" and hasattr(page, "filter_requested"):
            page.filter_requested.connect(self._open_management_with_filter)
        for page_name in (
            "main_menu",
            "module_nfse",
            "module_estoque",
            "module_agendamento",
            "module_equipamentos",
            "module_transportes",
        ):
            if name == page_name and hasattr(page, "routeRequested"):
                page.routeRequested.connect(self._on_menu_route)

    def _build_module_pages(self):
        from app.ui.pages.main_menu_page import ModuleMenuPage

        return {
            "module_nfse": ModuleMenuPage(
                title="Gestão de nota fiscal de serviço",
                subtitle="Execute emissão, gestão, histórico e relatórios de NFS-e.",
                options=(
                    {
                        "icon": "DASH",
                        "title": "Painel de NFS-e",
                        "description": "Indicadores, pendências e visão executiva das notas.",
                        "route": "dashboard",
                    },
                    {
                        "icon": "NF",
                        "title": "Gestão de NFS-e",
                        "description": "Acompanhe notas, downloads, status e filtros operacionais.",
                        "route": "management",
                    },
                    {
                        "icon": "EMIT",
                        "title": "Emissão de NFS-e",
                        "description": "Emita notas a partir dos dados e modelos configurados.",
                        "route": "issuer",
                    },
                    {
                        "icon": "HIST",
                        "title": "Histórico",
                        "description": "Consulte execuções, downloads e eventos anteriores.",
                        "route": "history",
                    },
                    {
                        "icon": "REL",
                        "title": "Relatórios",
                        "description": "Gere análises e conferências de NFS-e.",
                        "route": "reports",
                    },
                    {
                        "icon": "CAD",
                        "title": "Cadastros fiscais",
                        "description": "Mantenha tomadores, clientes e parâmetros fiscais.",
                        "route": "cadastros",
                    },
                ),
            ),
            "module_estoque": ModuleMenuPage(
                title="Gestão de estoque",
                subtitle="Trabalhe com uma história única do lote, do recebimento à saída.",
                options=(
                    {
                        "icon": "EST",
                        "title": "Estoque atual",
                        "description": "Saldo enxuto por lote, NF, cliente, localização e transporte.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "estoque_atual"},
                    },
                    {
                        "icon": "OUT",
                        "title": "Coleta de saída",
                        "description": "Coleta enxuta para reduzir travamentos na operação.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "coleta_saida_enxuta"},
                    },
                    {
                        "icon": "EVT",
                        "title": "História do lote",
                        "description": "Linha do tempo integrada de entrada, estoque, avaria e saída.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "eventos_lote"},
                    },
                    {
                        "icon": "TR",
                        "title": "Transportes SIGOT",
                        "description": "Resumo por transporte com lotes, NFs e saídas conectados.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "transportes_sigot"},
                    },
                    {
                        "icon": "MOV",
                        "title": "Movimentações internas",
                        "description": "Transferências internas e movimentação operacional de materiais.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "movimentacoes_internas"},
                    },
                    {
                        "icon": "INV",
                        "title": "Inventários",
                        "description": "Inventários rotativos, controle e conferência de quadras.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "inventarios_rotativos"},
                    },
                    {
                        "icon": "PRI",
                        "title": "Prioridades de materiais",
                        "description": "Demanda, saldo, prioridade e atendimento de materiais.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "prioridades_materiais"},
                    },
                    {
                        "icon": "DEV",
                        "title": "Devolucoes",
                        "description": "Workflow consolidado por lote, NF devolutiva, transporte e motivo.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "devolucoes_sigot"},
                    },
                    {
                        "icon": "PROD",
                        "title": "Produtos",
                        "description": "Cadastro mestre de materiais usado pelo estoque e programação.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "produtos"},
                    },
                ),
            ),
            "module_agendamento": ModuleMenuPage(
                title="Gestão de agendamento",
                subtitle="Organize programações, janelas, carregamentos e descargas.",
                options=(
                    {
                        "icon": "HOME",
                        "title": "Agenda Home",
                        "description": "Tela operacional principal do Terminal/AppSheet.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "home"},
                    },
                    {
                        "icon": "PROG",
                        "title": "Programações",
                        "description": "Calendário de programação e demanda.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "programacoes"},
                    },
                    {
                        "icon": "CARG",
                        "title": "Cargas programadas",
                        "description": "Lista agrupada de carregamentos previstos.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "cargas_programadas"},
                    },
                    {
                        "icon": "CAR",
                        "title": "Transportes",
                        "description": "Agenda unica de descargas e carregamentos.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "transportes_unificados"},
                    },
                    {
                        "icon": "DES",
                        "title": "Coletas",
                        "description": "Entradas, saidas e movimentacoes em um unico historico.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "coletas_unificadas"},
                    },
                    {
                        "icon": "FILA",
                        "title": "Fila operacional",
                        "description": "Fila, liberação documental, motorista, veículo e destino.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "fila_operacional"},
                    },
                    {
                        "icon": "JAN",
                        "title": "Gestão de janelas",
                        "description": "Disponibilidade, bloqueios e reservas de janelas.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "gestao_janelas"},
                    },
                    {
                        "icon": "JCAR",
                        "title": "Janelas de carregamento",
                        "description": "Agenda de carregamento por data, hora e tipo de veículo.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "janelas_carregamento"},
                    },
                    {
                        "icon": "JDES",
                        "title": "Janelas de descarga",
                        "description": "Agenda de descarga por data e hora.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "janelas_descarga"},
                    },
                    {
                        "icon": "CHK",
                        "title": "Checklists",
                        "description": "Checklists normalizados por transporte, resultado e pendencias.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "checklist_normalizado"},
                    },
                    {
                        "icon": "ENT",
                        "title": "Checklist entrada",
                        "description": "Recebimento, conferencia documental, divergencias e PDF de arquivo.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "checklist_operacional_entrada"},
                    },
                    {
                        "icon": "SAI",
                        "title": "Checklist saida",
                        "description": "Expedicao, conferencia de carga, amarracao e PDF de arquivo.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "checklist_operacional_saida"},
                    },
                    {
                        "icon": "VEI",
                        "title": "Checklist veiculo",
                        "description": "Inspecao de veiculo, itens criticos bloqueantes e PDF de arquivo.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "checklist_operacional_veiculo"},
                    },
                    {
                        "icon": "HML",
                        "title": "Homologacao SIGOT",
                        "description": "Validador de implantacao das frentes SIGOT no Expedire.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "homologacao_sigot"},
                    },
                    {
                        "icon": "REQ",
                        "title": "Requisitos AMB2026",
                        "description": "Checklist contratual SIGOT com status, prioridade e acao recomendada.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "requisitos_amb2026_sigot"},
                    },
                ),
            ),
            "module_equipamentos": ModuleMenuPage(
                title="Gestão do terminal",
                subtitle="Gerencie empilhadeiras, operadores e a governança dos ativos do terminal.",
                options=(
                    {
                        "icon": "EQ",
                        "title": "Cadastro de equipamentos",
                        "description": "Empilhadeiras e demais ativos operacionais.",
                        "route": "equipment",
                    },
                    {
                        "icon": "MAN",
                        "title": "Manutencoes",
                        "description": "Preventivas, corretivas, custos, fornecedores e proximas acoes.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "equipamentos_manutencoes"},
                    },
                    {
                        "icon": "HOM",
                        "title": "Homologacoes",
                        "description": "Aprovacao GA AM, pareceres, evidencias e gatilhos de re-homologacao.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "equipamentos_homologacoes"},
                    },
                    {
                        "icon": "INSP",
                        "title": "Inspecoes",
                        "description": "Checklist, operador, horimetro, nao conformidades e prazos.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "equipamentos_inspecoes"},
                    },
                    {
                        "icon": "CHK",
                        "title": "Checklist empilhadeiras",
                        "description": "Checklist diario com respostas S/N/P/NA e PDF de arquivamento.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "equipamentos_checklists_empilhadeiras"},
                    },
                    {
                        "icon": "PEC",
                        "title": "Pecas criticas",
                        "description": "Estoque minimo, ponto de reposicao, fornecedor e conferencia periodica.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "equipamentos_pecas_criticas"},
                    },
                    {
                        "icon": "OPER",
                        "title": "Operadores",
                        "description": "Operadores habilitados, CNH, certificacao, validade e status.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "operadores_ativos"},
                    },
                    {
                        "icon": "DOC",
                        "title": "Documentos",
                        "description": "Arquivos, validades e evidencias vinculadas aos equipamentos.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "equipamentos_documentos"},
                    },
                    {
                        "icon": "MOV",
                        "title": "Movimentacoes",
                        "description": "Origem, destino, operador e motivo da movimentacao do equipamento.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "equipamentos_movimentacoes"},
                    },
                    {
                        "icon": "USR",
                        "title": "Cadastro de usuários",
                        "description": "Usuários da base geral para permissões e operação.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "usuarios"},
                    },
                ),
            ),
            "module_transportes": ModuleMenuPage(
                title="Gestão de transporte",
                subtitle="Administre frota, condutores, transportadores e documentos operacionais.",
                options=(
                    {
                        "icon": "MOT",
                        "title": "Motoristas",
                        "description": "CNH, credenciais, empresa e situação do motorista.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "motoristas"},
                    },
                    {
                        "icon": "CAV",
                        "title": "Veiculos",
                        "description": "Cavalos e carretas, DUT, proprietario e documentos.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "veiculos_unificados"},
                    },
                    {
                        "icon": "CAR",
                        "title": "Notas fiscais",
                        "description": "Notas e XMLs vinculados aos transportes de descarga.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "notas_fiscais_transporte"},
                    },
                    {
                        "icon": "TRANS",
                        "title": "Transportadores",
                        "description": "Empresas transportadoras, CNPJ, localidade e contatos.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "transportadores"},
                    },
                    {
                        "icon": "CAD",
                        "title": "Cadastros de transporte",
                        "description": "Visão consolidada dos cadastros vinculados à frota.",
                        "route": "terminal_view",
                        "route_args": {"view_id": "cadastros"},
                    },
                ),
            ),
        }

    def _ensure_terminal_page(self):
        if "terminal" in self.pages:
            return self.pages["terminal"]
        from app.ui.pages.terminal_appsheet_page import TerminalAppSheetPage

        page = TerminalAppSheetPage(controller=self.container.terminal_controller)
        self.pages["terminal"] = page
        self.navigation.add_page("terminal", page)
        return page

    def _ensure_page(self, name: str):
        if name in self.pages:
            return self.pages[name]
        factory = self._page_factories.get(name)
        if factory is None:
            return None
        page = factory()
        self._register_page(name, page)
        return page

    def _create_dashboard_page(self):
        from app.ui.pages.dashboard_page import DashboardPage

        return DashboardPage(
            controller=self.container.dashboard_controller,
            bridge=self.bridge,
        )

    def _create_issuer_page(self):
        from app.ui.pages.issuer_page import IssuerPage

        return IssuerPage(controller=self.container.issue_controller)

    def _create_management_page(self):
        from app.ui.pages.management_page import ManagementPage

        return ManagementPage(
            controller=self.container.management_controller,
            download_controller=self.container.download_controller,
            issue_controller=self.container.issue_controller,
        )

    def _create_equipment_page(self):
        from app.ui.pages.equipment_page import EquipmentPage

        return EquipmentPage(controller=self.container.equipment_controller)

    def _create_cadastros_page(self):
        from app.ui.pages.cadastros_page import CadastrosPage

        return CadastrosPage(controller=self.container.cadastros_controller)

    def _create_history_page(self):
        from app.ui.pages.history_page import HistoryPage

        return HistoryPage(controller=self.container.download_controller)

    def _create_reports_page(self):
        from app.ui.pages.reports_page import ReportsPage

        return ReportsPage()

    def _create_settings_page(self):
        from app.ui.pages.settings_page import SettingsPage

        return SettingsPage(config=self.container.config)

    def _create_about_page(self):
        from app.ui.pages.about_page import AboutPage

        return AboutPage()

    def _open_management_with_filter(self, filters):
        management = self.get_page("management")
        if management and hasattr(management, "apply_dashboard_filters"):
            management.apply_dashboard_filters(filters)
        self.navigation.show("management")

    def _connect_signals(self):
        self.sidebar.pageChanged.connect(self._on_sidebar_page_changed)
        self.header.menuButton.clicked.connect(self._open_account_dialog)

    def _on_sidebar_page_changed(self, name: str):
        if name == "terminal":
            self._ensure_terminal_page()
        else:
            self._ensure_page(name)
        self.navigation.show(name)

    def _on_menu_route(self, route: str, args: object = None):
        route_args = args if isinstance(args, dict) else {}
        if route == "terminal_view":
            page = self._ensure_terminal_page()
            self.navigation.show("terminal")
            view_id = route_args.get("view_id")
            if view_id and hasattr(page, "open_view"):
                page.open_view(view_id)
            return

        if route == "terminal":
            self._ensure_terminal_page()
            self.navigation.show("terminal")
            return

        if route in self.pages or route in self._page_factories:
            self._ensure_page(route)
            self.navigation.show(route)

    def _open_account_dialog(self):
        from app.ui.dialogs.account_dialog import AccountDialog

        dialog = AccountDialog(
            self.container.config,
            self,
            terminal_controller=self.container.terminal_controller,
        )
        if dialog.exec() == dialog.DialogCode.Accepted and dialog.updated_user:
            self.header.user.setText(str(dialog.updated_user.get("name") or "Operacao"))

    def set_status(self, message: str):
        self.status.showMessage(message)

    def current_page(self):
        return self.navigation.stack.currentIndex()

    def get_page(self, name: str):
        if name == "terminal":
            return self._ensure_terminal_page()
        return self._ensure_page(name)

    def refresh_dashboard(self):
        dashboard = self.get_page("dashboard")
        if dashboard and hasattr(dashboard, "refresh"):
            dashboard.refresh()

    def closeEvent(self, event):
        management = self.pages.get("management")
        if management:
            management.shutdown()
        issuer = self.pages.get("issuer")
        if issuer:
            issuer.shutdown()
        event.accept()
