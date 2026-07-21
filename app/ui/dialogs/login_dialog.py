from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
)

from app.services.auth_service import AuthService
from app.ui.dialogs.account_dialog import PasswordSetupDialog


class LoginDialog(QDialog):
    def __init__(self, config, parent=None, *, users_loader=None):
        super().__init__(parent)
        self.config = config
        self.user: dict[str, str] = {}
        self.users_loader = users_loader
        self._remote_refresh_attempted = False
        self.auth = AuthService(config.all(), sheet_users=self._load_cached_users())
        self._build_ui()

    def _build_ui(self):
        self.setWindowTitle("Entrar no Expedire")
        self.setModal(True)
        self.setFixedWidth(420)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 24, 28, 24)
        layout.setSpacing(16)

        title = QLabel("Expedire Enterprise")
        title.setObjectName("LoginTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        subtitle = QLabel("Informe seu usuario e senha para iniciar.")
        subtitle.setObjectName("LoginSubtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(subtitle)

        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setFormAlignment(Qt.AlignmentFlag.AlignCenter)
        form.setSpacing(12)

        self.username = QLineEdit()
        self.username.setPlaceholderText("usuario")
        self.username.setClearButtonEnabled(True)
        form.addRow("Usuario", self.username)

        self.password = QLineEdit()
        self.password.setPlaceholderText("senha")
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.returnPressed.connect(self._try_login)
        form.addRow("Senha", self.password)

        layout.addLayout(form)

        first_access = QPushButton("Primeiro acesso / redefinir senha")
        first_access.clicked.connect(lambda: self._open_password_setup())
        layout.addWidget(first_access)

        actions = QHBoxLayout()
        actions.addStretch()

        cancel = QPushButton("Cancelar")
        cancel.clicked.connect(self.reject)
        actions.addWidget(cancel)

        enter = QPushButton("Entrar")
        enter.setDefault(True)
        enter.clicked.connect(self._try_login)
        actions.addWidget(enter)

        layout.addLayout(actions)
        self.username.setFocus()

    def _try_login(self):
        user = self.auth.authenticate(self.username.text(), self.password.text())
        if not user and callable(self.users_loader) and not self._remote_refresh_attempted:
            self._remote_refresh_attempted = True
            try:
                users = list(self.users_loader(force_remote=True) or [])
            except Exception:
                users = []
            if users:
                self.auth = AuthService(self.config.all(), sheet_users=users)
                user = self.auth.authenticate(self.username.text(), self.password.text())
        if not user:
            QMessageBox.warning(
                self,
                "Login",
                "Usuario ou senha invalidos.",
            )
            self.password.clear()
            self.password.setFocus()
            return
        if user.get("require_password_change"):
            QMessageBox.information(
                self,
                "Primeiro acesso",
                "Defina uma senha antes de entrar.",
            )
            self._open_password_setup(prefill=self.username.text())
            self.auth = AuthService(self.config.all(), sheet_users=self._load_cached_users())
            self.password.clear()
            self.password.setFocus()
            return
        self.user = user
        self.accept()

    def _open_password_setup(self, *, prefill: str = ""):
        dialog = PasswordSetupDialog(
            self.config,
            self,
            users_loader=self.users_loader,
        )
        if prefill:
            dialog.identifier.setText(prefill)
        if dialog.exec() == dialog.DialogCode.Accepted:
            self.auth = AuthService(self.config.all(), sheet_users=self._load_cached_users())

    def _load_cached_users(self):
        if not callable(self.users_loader):
            return []
        try:
            return list(self.users_loader(force_remote=False) or [])
        except Exception:
            return []
