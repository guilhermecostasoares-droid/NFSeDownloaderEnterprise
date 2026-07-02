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

        lblTitulo = QLabel(titulo)

        lblTitulo.setStyleSheet("font-size:14px")

        lblValor = QLabel(valor)

        lblValor.setStyleSheet("""
            font-size:34px;
            font-weight:bold;
        """)

        layout.addWidget(lblTitulo)

        layout.addWidget(lblValor)


class DashboardPage(QWidget):

    def __init__(self):

        super().__init__()

        grid = QGridLayout(self)

        grid.addWidget(DashboardCard("XML Baixados", "0"), 0, 0)

        grid.addWidget(DashboardCard("PDF Baixados", "0"), 0, 1)

        grid.addWidget(DashboardCard("Downloads Hoje", "0"), 1, 0)

        grid.addWidget(DashboardCard("Erros", "0"), 1, 1)