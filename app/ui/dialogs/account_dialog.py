from __future__ import annotations

from copy import deepcopy
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from app.services.auth_service import AuthService


class AccountDialog(QDialog):
    def __init__(self, config, parent=None, *, terminal_controller=None):
        super().__init__(parent)
        self.config = config
        self.terminal_controller = terminal_controller
        self.updated_user: dict[str, Any] | None = None
        self.current_user = dict(config.get("current_user", {}) or {})
        self._build_ui()

    def _build_ui(self):
        self.setWindowTitle("Conta")
        self.setModal(True)
        self.setMinimumWidth(460)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        title = QLabel("Minha conta")
        title.setStyleSheet("font-size:18px; font-weight:800;")
        layout.addWidget(title)

        tabs = QTabWidget()
        layout.addWidget(tabs)

        profile_tab = QWidget()
        profile_form = QFormLayout(profile_tab)
        profile_form.setSpacing(10)

        self.name = QLineEdit(str(self.current_user.get("name") or ""))
        self.email = QLineEdit(str(self.current_user.get("email") or ""))
        self.username = QLineEdit(str(self.current_user.get("username") or ""))
        self.role = QLineEdit(str(self.current_user.get("role") or ""))
        self.cpf = QLineEdit(str(self.current_user.get("CPF") or ""))
        profile_form.addRow("Nome", self.name)
        profile_form.addRow("Email", self.email)
        profile_form.addRow("Usuario", self.username)
        profile_form.addRow("Funcao", self.role)
        profile_form.addRow("CPF", self.cpf)
        tabs.addTab(profile_tab, "Cadastro")

        password_tab = QWidget()
        password_form = QFormLayout(password_tab)
        password_form.setSpacing(10)
        self.current_password = QLineEdit()
        self.current_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.new_password = QLineEdit()
        self.new_password.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm_password = QLineEdit()
        self.confirm_password.setEchoMode(QLineEdit.EchoMode.Password)
        password_form.addRow("Senha atual", self.current_password)
        password_form.addRow("Nova senha", self.new_password)
        password_form.addRow("Confirmar senha", self.confirm_password)
        tabs.addTab(password_tab, "Senha")

        actions = QHBoxLayout()
        actions.addStretch()
        close = QPushButton("Cancelar")
        close.clicked.connect(self.reject)
        actions.addWidget(close)
        save = QPushButton("Salvar")
        save.setDefault(True)
        save.clicked.connect(self._save)
        actions.addWidget(save)
        layout.addLayout(actions)

    def _save(self):
        if self.new_password.text() or self.confirm_password.text():
            if not self._validate_password_change():
                return

        username = self.username.text().strip() or self.current_user.get("username") or ""
        profile = {
            "username": username,
            "usuario": username,
            "name": self.name.text().strip() or username,
            "Nome": self.name.text().strip() or username,
            "email": self.email.text().strip(),
            "Email": self.email.text().strip(),
            "role": self.role.text().strip(),
            "Funcao": self.role.text().strip(),
            "Função": self.role.text().strip(),
            "CPF": self.cpf.text().strip(),
        }
        password = self.new_password.text() if self.new_password.text() else None
        self._upsert_local_user(profile, password=password, require_change=False)
        if password is not None:
            profile["password_hash"] = AuthService.hash_password(password)
        profile["first_access"] = False
        profile["require_password_change"] = False
        self._try_update_remote_user(profile)
        self.updated_user = AuthService.public_user(profile)
        self.config.config["current_user"] = self.updated_user
        QMessageBox.information(self, "Conta", "Cadastro atualizado.")
        self.accept()

    def _validate_password_change(self) -> bool:
        new_password = self.new_password.text()
        if len(new_password) < 6:
            QMessageBox.warning(self, "Senha", "A nova senha deve ter ao menos 6 caracteres.")
            return False
        if new_password != self.confirm_password.text():
            QMessageBox.warning(self, "Senha", "A confirmacao da senha nao confere.")
            return False

        identifier = (
            self.current_user.get("username")
            or self.current_user.get("email")
            or self.username.text()
        )
        current_password = self.current_password.text()
        if current_password:
            auth = AuthService(self.config.all())
            if not auth.authenticate(str(identifier), current_password):
                QMessageBox.warning(self, "Senha", "Senha atual invalida.")
                return False
        return True

    def _upsert_local_user(
        self,
        profile: dict[str, Any],
        *,
        password: str | None,
        require_change: bool,
    ) -> None:
        users = _local_auth_users(self.config)
        identifier = (
            self.current_user.get("username")
            or self.current_user.get("email")
            or profile.get("username")
            or profile.get("email")
        )
        target = _find_user_in_list(users, str(identifier or profile.get("username") or ""))
        if target is None:
            target = {}
            users.append(target)
        target.update(profile)
        if password is not None:
            target.pop("password", None)
            target.pop("Senha", None)
            target["password_hash"] = AuthService.hash_password(password)
        target["require_password_change"] = bool(require_change)
        target["first_access"] = bool(require_change)
        self.config.save()

    def _try_update_remote_user(self, profile: dict[str, Any]) -> None:
        if self.terminal_controller is None:
            return
        try:
            rows = self.terminal_controller.fetch_rows("Users", limit=None)
        except Exception:
            return
        identifier = (
            self.current_user.get("username")
            or self.current_user.get("email")
            or profile.get("username")
        )
        row = _find_user_in_list(rows, str(identifier or ""))
        if row is None:
            return
        updated = dict(row)
        for key in ("Nome", "Email", "CPF"):
            if profile.get(key):
                updated[key] = profile[key]
        if profile.get("Função"):
            updated["Função"] = profile["Função"]
        if profile.get("username"):
            updated["Usuário"] = profile["username"]
        try:
            self.terminal_controller.edit_rows("Users", [updated])
        except Exception:
            pass


