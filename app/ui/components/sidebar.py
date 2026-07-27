from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QPushButton,
    QVBoxLayout,
)


class Sidebar(QFrame):

    pageChanged = Signal(str)

    MENUS = [
        ("MENU", "Menu Principal", "main_menu"),
        ("IN", "Inputs", "inputs"),
        ("CFG", "Configurações", "settings"),
        ("INFO", "Sobre", "about"),
    ]

    def __init__(self):
        super().__init__()

        self.setObjectName("Sidebar")
        self._expanded = True
        self.setFixedWidth(248)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 22, 18, 18)
        layout.setSpacing(10)

        self.toggle_button = QPushButton("<<")
        self.toggle_button.setObjectName("SidebarToggle")
        self.toggle_button.setToolTip("Recolher menu")
        self.toggle_button.setFixedSize(38, 34)
        self.toggle_button.clicked.connect(self.toggle)
        layout.addWidget(self.toggle_button, alignment=Qt.AlignmentFlag.AlignRight)

        self.logo = QLabel("EXPEDIRE")
        self.logo.setObjectName("SidebarLogo")
        self.logo.setAlignment(Qt.AlignmentFlag.AlignLeft)

        self.subtitle = QLabel("Enterprise Operations")
        self.subtitle.setObjectName("SidebarSubtitle")
        self.subtitle.setAlignment(Qt.AlignmentFlag.AlignLeft)

        layout.addWidget(self.logo)
        layout.addWidget(self.subtitle)
        layout.addSpacing(18)

        self.buttons = []

        for index, (icon, text, _page_key) in enumerate(self.MENUS):
            button = QPushButton(f"{icon}  {text}")
            button.setObjectName("SidebarButton")
            button.setCursor(Qt.PointingHandCursor)
            button.setMinimumHeight(44)
            button.clicked.connect(lambda checked=False, i=index: self.change_page(i))
            layout.addWidget(button)
            self.buttons.append(button)

        layout.addStretch()

        self.version = QLabel("Expedire 2026")
        self.version.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.version.setObjectName("SidebarVersion")

        layout.addWidget(self.version)

        self.change_page(0)
        self.set_expanded(False)

    def toggle(self):
        self.set_expanded(not self._expanded)

    def set_expanded(self, expanded: bool):
        self._expanded = bool(expanded)
        self.setFixedWidth(248 if self._expanded else 72)
        self.toggle_button.setText("<<" if self._expanded else ">>")
        self.toggle_button.setToolTip("Recolher menu" if self._expanded else "Exibir menu")
        self.logo.setText("EXPEDIRE" if self._expanded else "EX")
        self.logo.setAlignment(
            Qt.AlignmentFlag.AlignLeft if self._expanded else Qt.AlignmentFlag.AlignCenter
        )
        self.subtitle.setVisible(self._expanded)
        self.version.setVisible(self._expanded)
        for button, (icon, text, _key) in zip(self.buttons, self.MENUS):
            button.setText(f"{icon}  {text}" if self._expanded else icon)
            button.setToolTip(text)

    def change_page(self, index):
        page_key = self.MENUS[index][2]
        self.pageChanged.emit(page_key)

        for i, button in enumerate(self.buttons):
            button.setProperty("active", i == index)
            button.style().unpolish(button)
            button.style().polish(button)

    def select_page(self, page_key: str):
        for index, (_, _, key) in enumerate(self.MENUS):
            if key == page_key:
                self.change_page(index)
                return
