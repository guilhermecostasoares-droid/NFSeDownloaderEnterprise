from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class AboutPage(QWidget):

    def __init__(self):
        super().__init__()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)

        title = QLabel("Expedire Enterprise")
        title.setAlignment(Qt.AlignLeft)
        title.setStyleSheet("font-size: 22px; font-weight: bold;")
        layout.addWidget(title)

        version = QLabel("Versão 1.0.0")
        version.setStyleSheet("color: #666;")
        layout.addWidget(version)

        description = QLabel(
            "Aplicativo desktop para emissão, gestão, download e integração de NFS-e. "
            "Integra Portal Nacional, API ADN, Portal Logística/SAP e base interna SQLite."
        )
        description.setWordWrap(True)
        layout.addWidget(description)

        notes = QLabel(
            "Credenciais do certificado digital não são persistidas. "
            "Preferências locais ficam em app/config/settings.local.json."
        )
        notes.setWordWrap(True)
        notes.setStyleSheet("color: #666;")
        layout.addWidget(notes)

        layout.addStretch()