class PasswordSetupDialog(QDialog):
    def __init__(self, config, parent=None, *, users_loader=None):
        super().__init__(parent)
        self.config = config
        self.users_loader = users_loader
        self._build_ui()

    def _build_ui(self):
        self.setWindowTitle("Primeiro acesso / redefinir senha")
        self.setModal(True)
        self.setFixedWidth(430)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(14)

        title = QLabel("Definir senha")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size:18px; font-weight:800;")
        layout.addWidget(title)

        form = QFormLayout()
        self.identifier = QLineEdit()
        self.identifier.setPlaceholderText("usuario, email ou CPF")
        self.password = QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.confirm = QLineEdit()
        self.confirm.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("Identificacao", self.identifier)
        form.addRow("Nova senha", self.password)
        form.addRow("Confirmar", self.confirm)
        layout.addLayout(form)

        actions = QHBoxLayout()
        actions.addStretch()
        cancel = QPushButton("Cancelar")
        cancel.clicked.connect(self.reject)
        actions.addWidget(cancel)
        save = QPushButton("Definir senha")
        save.setDefault(True)
        save.clicked.connect(self._save)
        actions.addWidget(save)
        layout.addLayout(actions)

    def _save(self):
        identifier = self.identifier.text().strip()
        if not identifier:
            QMessageBox.warning(self, "Senha", "Informe usuario, email ou CPF.")
            return
        if len(self.password.text()) < 6:
            QMessageBox.warning(self, "Senha", "A senha deve ter ao menos 6 caracteres.")
            return
        if self.password.text() != self.confirm.text():
            QMessageBox.warning(self, "Senha", "A confirmacao da senha nao confere.")
            return

        user = self._find_user(identifier)
        if user is None:
            QMessageBox.warning(self, "Senha", "Usuario nao encontrado.")
            return

        profile = dict(user)
        username = AuthService._username_for(profile) or identifier
        profile.update(
            {
                "username": username,
                "usuario": username,
                "name": profile.get("name") or profile.get("Nome") or username,
                "Nome": profile.get("Nome") or profile.get("name") or username,
                "email": profile.get("email") or profile.get("Email") or "",
                "Email": profile.get("Email") or profile.get("email") or "",
            }
        )
        users = _local_auth_users(self.config)
        target = _find_user_in_list(users, identifier)
        if target is None:
            target = {}
            users.append(target)
        target.update(profile)
        target.pop("password", None)
        target.pop("Senha", None)
        target["password_hash"] = AuthService.hash_password(self.password.text())
        target["first_access"] = False
        target["require_password_change"] = False
        self.config.save()
        QMessageBox.information(self, "Senha", "Senha definida. Voce ja pode entrar.")
        self.accept()

    def _find_user(self, identifier: str) -> dict[str, Any] | None:
        users = []
        if callable(self.users_loader):
            for force_remote in (False, True):
                try:
                    users.extend(list(self.users_loader(force_remote=force_remote) or []))
                except Exception:
                    pass
                if _find_user_in_list(users, identifier):
                    break
        auth = AuthService(self.config.all(), sheet_users=users)
        return auth.find_user(identifier)


def _local_auth_users(config) -> list[dict[str, Any]]:
    auth = config.config.setdefault("auth", {})
    local_auth = config._local_config.setdefault("auth", {})
    users = local_auth.get("users")
    if not isinstance(users, list):
        users = deepcopy(auth.get("users") or [])
        local_auth["users"] = users
    auth["users"] = users
    return users


def _find_user_in_list(users: list[dict[str, Any]], identifier: str) -> dict[str, Any] | None:
    for user in users:
        if isinstance(user, dict) and AuthService.user_matches_identifier(user, identifier):
            return user
    return None
