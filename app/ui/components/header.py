from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from app.ui.brand import APP_NAME, APP_TAGLINE, mark_path
from app.ui.managers.theme_manager import ThemeManager


class Header(QFrame):
    VERSION = "Expedire 2026"

    def __init__(self):
        super().__init__()
        self.setObjectName("Header")
        self.setFixedHeight(72)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(22, 10, 22, 10)
        layout.setSpacing(14)

        self.logo = QLabel()
        self.logo.setObjectName("HeaderLogo")
        self.logo.setFixedSize(42, 42)
        self.logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pixmap = QPixmap(mark_path())
        if not pixmap.isNull():
            self.logo.setPixmap(
                pixmap.scaled(
                    42,
                    42,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        else:
            self.logo.setText("EX")

        title_layout = QVBoxLayout()
        title_layout.setSpacing(2)

        self.title = QLabel(APP_NAME)
        self.title.setObjectName("HeaderTitle")

        self.version = QLabel(APP_TAGLINE)
        self.version.setObjectName("HeaderVersion")

        title_layout.addWidget(self.title)
        title_layout.addWidget(self.version)

        layout.addWidget(self.logo)
        layout.addLayout(title_layout)
        layout.addStretch()

        self.themeButton = QPushButton("Tema")
        self.themeButton.setObjectName("ThemeButton")
        self.themeButton.setMinimumSize(72, 36)
        self.themeButton.clicked.connect(ThemeManager.toggle)
        layout.addWidget(self.themeButton)

        self.user = QLabel("Operacao")
        self.user.setObjectName("HeaderUser")
        self.user.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.user)

        self.menuButton = QPushButton("Conta")
        self.menuButton.setObjectName("MenuButton")
        self.menuButton.setMinimumSize(72, 36)
        layout.addWidget(self.menuButton)
