from app.config.config_manager import ConfigManager
from app.core.event_bus import EventBus
from app.database import Database


class ServiceContainer:
    """
    Container de dependências da aplicação.

    Todas as dependências são criadas sob demanda
    (Lazy Loading).

    Nenhuma classe da aplicação deve instanciar
    Services, Repositories ou Controllers diretamente.

    Toda criação deve passar por este container.
    """

    _instance = None

    # =====================================================
    # Singleton
    # =====================================================

    def __new__(cls):

        if cls._instance is None:

            cls._instance = super().__new__(cls)

            cls._instance._initialize()

        return cls._instance

    # =====================================================
    # Inicialização
    # =====================================================

    def _initialize(self):

        # Core

        self._config = None

        self._event_bus = None

        self._database = None

        self._logger = None
        self._tenant_context = None

        # Services

        self._selector = None

        self._dashboard = None

        self._spreadsheet_import = None
        self._service_invoice_import = None
        self._equipment_governance_service = None
        self._nfse_shared_sync_service = None
        self._audit_service = None
        self._sap_terminal_event_service = None
        self._erp_foundation_service = None
        self._fiscal_emission_service = None
        self._cte_emission_service = None
        self._cte_homologation_service = None
        self._cte_sync_service = None
        self._trip_management_service = None
        self._operational_readiness_service = None
        self._financial_automation_service = None
        self._enterprise_governance_service = None

        # Repository

        self._download_repository = None
        self._service_invoice_repository = None
        self._service_recipient_repository = None
        self._erp_foundation_repository = None

        # Controllers

        self._dashboard_controller = None

        self._download_controller = None
        self._issue_controller = None
        self._management_controller = None
        self._cadastros_controller = None
        self._equipment_controller = None
        self._terminal_controller = None
        self._erp_foundation_controller = None

    # =====================================================
    # Config
    # =====================================================

    @property
    def config(self):

        if self._config is None:

            self._config = ConfigManager()

        return self._config

    # =====================================================
    # EventBus
    # =====================================================

    @property
    def event_bus(self):

        if self._event_bus is None:

            self._event_bus = EventBus()

        return self._event_bus

    # =====================================================
    # Database
    # =====================================================

    @property
    def database(self):

        if self._database is None:

            self._database = Database()

        return self._database

    # =====================================================
    # Logger
    # =====================================================

    @property
    def logger(self):

        if self._logger is None:

            from app.services.logger_service import LoggerService

            self._logger = LoggerService()

        return self._logger

    @property
    def tenant_context(self):

        if self._tenant_context is None:

            from app.core.tenant_context import TenantContext

            self._tenant_context = TenantContext.from_config(self.config.all())

        return self._tenant_context

    # =====================================================
    # Selector Service
    # =====================================================

    @property
    def selector(self):

        if self._selector is None:

            from app.services.selector_service import SelectorService

            self._selector = SelectorService()

        return self._selector

    # =====================================================
    # Dashboard Service
    # =====================================================

    @property
    def dashboard(self):

        if self._dashboard is None:

            from app.services.dashboard_service import DashboardService

            self._dashboard = DashboardService(
                self.service_invoice_repository,
            )

        return self._dashboard

    # =====================================================
    # Spreadsheet Import
    # =====================================================

    @property
    def spreadsheet_import(self):

        if self._spreadsheet_import is None:
            from app.services.spreadsheet_import_service import SpreadsheetImportService

            self._spreadsheet_import = SpreadsheetImportService()

        return self._spreadsheet_import

    @property
    def service_invoice_import(self):

        if self._service_invoice_import is None:
            from app.services.service_invoice_import_service import ServiceInvoiceImportService

            self._service_invoice_import = ServiceInvoiceImportService()

        return self._service_invoice_import

    @property
    def audit_service(self):

        if self._audit_service is None:
            from app.services.audit_service import AuditService

            self._audit_service = AuditService(
                self.database,
                self.config.all(),
                tenant_context=self.tenant_context,
            )

        return self._audit_service

    @property
    def equipment_governance_service(self):

        if self._equipment_governance_service is None:
            from app.services.appsheet.terminal_backend import build_terminal_cache
            from app.services.equipment_governance_service import EquipmentGovernanceService

            self._equipment_governance_service = EquipmentGovernanceService(
                self.config.all(),
                audit_service=self.audit_service,
                database=self.database,
                cache=build_terminal_cache(self.config.all(), database=self.database),
            )

        return self._equipment_governance_service

    @property
    def nfse_shared_sync_service(self):

        if self._nfse_shared_sync_service is None:
            from app.services.nfse_shared_sheet_sync_service import NfseSharedSheetSyncService

            self._nfse_shared_sync_service = NfseSharedSheetSyncService(
                self.config.all(),
                self.database,
            )

        return self._nfse_shared_sync_service

    @property
    def sap_terminal_event_service(self):

        if self._sap_terminal_event_service is None:
            from app.services.sap_terminal_event_service import SapTerminalEventService

            self._sap_terminal_event_service = SapTerminalEventService(
                self.config.all,
                event_bus=self.event_bus,
                terminal_service=lambda: self.terminal_controller.service,
                logger=self.logger,
            )

        return self._sap_terminal_event_service

    @property
    def erp_foundation_service(self):

        if self._erp_foundation_service is None:
            from app.services.erp_foundation_service import ErpFoundationService

            self._erp_foundation_service = ErpFoundationService(
                self.erp_foundation_repository,
            )

        return self._erp_foundation_service

    @property
    def fiscal_emission_service(self):

        if self._fiscal_emission_service is None:
            from app.services.fiscal_emission_service import FiscalEmissionService

            self._fiscal_emission_service = FiscalEmissionService(
                self.erp_foundation_repository,
                config=self.config.all(),
            )

        return self._fiscal_emission_service

    @property
    def cte_emission_service(self):

        if self._cte_emission_service is None:
            from app.services.cte_emission_service import CteEmissionService

            self._cte_emission_service = CteEmissionService(
                self.erp_foundation_repository,
                config=self.config.all(),
            )

        return self._cte_emission_service

    @property
    def cte_homologation_service(self):

        if self._cte_homologation_service is None:
            from app.services.cte_homologation_service import CteHomologationService

            self._cte_homologation_service = CteHomologationService(
                self.erp_foundation_repository,
                self.fiscal_emission_service,
            )

        return self._cte_homologation_service

    @property
    def cte_sync_service(self):

        if self._cte_sync_service is None:
            from app.services.cte_sync_service import CteSyncService

            self._cte_sync_service = CteSyncService(
                self.erp_foundation_repository,
                config=self.config.all(),
            )

        return self._cte_sync_service

    @property
    def trip_management_service(self):

        if self._trip_management_service is None:
            from app.services.trip_management_service import TripManagementService

            self._trip_management_service = TripManagementService(
                self.erp_foundation_repository,
                config=self.config.all(),
            )

        return self._trip_management_service

    @property
    def operational_readiness_service(self):

        if self._operational_readiness_service is None:
            from app.services.operational_readiness_service import OperationalReadinessService

            self._operational_readiness_service = OperationalReadinessService(
                self.erp_foundation_repository,
            )

        return self._operational_readiness_service

    @property
    def financial_automation_service(self):

        if self._financial_automation_service is None:
            from app.services.financial_automation_service import FinancialAutomationService

            self._financial_automation_service = FinancialAutomationService(
                self.erp_foundation_repository,
            )

        return self._financial_automation_service

    @property
    def enterprise_governance_service(self):

        if self._enterprise_governance_service is None:
            from app.services.enterprise_governance_service import EnterpriseGovernanceService

            self._enterprise_governance_service = EnterpriseGovernanceService(
                self.erp_foundation_repository,
                audit_service=self.audit_service,
            )

        return self._enterprise_governance_service

    # =====================================================
    # Download Repository
    # =====================================================

    @property
    def download_repository(self):

        if self._download_repository is None:

            from app.repositories.download_repository import DownloadRepository

            self._download_repository = DownloadRepository(
                self.database,
                audit_service=self.audit_service,
                tenant_context=self.tenant_context,
            )

        return self._download_repository

    @property
    def service_invoice_repository(self):

        if self._service_invoice_repository is None:

            from app.repositories.service_invoice_repository import ServiceInvoiceRepository

            self._service_invoice_repository = ServiceInvoiceRepository(
                self.database,
                sync_service=None,
                audit_service=self.audit_service,
                tenant_context=self.tenant_context,
            )

        return self._service_invoice_repository

    @property
    def service_recipient_repository(self):

        if self._service_recipient_repository is None:

            from app.repositories.service_recipient_repository import ServiceRecipientRepository

            self._service_recipient_repository = ServiceRecipientRepository(
                self.database,
                audit_service=self.audit_service,
                tenant_context=self.tenant_context,
            )

        return self._service_recipient_repository

    @property
    def erp_foundation_repository(self):

        if self._erp_foundation_repository is None:

            from app.repositories.erp_foundation_repository import ErpFoundationRepository

            self._erp_foundation_repository = ErpFoundationRepository(
                self.database,
                audit_service=self.audit_service,
                tenant_context=self.tenant_context,
            )

        return self._erp_foundation_repository

    # =====================================================
    # Dashboard Controller
    # =====================================================

    @property
    def dashboard_controller(self):

        if self._dashboard_controller is None:

            from app.controllers.dashboard_controller import DashboardController

            self._dashboard_controller = DashboardController(
                self
            )

        return self._dashboard_controller

    # =====================================================
    # Download Controller
    # =====================================================

    @property
    def download_controller(self):

        if self._download_controller is None:
            from app.controllers.download_controller import DownloadController

            self._download_controller = DownloadController(self)

        return self._download_controller

    @property
    def issue_controller(self):

        if self._issue_controller is None:
            from app.controllers.issue_controller import IssueController

            self._issue_controller = IssueController(self)

        return self._issue_controller

    @property
    def management_controller(self):

        if self._management_controller is None:
            from app.controllers.management_controller import ManagementController

            self._management_controller = ManagementController(self)

        return self._management_controller

    @property
    def cadastros_controller(self):

        if self._cadastros_controller is None:
            from app.controllers.cadastros_controller import CadastrosController

            self._cadastros_controller = CadastrosController(self)

        return self._cadastros_controller

    @property
    def equipment_controller(self):

        if self._equipment_controller is None:
            from app.controllers.equipment_controller import EquipmentController

            self._equipment_controller = EquipmentController(self)

        return self._equipment_controller

    @property
    def terminal_controller(self):

        if self._terminal_controller is None:
            from app.controllers.terminal_controller import TerminalController

            self._terminal_controller = TerminalController(self)

        return self._terminal_controller

    @property
    def erp_foundation_controller(self):

        if self._erp_foundation_controller is None:
            from app.controllers.erp_foundation_controller import ErpFoundationController

            self._erp_foundation_controller = ErpFoundationController(self)

        return self._erp_foundation_controller

    # =====================================================
    # Reset
    # =====================================================

    def reset(self):

        self._initialize()

    def switch_tenant(self, company_id: str, branch_id: str):
        from app.core.tenant_context import DEFAULT_BRANCH_ID, DEFAULT_COMPANY_ID, TenantContext

        current_user = self.config.get("current_user", {})
        user_id = ""
        user_name = ""
        if isinstance(current_user, dict):
            user_id = str(
                current_user.get("id")
                or current_user.get("user_id")
                or current_user.get("email")
                or current_user.get("username")
                or ""
            ).strip()
            user_name = str(
                current_user.get("name")
                or current_user.get("nome")
                or current_user.get("display_name")
                or current_user.get("username")
                or user_id
                or ""
            ).strip()

        self.config.set(
            "tenant",
            {
                "company_id": str(company_id or "").strip() or DEFAULT_COMPANY_ID,
                "branch_id": str(branch_id or "").strip() or DEFAULT_BRANCH_ID,
            },
        )
        self._tenant_context = TenantContext(
            company_id=str(company_id or "").strip() or DEFAULT_COMPANY_ID,
            branch_id=str(branch_id or "").strip() or DEFAULT_BRANCH_ID,
            user_id=user_id,
            user_name=user_name,
        )
        self._audit_service = None
        self._download_repository = None
        self._service_invoice_repository = None
        self._service_recipient_repository = None
        self._erp_foundation_repository = None
        self._dashboard = None
        self._equipment_governance_service = None
        self._erp_foundation_service = None
        self._fiscal_emission_service = None
        self._cte_emission_service = None
        self._cte_homologation_service = None
        self._cte_sync_service = None
        self._trip_management_service = None
        self._operational_readiness_service = None
        self._enterprise_governance_service = None


# =====================================================
# Instância Global
# =====================================================

container = ServiceContainer()
