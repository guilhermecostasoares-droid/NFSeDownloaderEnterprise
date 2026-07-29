from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from app.core.environment import current_environment
from app.ui.brand import APP_NAME, APP_TAGLINE, logo_path
from app.version import version_label


class AboutPage(QWidget):

    def __init__(self):
        super().__init__()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(12)

        logo = QLabel()
        logo.setAlignment(Qt.AlignLeft)
        pixmap = QPixmap(logo_path())
        if not pixmap.isNull():
            logo.setPixmap(
                pixmap.scaled(
                    360,
                    150,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        layout.addWidget(logo)

        title = QLabel(APP_NAME)
        title.setAlignment(Qt.AlignLeft)
        title.setObjectName("EnterpriseFormTitle")
        layout.addWidget(title)

        version = QLabel(f"{APP_TAGLINE}\n{version_label(current_environment())}")
        version.setObjectName("EnterpriseFormSubtitle")
        layout.addWidget(version)

        description = QLabel(
            "Aplicativo desktop para emissao, gestao, download e integracao de NFS-e. "
            "Integra Portal Nacional, API ADN, Portal Logistica/SAP e base interna SQLite."
        )
        description.setWordWrap(True)
        layout.addWidget(description)

        notes = QLabel(
            "Credenciais do certificado digital nao sao persistidas. "
            "Preferencias locais ficam em app/config/settings.local.json."
        )
        notes.setWordWrap(True)
        notes.setObjectName("EnterpriseFormSubtitle")
        layout.addWidget(notes)

        layout.addStretch()
