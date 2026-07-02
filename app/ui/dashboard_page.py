from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QLabel,
    QVBoxLayout,
    QWidget,
)


class DashboardCard(QFrame):

    def __init__(self, titulo, valor):
        super().__init__()

        self.setFrameShape(QFrame.StyledPanel)

        layout = QVBoxLayout(self)

        layout.addWidget(QLabel(titulo))

        valorLabel = QLabel(valor)

        valorLabel.setStyleSheet("""
            font-size:32px;
            font-weight:bold;
        """)

        layout.addWidget(valorLabel)


class DashboardPage(QWidget):

    def __init__(self):
        super().__init__()

        grid = QGridLayout(self)

        grid.addWidget(DashboardCard("XML", "0"), 0, 0)
        grid.addWidget(DashboardCard("PDF", "0"), 0, 1)
        grid.addWidget(DashboardCard("Downloads", "0"), 1, 0)
        grid.addWidget(DashboardCard("Erros", "0"), 1, 1)