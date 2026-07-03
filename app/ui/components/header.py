from PySide6.QtCore import Qt
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QPushButton,
    QHBoxLayout,
    QVBoxLayout,
)

from app.ui.managers.theme_manager import ThemeManager


class Header(QFrame):

    VERSION = "v0.3.1 Alpha"

    def __init__(self):

        super().__init__()

        self.setObjectName("Header")

        self.setFixedHeight(80)

        layout = QHBoxLayout(self)

        layout.setContentsMargins(20, 10, 20, 10)

        layout.setSpacing(15)

        #
        # LOGO
        #

        self.logo = QLabel("🧾")

        self.logo.setObjectName("HeaderLogo")

        self.logo.setFixedWidth(40)

        self.logo.setAlignment(Qt.AlignCenter)

        #
        # TITULOS
        #

        tituloLayout = QVBoxLayout()

        self.title = QLabel("NFSe Downloader Enterprise")

        self.title.setObjectName("HeaderTitle")

        fonte = QFont()

        fonte.setPointSize(15)

        fonte.setBold(True)

        self.title.setFont(fonte)

        self.version = QLabel(self.VERSION)

        self.version.setObjectName("HeaderVersion")

        tituloLayout.addWidget(self.title)

        tituloLayout.addWidget(self.version)

        #
        # ESPAÇO
        #

        layout.addWidget(self.logo)

        layout.addLayout(tituloLayout)

        layout.addStretch()

        #
        # TEMA
        #

        self.themeButton = QPushButton("🌙")

        self.themeButton.setObjectName("ThemeButton")

        self.themeButton.setFixedSize(42,42)

        self.themeButton.clicked.connect(ThemeManager.toggle)

        layout.addWidget(self.themeButton)

        #
        # USUÁRIO
        #

        self.user = QLabel("Guilherme")

        self.user.setObjectName("HeaderUser")

        layout.addWidget(self.user)

        #
        # MENU
        #

        self.menuButton = QPushButton("▼")

        self.menuButton.setObjectName("MenuButton")

        self.menuButton.setFixedSize(32,32)

        layout.addWidget(self.menuButton)