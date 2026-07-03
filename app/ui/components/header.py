from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QHBoxLayout,
    QPushButton,
)


class Header(QFrame):

    def __init__(self):

        super().__init__()

        self.setFixedHeight(70)

        self.setStyleSheet("""
        background:#1E293B;
        color:white;
        """)

        layout = QHBoxLayout(self)

        titulo = QLabel("NFSe Downloader Enterprise")

        titulo.setStyleSheet("""
            font-size:20px;
            font-weight:bold;
        """)

        layout.addWidget(titulo)

        layout.addStretch()

        self.themeButton = QPushButton("🌓")

        from app.ui.managers.theme_manager import ThemeManager

        self.themeButton.clicked.connect(ThemeManager.toggle)

        self.themeButton.setFixedSize(40,40)

        layout.addWidget(self.themeButton)