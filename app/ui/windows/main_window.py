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
from app.ui.pages.about_page import AboutPage
from app.ui.pages.dashboard_page import DashboardPage
from app.ui.pages.downloads_page import DownloadsPage
from app.ui.pages.history_page import HistoryPage
from app.ui.pages.issuer_page import IssuerPage
from app.ui.pages.management_page import ManagementPage
from app.ui.pages.reports_page import ReportsPage
from app.ui.pages.settings_page import SettingsPage


class MainWindow(QMainWindow):

    def __init__(self, container, bridge):
        super().__init__()

        self.container = container
        self.bridge = bridge

        self._configure_window()
        self._create_ui()
        self._create_pages()
        self._connect_signals()

        self.navigation.show("dashboard")

    # ==========================================================
    # Configuração da Janela
    # ==========================================================

    def _configure_window(self):
        self.setWindowTitle("Expedire Enterprise")
        self.resize(1500, 900)

    # ==========================================================
    # Interface
    # ==========================================================

    def _create_ui(self):

        self.central = QWidget()
        self.setCentralWidget(self.central)

        self.mainLayout = QHBoxLayout(self.central)
        self.mainLayout.setContentsMargins(0, 0, 0, 0)
        self.mainLayout.setSpacing(0)

        # Sidebar
        self.sidebar = Sidebar()
        self.mainLayout.addWidget(self.sidebar)

        # Área principal
        self.contentLayout = QVBoxLayout()
        self.contentLayout.setContentsMargins(0, 0, 0, 0)
        self.contentLayout.setSpacing(0)

        self.mainLayout.addLayout(self.contentLayout)

        # Header
        self.header = Header()
        self.contentLayout.addWidget(self.header)

        # Navegação
        self.navigation = NavigationManager()
        self.contentLayout.addWidget(self.navigation.stack)

        # Barra de Status
        self.status = AppStatusBar()
        self.setStatusBar(self.status)

    # ==========================================================
    # Páginas
    # ==========================================================

    def _create_pages(self):

        self.pages = {
            "dashboard": DashboardPage(
                controller=self.container.dashboard_controller,
                bridge=self.bridge,
            ),
            "downloads": DownloadsPage(
                controller=self.container.download_controller,
            ),
            "issuer": IssuerPage(
                controller=self.container.issue_controller,
            ),
            "management": ManagementPage(
                controller=self.container.management_controller,
            ),
            "history": HistoryPage(
                controller=self.container.download_controller,
            ),
            "reports": ReportsPage(),
            "settings": SettingsPage(
                config=self.container.config,
            ),
            "about": AboutPage(),
        }

        for name, page in self.pages.items():
            self.navigation.add_page(name, page)

    # ==========================================================
    # Conexões
    # ==========================================================

    def _connect_signals(self):

        self.sidebar.pageChanged.connect(
            self.navigation.show_index
        )

    # ==========================================================
    # API Pública
    # ==========================================================

    def set_status(self, message: str):
        self.status.showMessage(message)

    def current_page(self):
        return self.navigation.stack.currentIndex()

    def get_page(self, name: str):
        return self.pages.get(name)

    def refresh_dashboard(self):
        dashboard = self.get_page("dashboard")

        if dashboard and hasattr(dashboard, "refresh"):
            dashboard.refresh()

    def closeEvent(self, event):
        downloads = self.get_page("downloads")
        if downloads:
            downloads.shutdown()
        issuer = self.get_page("issuer")
        if issuer:
            issuer.shutdown()
        event.accept()
