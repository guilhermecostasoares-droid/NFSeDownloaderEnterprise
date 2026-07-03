from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QPushButton,
    QLabel,
    QVBoxLayout,
)


class Sidebar(QFrame):

    pageChanged = Signal(int)

    MENUS = [
        ("🏠", "Dashboard"),
        ("📥", "Downloads"),
        ("📄", "Histórico"),
        ("📊", "Relatórios"),
        ("⚙", "Configurações"),
        ("ℹ", "Sobre"),
    ]

    def __init__(self):
        super().__init__()

        self.setObjectName("Sidebar")
        self.setFixedWidth(230)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 20, 15, 20)
        layout.setSpacing(8)

        logo = QLabel("🧾")
        logo.setAlignment(Qt.AlignCenter)
        logo.setObjectName("SidebarLogo")

        layout.addWidget(logo)
        layout.addSpacing(20)

        self.buttons = []

        for index, (icon, text) in enumerate(self.MENUS):

            button = QPushButton(f"{icon}   {text}")

            button.setObjectName("SidebarButton")

            button.setCursor(Qt.PointingHandCursor)

            button.setMinimumHeight(48)

            button.clicked.connect(
                lambda checked=False, i=index: self.change_page(i)
            )

            layout.addWidget(button)

            self.buttons.append(button)

        layout.addStretch()

        version = QLabel("v0.3.1 Alpha")
        version.setAlignment(Qt.AlignCenter)
        version.setObjectName("SidebarVersion")

        layout.addWidget(version)

        self.change_page(0)

    def change_page(self, index):

        self.pageChanged.emit(index)

        for i, button in enumerate(self.buttons):

            if i == index:
                button.setProperty("active", True)
            else:
                button.setProperty("active", False)

            button.style().unpolish(button)
            button.style().polish(button)