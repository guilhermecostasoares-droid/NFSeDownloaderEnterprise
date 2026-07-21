from __future__ import annotations

import hashlib
import hmac
from typing import Any


class AuthService:
    DEFAULT_USER = {
        "username": "admin",
        "password": "admin",
        "name": "Administrador",
        "role": "Administrador",
    }

    def __init__(
        self,
        config: dict[str, Any] | None = None,
        *,
        sheet_users: list[dict[str, Any]] | None = None,
    ):
        self.config = config or {}
        self.sheet_users = list(sheet_users or [])

    def authenticate(self, username: str, password: str) -> dict[str, Any] | None:
        username_norm = str(username or "").strip().casefold()
        password = str(password or "")
        if not username_norm or not password:
            return None

        for user in self._users():
            if not self.user_matches_identifier(user, username_norm):
                continue
            if not self._password_matches(user, password):
                continue
            return self.public_user(user)
        return None

    def find_user(self, identifier: str) -> dict[str, Any] | None:
        identifier_norm = str(identifier or "").strip().casefold()
        if not identifier_norm:
            return None
        for user in self._users():
            if self.user_matches_identifier(user, identifier_norm):
                return user
        return None

    def _users(self) -> list[dict[str, Any]]:
        sheet_users = [user for user in self.sheet_users if isinstance(user, dict)]
        auth = self.config.get("auth") if isinstance(self.config, dict) else None
        users = auth.get("users") if isinstance(auth, dict) else None
        configured_users = [user for user in (users or []) if isinstance(user, dict)]
        if sheet_users:
            return sheet_users + configured_users
        if isinstance(users, list) and users:
            return configured_users
        return [dict(self.DEFAULT_USER)]

    @staticmethod
    def _username_for(user: dict[str, Any]) -> str:
        configured = str(user.get("username") or user.get("usuario") or "").strip()
        if configured:
            return configured
        name = str(user.get("Nome") or user.get("name") or user.get("nome") or "").strip()
        if name:
            return name.split()[0]
        return str(
            user.get("Usuario")
            or user.get("Usuário")
            or user.get("UsuÃ¡rio")
            or user.get("username")
            or user.get("usuario")
            or ""
        ).strip()

    @classmethod
    def _username_aliases(cls, user: dict[str, Any]) -> set[str]:
        values = {
            cls._username_for(user),
            str(user.get("Usuario") or user.get("Usuário") or user.get("UsuÃ¡rio") or "").strip(),
            str(user.get("username") or user.get("usuario") or "").strip(),
            str(user.get("Email") or user.get("email") or "").strip(),
            str(user.get("CPF") or user.get("cpf") or "").strip(),
        }
        return {value.casefold() for value in values if value}

    @classmethod
    def user_matches_identifier(cls, user: dict[str, Any], identifier: str) -> bool:
        return str(identifier or "").strip().casefold() in cls._username_aliases(user)

    @classmethod
    def public_user(cls, user: dict[str, Any]) -> dict[str, Any]:
        configured_username = cls._username_for(user)
        name = str(
            user.get("Nome")
            or user.get("name")
            or user.get("nome")
            or configured_username
        ).strip()
        role = str(
            user.get("Função")
            or user.get("FunÃ§Ã£o")
            or user.get("Funcao")
            or user.get("role")
            or user.get("funcao")
            or ""
        ).strip()
        email = str(user.get("Email") or user.get("email") or "").strip()
        cpf = str(user.get("CPF") or user.get("cpf") or "").strip()
        first_access = cls.requires_password_setup(user)
        return {
            "id": configured_username,
            "username": configured_username,
            "name": name,
            "role": role,
            "email": email,
            "CPF": cpf,
            "first_access": first_access,
            "require_password_change": first_access,
        }

    @staticmethod
    def hash_password(password: str) -> str:
        return hashlib.sha256(str(password or "").encode("utf-8")).hexdigest()

    @staticmethod
    def requires_password_setup(user: dict[str, Any]) -> bool:
        for key in (
            "first_access",
            "primeiro_acesso",
            "Primeiro acesso",
            "require_password_change",
        ):
            value = user.get(key)
            if isinstance(value, bool) and value:
                return True
            if str(value or "").strip().casefold() in {"1", "true", "sim", "yes", "s"}:
                return True
        has_password = any(
            str(user.get(key) or "").strip()
            for key in ("password_hash", "Senha", "password", "senha")
        )
        return not has_password

    @staticmethod
    def _password_matches(user: dict[str, Any], password: str) -> bool:
        password_hash = str(user.get("password_hash") or "").strip().lower()
        if password_hash:
            digest = AuthService.hash_password(password)
            return hmac.compare_digest(digest, password_hash)
        configured = str(
            user.get("Senha")
            or user.get("password")
            or user.get("senha")
            or ""
        )
        return hmac.compare_digest(configured, password)
