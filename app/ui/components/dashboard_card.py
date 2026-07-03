from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout


class DashboardCard(QFrame):
    def __init__(self, title: str, value: str = "0", color: str = "#2563EB"):
        super().__init__()

        self.setObjectName("DashboardCard")

        self.setStyleSheet(f"""
        #DashboardCard {{
            background: white;
            border: 1px solid #D9D9D9;
            border-radius: 10px;
        }}

        QLabel#Title {{
            color:#555;
            font-size:12px;
        }}

        QLabel#Value {{
            color:{color};
            font-size:32px;
            font-weight:bold;
        }}
        """)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(20,20,20,20)

        self.title = QLabel(title)
        self.title.setObjectName("Title")

        self.value = QLabel(value)
        self.value.setObjectName("Value")
        self.value.setAlignment(Qt.AlignLeft)

        layout.addWidget(self.title)
        layout.addStretch()
        layout.addWidget(self.value)

    def setValue(self, value):
        self.value.setText(str(value))