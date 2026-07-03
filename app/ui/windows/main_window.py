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

from app.ui.pages.dashboard_page import DashboardPage


class MainWindow(QMainWindow):

    def __init__(self):

        super().__init__()

        self.setWindowTitle("NFSe Downloader Enterprise")

        self.resize(1500,900)

        central = QWidget()

        self.setCentralWidget(central)

        principal = QHBoxLayout(central)

        self.sidebar = Sidebar()

        principal.addWidget(self.sidebar)

        conteudo = QVBoxLayout()

        principal.addLayout(conteudo)

        self.header = Header()

        conteudo.addWidget(self.header)

        self.navigation = NavigationManager()

        self.dashboard = DashboardPage()

        self.navigation.add_page("dashboard",self.dashboard)

        conteudo.addWidget(self.navigation.stack)

        self.setStatusBar(AppStatusBar())

        self.sidebar.dashboard.clicked.connect(
            lambda:self.navigation.show("dashboard")
        )

        self.navigation.show("dashboard")