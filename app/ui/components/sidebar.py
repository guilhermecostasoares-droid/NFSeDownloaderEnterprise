from PySide6.QtWidgets import (
    QFrame,
    QPushButton,
    QVBoxLayout,
)


class Sidebar(QFrame):

    def __init__(self):

        super().__init__()

        self.setFixedWidth(220)

        self.setStyleSheet("""
        background:#F5F5F5;
        """)

        layout = QVBoxLayout(self)

        self.dashboard = QPushButton("Dashboard")
        self.downloads = QPushButton("Downloads")
        self.history = QPushButton("Histórico")
        self.settings = QPushButton("Configurações")
        self.reports = QPushButton("Relatórios")
        self.about = QPushButton("Sobre")

        for botao in (
            self.dashboard,
            self.downloads,
            self.history,
            self.settings,
            self.reports,
            self.about,
        ):
            botao.setMinimumHeight(45)
            layout.addWidget(botao)

        layout.addStretch()