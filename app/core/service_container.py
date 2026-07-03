from app.config.config_manager import ConfigManager

from app.core.event_bus import EventBus

from app.database import Database

from app.repositories.download_repository import DownloadRepository

from app.services.dashboard_service import DashboardService
from app.services.logger_service import LoggerService
from app.services.selector_service import SelectorService


class ServiceContainer:
    """
    Container de dependências da aplicação.

    Todas as dependências são criadas sob demanda
    (Lazy Loading), evitando inicializações desnecessárias
    e eliminando importações circulares.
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

        self._config = None

        self._event_bus = None

        self._database = None

        self._logger = None

        self._selector = None

        self._dashboard = None

        self._download_repository = None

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
    # Dashboard
    # =====================================================

    @property
    def dashboard(self):

        if self._dashboard is None:

            self._dashboard = DashboardService()

        return self._dashboard

    # =====================================================
    # Selector
    # =====================================================

    @property
    def selector(self):

        if self._selector is None:

            self._selector = SelectorService()

        return self._selector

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

    # =====================================================
    # Reset
    # =====================================================

    def reset(self):

        self._initialize()


# =====================================================
# Instância Global
# =====================================================

container = ServiceContainer()