from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QLabel,
    QMainWindow,
    QStatusBar,
    QVBoxLayout,
    QWidget,
)

from app.ui.dashboard_page import DashboardPage


class MainWindow(QMainWindow):

    def __init__(self):
        super().__init__()

        self.setWindowTitle("NFSe Downloader Enterprise")

        self.resize(1400, 900)

        self.setMinimumSize(1200, 700)

        central = QWidget()

        self.setCentralWidget(central)

        layout = QVBoxLayout(central)

        titulo = QLabel("NFSe Downloader Enterprise")

        titulo.setAlignment(Qt.AlignCenter)

        titulo.setStyleSheet("""
            font-size:26px;
            font-weight:bold;
        """)

        layout.addWidget(titulo)

        layout.addWidget(DashboardPage())

        status = QStatusBar()

        status.showMessage("Sistema iniciado")

        self.setStatusBar(status)