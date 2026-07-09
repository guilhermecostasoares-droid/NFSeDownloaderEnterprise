from pathlib import Path

from PySide6.QtWidgets import (
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)


class SettingsPage(QWidget):
    def __init__(self, config):
        super().__init__()
        self.config = config
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)

        title = QLabel("Configurações")
        title.setStyleSheet("font-size:22px; font-weight:bold;")
        layout.addWidget(title)

        form = QFormLayout()
        folder_row = QHBoxLayout()
        self.folder = QLineEdit(self.config.get("download_folder", "downloads"))
        choose = QPushButton("Escolher...")
        choose.clicked.connect(self._choose_folder)
        folder_row.addWidget(self.folder)
        folder_row.addWidget(choose)
        form.addRow("Pasta dos downloads", folder_row)

        self.portal_timeout = QSpinBox()
        self.portal_timeout.setRange(5, 180)
        self.portal_timeout.setSuffix(" segundos")
        self.portal_timeout.setValue(int(self.config.get("timeout", 30000)) // 1000)
        form.addRow("Tempo máximo por ação", self.portal_timeout)

        self.login_timeout = QSpinBox()
        self.login_timeout.setRange(1, 30)
        self.login_timeout.setSuffix(" minutos")
        self.login_timeout.setValue(
            int(self.config.get("login_timeout", 300000)) // 60000
        )
        form.addRow("Tempo para concluir o login", self.login_timeout)
        layout.addLayout(form)

        save = QPushButton("Salvar configurações")
        save.clicked.connect(self._save)
        layout.addWidget(save)
        layout.addStretch()

    def _choose_folder(self):
        folder = QFileDialog.getExistingDirectory(
            self,
            "Escolher pasta de downloads",
            self.folder.text(),
        )
        if folder:
            self.folder.setText(folder)

    def _save(self):
        root = Path(self.folder.text().strip() or "downloads").resolve()
        self.config.config.update(
            {
                "download_folder": str(root),
                "xml_folder": str(root / "xml"),
                "pdf_folder": str(root / "pdf"),
                "timeout": self.portal_timeout.value() * 1000,
                "login_timeout": self.login_timeout.value() * 60000,
            }
        )
        self.config.save()
        QMessageBox.information(self, "Configurações", "Configurações salvas.")
