from __future__ import annotations

import getpass
import json
import os
from dataclasses import asdict, is_dataclass
from datetime import datetime
from typing import Any

from app.core.tenant_context import DEFAULT_BRANCH_ID, DEFAULT_COMPANY_ID, TenantContext


class AuditService:
    """Registro central de auditoria operacional."""

    def __init__(
        self,
        db,
        config: dict[str, Any] | None = None,
        *,
        tenant_context: TenantContext | None = None,
    ):
        self.db = db
        self.config = config or {}
        self.tenant_context = tenant_context or TenantContext.from_config(self.config)

    def log(
        self,
        *,
        action: str,
        entity_type: str,
        entity_id: str = "",
        before: Any = None,
        after: Any = None,
        source: str = "",
        metadata: Any = None,
        user: dict[str, Any] | None = None,
    ) -> None:
        if not action or not entity_type:
            return
        resolved_user = self._resolve_user(user)
        self.db.execute(
            """
            INSERT INTO operational_audit_log
            (
                occurred_at,
                user_id,
                user_name,
                action,
                company_id,
                branch_id,
                entity_type,
                entity_id,
                source,
                before_payload,
                after_payload,
                metadata
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                datetime.now().isoformat(timespec="seconds"),
                resolved_user["id"],
                resolved_user["name"],
                str(action),
                self.tenant_context.company_id or DEFAULT_COMPANY_ID,
                self.tenant_context.branch_id or DEFAULT_BRANCH_ID,
                str(entity_type),
                str(entity_id or ""),
                str(source or ""),
                self._serialize(before),
                self._serialize(after),
                self._serialize(metadata),
            ),
        )

    def recent(self, limit: int = 100) -> list[dict[str, Any]]:
        rows = self.db.query(
            """
            SELECT *
            FROM operational_audit_log
            ORDER BY id DESC
            LIMIT ?
            """,
            (int(limit),),
        )
        return [dict(row) for row in rows]

    def _resolve_user(self, user: dict[str, Any] | None = None) -> dict[str, str]:
        candidates = [
            user,
            self.config.get("current_user") if isinstance(self.config, dict) else None,
            self.config.get("usuario") if isinstance(self.config, dict) else None,
            self.config.get("user") if isinstance(self.config, dict) else None,
        ]
        login = self.config.get("login") if isinstance(self.config, dict) else None
        if isinstance(login, dict):
            candidates.append(login)

        for candidate in candidates:
            if not isinstance(candidate, dict):
                continue
            user_id = self._first_text(
                candidate,
                ("id", "user_id", "email", "username", "usuario", "nome", "name"),
            )
            user_name = self._first_text(
                candidate,
                ("name", "nome", "display_name", "username", "usuario", "email", "id"),
            )
            if user_id or user_name:
                return {"id": user_id or user_name, "name": user_name or user_id}

        fallback = (
            os.environ.get("USERNAME")
            or os.environ.get("USER")
            or getpass.getuser()
            or "Operacao"
        )
        return {"id": str(fallback), "name": str(fallback)}

    @staticmethod
    def _first_text(source: dict[str, Any], keys: tuple[str, ...]) -> str:
        for key in keys:
            value = source.get(key)
            text = str(value or "").strip()
            if text:
                return text
        return ""

    @staticmethod
    def _serialize(value: Any) -> str:
        if value in (None, ""):
            return ""
        try:
            if is_dataclass(value):
                value = asdict(value)
            if hasattr(value, "keys"):
                value = dict(value)
            return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
        except TypeError:
            return json.dumps(str(value), ensure_ascii=False)
