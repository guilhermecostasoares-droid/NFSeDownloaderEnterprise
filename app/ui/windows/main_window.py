from PySide6.QtWidgets import (
    QHBoxLayout,
    QMainWindow,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from PySide6.QtGui import QIcon

from app.ui.brand import APP_NAME, icon_path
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
        self.setWindowTitle(APP_NAME)
        icon = QIcon(icon_path())
        if not icon.isNull():
            self.setWindowIcon(icon)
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
            "estoque_dashboard": self._create_estoque_dashboard_page,
            "transportes_dashboard": self._create_transportes_dashboard_page,
            "issuer": self._create_issuer_page,
            "management": self._create_management_page,
            "equipment": self._create_equipment_page,
            "inputs": self._create_inputs_page,
            "cadastros": self._create_cadastros_page,
            "erp_admin": self._create_erp_admin_page,
            "erp_parties": self._create_erp_parties_page,
            "erp_cost_centers": self._create_erp_cost_centers_page,
            "erp_chart_accounts": self._create_erp_chart_accounts_page,
            "erp_contracts": self._create_erp_contracts_page,
            "erp_drivers": self._create_erp_drivers_page,
            "erp_vehicles": self._create_erp_vehicles_page,
            "erp_routes": self._create_erp_routes_page,
            "erp_trips": self._create_erp_trips_page,
            "erp_trip_cte_links": self._create_erp_trip_cte_links_page,
            "erp_trip_document_links": self._create_erp_trip_document_links_page,
            "erp_trip_readiness": self._create_erp_trip_readiness_page,
            "erp_trip_workflow_events": self._create_erp_trip_workflow_events_page,
            "erp_trip_productivity": self._create_erp_trip_productivity_page,
            "erp_trip_from_cte": self._create_erp_trip_from_cte_page,
            "erp_maintenance": self._create_erp_maintenance_page,
            "erp_payables": self._create_erp_payables_page,
            "erp_financial_automation": self._create_erp_financial_automation_page,
            "erp_receivables": self._create_erp_receivables_page,
            "erp_employees": self._create_erp_employees_page,
            "erp_employee_system_users": self._create_erp_employee_system_users_page,
            "erp_opportunities": self._create_erp_opportunities_page,
            "erp_transport_docs": self._create_erp_transport_docs_page,
            "erp_cte_manual": self._create_erp_cte_manual_page,
            "erp_cte_batch": self._create_erp_cte_batch_page,
            "erp_cte_profiles": self._create_erp_cte_profiles_page,
            "erp_cte_batches": self._create_erp_cte_batches_page,
            "erp_cte_linked_invoices": self._create_erp_cte_linked_invoices_page,
            "erp_cte_sync": self._create_erp_cte_sync_page,
            "erp_cte_sync_states": self._create_erp_cte_sync_states_page,
            "erp_fiscal_certificates": self._create_erp_fiscal_certificates_page,
            "erp_fiscal_series": self._create_erp_fiscal_series_page,
            "erp_fiscal_attempts": self._create_erp_fiscal_attempts_page,
            "erp_fiscal_profiles": self._create_erp_fiscal_profiles_page,
            "erp_fiscal_profiles_cte": self._create_erp_fiscal_profiles_cte_page,
            "erp_fiscal_profiles_nfe": self._create_erp_fiscal_profiles_nfe_page,
            "erp_fiscal_profiles_nfse": self._create_erp_fiscal_profiles_nfse_page,
            "erp_branch_parameters": self._create_erp_branch_parameters_page,
            "erp_release_checklist": self._create_erp_release_checklist_page,
            "erp_audit_logs": self._create_erp_audit_logs_page,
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
            "cadastros",
            "module_operacional",
            "module_financeiro",
            "module_rh",
            "module_controladoria",
            "module_cadastros",
            "module_comercial",
            "module_configuracoes",
        ):
            if name == page_name and hasattr(page, "routeRequested"):
                page.routeRequested.connect(self._on_menu_route)

    def _build_module_pages(self):
        from app.ui.pages.main_menu_page import ModuleMenuPage
        from app.ui.windows.amb_module_menus import amb_module_pages

        pages = {}
        for route_key, (title, subtitle, options) in amb_module_pages().items():
            pages[route_key] = ModuleMenuPage(
                title=title,
                subtitle=subtitle,
                options=options,
            )
        return pages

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

    def _create_estoque_dashboard_page(self):
        from app.ui.pages.estoque_dashboard_page import EstoqueDashboardPage

        return EstoqueDashboardPage(controller=self.container.terminal_controller)

    def _create_transportes_dashboard_page(self):
        from app.ui.pages.transportes_dashboard_page import TransportesDashboardPage

        return TransportesDashboardPage(controller=self.container.terminal_controller)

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

    def _create_inputs_page(self):
        from app.ui.pages.expedire_inputs_page import ExpedireInputsPage

        return ExpedireInputsPage(controller=self.container.terminal_controller)

    def _create_cadastros_page(self):
        from app.ui.pages.cadastros_page import CadastrosPage

        return CadastrosPage()

    def _create_erp_admin_page(self):
        from app.ui.pages.erp_foundation_page import ErpAdminPage

        return ErpAdminPage(controller=self.container.erp_foundation_controller)

    def _create_erp_parties_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "parties")

    def _create_erp_cost_centers_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "cost_centers")

    def _create_erp_chart_accounts_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "chart_accounts")

    def _create_erp_contracts_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "contracts")

    def _create_erp_drivers_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "drivers")

    def _create_erp_vehicles_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "vehicles")

    def _create_erp_routes_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "routes")

    def _create_erp_trips_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "trips")

    def _create_erp_trip_cte_links_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "trip_cte_links")

    def _create_erp_trip_document_links_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "trip_document_links")

    def _create_erp_trip_readiness_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "trip_readiness")

    def _create_erp_trip_workflow_events_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "trip_workflow_events")

    def _create_erp_trip_productivity_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "trip_productivity")

    def _create_erp_trip_from_cte_page(self):
        from app.ui.pages.trip_management_page import TripFromCtePage

        return TripFromCtePage(self.container.erp_foundation_controller)

    def _create_erp_maintenance_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "maintenance")

    def _create_erp_payables_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "payables")

    def _create_erp_financial_automation_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "financial_automation")

    def _create_erp_receivables_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "receivables")

    def _create_erp_employees_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "employees")

    def _create_erp_employee_system_users_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "employee_system_users")

    def _create_erp_opportunities_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "opportunities")

    def _create_erp_transport_docs_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "transport_docs")

    def _create_erp_cte_manual_page(self):
        from app.ui.pages.cte_emission_page import CteManualPage

        return CteManualPage(self.container.erp_foundation_controller)

    def _create_erp_cte_batch_page(self):
        from app.ui.pages.cte_emission_page import CteBatchPage

        return CteBatchPage(self.container.erp_foundation_controller)

    def _create_erp_cte_profiles_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "cte_profiles")

    def _create_erp_cte_batches_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "cte_batches")

    def _create_erp_cte_linked_invoices_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "cte_linked_invoices")

    def _create_erp_cte_sync_page(self):
        from app.ui.pages.cte_emission_page import CteSyncPage

        return CteSyncPage(self.container.erp_foundation_controller)

    def _create_erp_cte_sync_states_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "cte_sync_states")

    def _create_erp_fiscal_certificates_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "fiscal_certificates")

    def _create_erp_fiscal_series_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "fiscal_series")

    def _create_erp_fiscal_attempts_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "fiscal_attempts")

    def _create_erp_fiscal_profiles_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "fiscal_profiles")

    def _create_erp_fiscal_profiles_cte_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "fiscal_profiles_cte")

    def _create_erp_fiscal_profiles_nfe_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "fiscal_profiles_nfe")

    def _create_erp_fiscal_profiles_nfse_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "fiscal_profiles_nfse")

    def _create_erp_branch_parameters_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "branch_parameters")

    def _create_erp_release_checklist_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "release_checklist")

    def _create_erp_audit_logs_page(self):
        from app.ui.pages.erp_foundation_page import ErpListPage

        return ErpListPage(self.container.erp_foundation_controller, "audit_logs")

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
        self.sidebar.routeRequested.connect(self._on_menu_route)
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
            try:
                page = self._ensure_terminal_page()
            except Exception as error:
                self._show_navigation_error(route, error)
                return
            self.navigation.show("terminal")
            view_id = route_args.get("view_id")
            if view_id and hasattr(page, "open_view"):
                page.open_view(view_id)
            return

        if route == "terminal":
            try:
                self._ensure_terminal_page()
            except Exception as error:
                self._show_navigation_error(route, error)
                return
            self.navigation.show("terminal")
            return

        if route in self.pages or route in self._page_factories:
            try:
                page = self._ensure_page(route)
            except Exception as error:
                self._show_navigation_error(route, error)
                return
            if page is None:
                self._show_navigation_error(route, ValueError("Rota sem pagina registrada."))
                return
            self.navigation.show(route)
            return

        self._show_navigation_error(route, ValueError("Rota nao encontrada no menu."))

    def _show_navigation_error(self, route: str, error: Exception):
        message = f"Nao foi possivel abrir '{route}': {error}"
        self.set_status(message)
        QMessageBox.warning(self, "Navegacao", message)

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
