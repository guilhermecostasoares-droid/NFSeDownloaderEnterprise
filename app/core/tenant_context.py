from __future__ import annotations

from dataclasses import dataclass
from typing import Any

DEFAULT_COMPANY_ID = "tsgjml"
DEFAULT_BRANCH_ID = "tsgjml-matriz"


@dataclass(frozen=True)
class TenantContext:
    """Escopo empresarial ativo para operacoes do Expedire."""

    company_id: str = DEFAULT_COMPANY_ID
    branch_id: str = DEFAULT_BRANCH_ID
    user_id: str = ""
    user_name: str = ""

    @classmethod
    def from_config(cls, config: dict[str, Any] | None) -> TenantContext:
        source = config or {}
        tenant = source.get("tenant") if isinstance(source.get("tenant"), dict) else {}
        current_user = (
            source.get("current_user")
            if isinstance(source.get("current_user"), dict)
            else {}
        )
        return cls(
            company_id=_clean_id(
                tenant.get("company_id") or current_user.get("company_id"),
                DEFAULT_COMPANY_ID,
            ),
            branch_id=_clean_id(
                tenant.get("branch_id") or current_user.get("branch_id"),
                DEFAULT_BRANCH_ID,
            ),
            user_id=_first_text(
                current_user,
                ("id", "user_id", "email", "username", "usuario", "name"),
            ),
            user_name=_first_text(
                current_user,
                ("name", "nome", "display_name", "username", "usuario", "email", "id"),
            ),
        )

    def as_dict(self) -> dict[str, str]:
        return {
            "company_id": self.company_id,
            "branch_id": self.branch_id,
            "user_id": self.user_id,
            "user_name": self.user_name,
        }


def _clean_id(value: Any, fallback: str) -> str:
    text = str(value or "").strip()
    return text or fallback


def _first_text(source: dict[str, Any], keys: tuple[str, ...]) -> str:
    for key in keys:
        text = str(source.get(key) or "").strip()
        if text:
            return text
    return ""
