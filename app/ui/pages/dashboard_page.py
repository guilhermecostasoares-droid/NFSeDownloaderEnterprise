from PySide6.QtWidgets import QWidget, QGridLayout

from app.ui.components.dashboard_card import DashboardCard


class DashboardPage(QWidget):

    def __init__(self):

        super().__init__()

        layout = QGridLayout(self)

        layout.setContentsMargins(20,20,20,20)

        layout.setSpacing(20)

        layout.addWidget(DashboardCard("XML Baixados","0"),0,0)

        layout.addWidget(DashboardCard("PDF Baixados","0"),0,1)

        layout.addWidget(DashboardCard("Downloads Hoje","0"),1,0)

        layout.addWidget(DashboardCard("Erros","0"),1,1)