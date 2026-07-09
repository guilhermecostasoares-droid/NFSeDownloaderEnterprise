from app.config.config_manager import ConfigManager
from app.controllers.dashboard_controller import DashboardController
from app.controllers.download_controller import DownloadController
from app.controllers.issue_controller import IssueController
from app.controllers.management_controller import ManagementController
from app.core.event_bus import EventBus
from app.database import Database
from app.repositories.download_repository import DownloadRepository
from app.repositories.service_invoice_repository import ServiceInvoiceRepository
from app.services.dashboard_service import DashboardService
from app.services.logger_service import LoggerService
from app.services.selector_service import SelectorService
from app.services.service_invoice_import_service import ServiceInvoiceImportService
from app.services.spreadsheet_import_service import SpreadsheetImportService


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

        # Services

        self._selector = None

        self._dashboard = None

        self._spreadsheet_import = None
        self._service_invoice_import = None

        # Repository

        self._download_repository = None
        self._service_invoice_repository = None

        # Controllers

        self._dashboard_controller = None

        self._download_controller = None
        self._issue_controller = None
        self._management_controller = None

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

            self._logger = LoggerService()

        return self._logger

    # =====================================================
    # Selector Service
    # =====================================================

    @property
    def selector(self):

        if self._selector is None:

            self._selector = SelectorService()

        return self._selector

    # =====================================================
    # Dashboard Service
    # =====================================================

    @property
    def dashboard(self):

        if self._dashboard is None:

            self._dashboard = DashboardService(
                self.download_repository
            )

        return self._dashboard

    # =====================================================
    # Spreadsheet Import
    # =====================================================

    @property
    def spreadsheet_import(self):

        if self._spreadsheet_import is None:
            self._spreadsheet_import = SpreadsheetImportService()

        return self._spreadsheet_import

    @property
    def service_invoice_import(self):

        if self._service_invoice_import is None:
            self._service_invoice_import = ServiceInvoiceImportService()

        return self._service_invoice_import

    # =====================================================
    # Download Repository
    # =====================================================

    @property
    def download_repository(self):

        if self._download_repository is None:

            self._download_repository = DownloadRepository(
                self.database
            )

        return self._download_repository

    @property
    def service_invoice_repository(self):

        if self._service_invoice_repository is None:

            self._service_invoice_repository = ServiceInvoiceRepository(
                self.database
            )

        return self._service_invoice_repository

    # =====================================================
    # Dashboard Controller
    # =====================================================

    @property
    def dashboard_controller(self):

        if self._dashboard_controller is None:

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
            self._download_controller = DownloadController(self)

        return self._download_controller

    @property
    def issue_controller(self):

        if self._issue_controller is None:
            self._issue_controller = IssueController(self)

        return self._issue_controller

    @property
    def management_controller(self):

        if self._management_controller is None:
            self._management_controller = ManagementController(self)

        return self._management_controller

    # =====================================================
    # Reset
    # =====================================================

    def reset(self):

        self._initialize()


# =====================================================
# Instância Global
# =====================================================

container = ServiceContainer()
