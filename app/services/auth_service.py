from __future__ import annotations

import hashlib
import hmac
from typing import Any

from app.core.tenant_context import DEFAULT_BRANCH_ID, DEFAULT_COMPANY_ID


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
        branch_accesses: list[dict[str, Any]] | None = None,
    ):
        self.config = config or {}
        self.sheet_users = list(sheet_users or [])
        self.branch_accesses = [row for row in (branch_accesses or []) if isinstance(row, dict)]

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
            return self.public_user(user, branch_accesses=self._accesses_for_user(user))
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
            or user.get("Usuário")
            or user.get("username")
            or user.get("usuario")
            or ""
        ).strip()

    @classmethod
    def _username_aliases(cls, user: dict[str, Any]) -> set[str]:
        values = {
            cls._username_for(user),
            str(user.get("Usuario") or user.get("Usuário") or user.get("Usuário") or "").strip(),
            str(user.get("username") or user.get("usuario") or "").strip(),
            str(user.get("Email") or user.get("email") or "").strip(),
            str(user.get("CPF") or user.get("cpf") or "").strip(),
        }
        return {value.casefold() for value in values if value}

    @classmethod
    def user_matches_identifier(cls, user: dict[str, Any], identifier: str) -> bool:
        return str(identifier or "").strip().casefold() in cls._username_aliases(user)

    @classmethod
    def public_user(
        cls,
        user: dict[str, Any],
        *,
        branch_accesses: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        configured_username = cls._username_for(user)
        name = str(
            user.get("Nome")
            or user.get("name")
            or user.get("nome")
            or configured_username
        ).strip()
        role = str(
            user.get("Função")
            or user.get("Função")
            or user.get("Funcao")
            or user.get("role")
            or user.get("funcao")
            or ""
        ).strip()
        email = str(user.get("Email") or user.get("email") or "").strip()
        cpf = str(user.get("CPF") or user.get("cpf") or "").strip()
        active_accesses = [row for row in (branch_accesses or []) if cls._int_bool(row.get("active", 1))]
        company_id = cls._first_access_value(active_accesses, "company_id") or cls._first_text(
            user,
            ("company_id", "empresa_id", "EmpresaId", "Empresa ID", "EmpresaPadrao"),
        ) or DEFAULT_COMPANY_ID
        branch_id = cls._first_access_value(active_accesses, "branch_id") or cls._first_text(
            user,
            ("branch_id", "filial_id", "FilialId", "Filial ID", "FilialPadrao"),
        ) or DEFAULT_BRANCH_ID
        function_name = cls._first_text(
            user,
            ("function_name", "funcao", "Funcao", "Função", "FunÃ§Ã£o"),
        )
        department = cls._first_text(
            user,
            ("department", "departamento", "Departamento", "Setor"),
        )
        access_profile = cls._first_text(
            user,
            ("access_profile", "perfil_acesso", "Perfil de Acesso", "Perfil"),
        )
        access_companies = cls._unique_scope_values(
            cls._access_values(active_accesses, "company_id")
            + cls._split_scope_values(
            user.get("companies_access")
            or user.get("Empresas de Acesso")
            or user.get("EmpresasAcesso")
            or user.get("empresas")
            )
        )
        access_branches = cls._unique_scope_values(
            cls._access_values(active_accesses, "branch_id")
            + cls._split_scope_values(
            user.get("branches_access")
            or user.get("Filiais de Acesso")
            or user.get("FiliaisAcesso")
            or user.get("filiais")
            )
        )
        if not access_companies:
            access_companies = [company_id]
        if not access_branches:
            access_branches = [branch_id]
        first_access = cls.requires_password_setup(user)
        return {
            "id": configured_username,
            "username": configured_username,
            "name": name,
            "role": role,
            "function_name": function_name or role,
            "department": department,
            "access_profile": access_profile,
            "email": email,
            "CPF": cpf,
            "company_id": company_id,
            "branch_id": branch_id,
            "companies_access": access_companies,
            "branches_access": access_branches,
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

    @staticmethod
    def _first_text(source: dict[str, Any], keys: tuple[str, ...]) -> str:
        for key in keys:
            value = source.get(key)
            text = str(value or "").strip()
            if text:
                return text
        return ""

    @staticmethod
    def _split_scope_values(value: Any) -> list[str]:
        if isinstance(value, (list, tuple, set)):
            return [str(item).strip() for item in value if str(item or "").strip()]
        text = str(value or "").strip()
        if not text:
            return []
        for separator in (";", "|", "\n"):
            text = text.replace(separator, ",")
        return [item.strip() for item in text.split(",") if item.strip()]

    def _accesses_for_user(self, user: dict[str, Any]) -> list[dict[str, Any]]:
        aliases = self._username_aliases(user)
        name = str(user.get("Nome") or user.get("name") or user.get("nome") or "").strip().casefold()
        return [
            row
            for row in self.branch_accesses
            if str(row.get("user_id") or "").strip().casefold() in aliases
            or str(row.get("user_name") or "").strip().casefold() in aliases
            or (name and str(row.get("user_name") or "").strip().casefold() == name)
        ]

    @staticmethod
    def _access_values(accesses: list[dict[str, Any]], field: str) -> list[str]:
        return [str(row.get(field) or "").strip() for row in accesses if str(row.get(field) or "").strip()]

    @classmethod
    def _first_access_value(cls, accesses: list[dict[str, Any]], field: str) -> str:
        values = cls._access_values(accesses, field)
        return values[0] if values else ""

    @staticmethod
    def _unique_scope_values(values: list[str]) -> list[str]:
        unique = []
        seen = set()
        for value in values:
            text = str(value or "").strip()
            key = text.casefold()
            if text and key not in seen:
                unique.append(text)
                seen.add(key)
        return unique

    @staticmethod
    def _int_bool(value: Any) -> bool:
        if isinstance(value, bool):
            return value
        return str(value if value is not None else "1").strip().casefold() in {
            "1",
            "true",
            "sim",
            "yes",
            "ativo",
        }
