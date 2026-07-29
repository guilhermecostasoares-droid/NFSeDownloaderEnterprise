from __future__ import annotations

import json
from datetime import date, datetime
from typing import Any


class EnterpriseGovernanceError(RuntimeError):
    pass


class EnterpriseGovernanceService:
    """Enterprise governance: permissions, branch parameters, audit search and release checklist."""

    DEFAULT_RELEASE_ITEMS = (
        ("schema", "Schema e migrations aplicadas", "Tecnologia", "Critica"),
        ("tests", "Suite automatizada executada sem falhas", "Qualidade", "Critica"),
        ("backup", "Backup/exportacao operacional validado antes do release", "Continuidade", "Alta"),
        ("permissions", "Perfis e permissoes revisados por filial", "Acesso", "Alta"),
        ("audit", "Auditoria pesquisavel e ativa para entidades criticas", "Auditoria", "Media"),
        ("rollback", "Plano de rollback documentado", "Continuidade", "Media"),
    )

    ACTIONS = {"visualizar", "criar", "editar", "aprovar", "emitir", "cancelar", "exportar", "administrar"}

    def __init__(self, repository, audit_service=None):
        self.repository = repository
        self.audit_service = audit_service

    def evaluate_permission(
        self,
        user_id: str,
        module: str,
        action: str,
        *,
        company_id: str = "",
        branch_id: str = "",
    ) -> dict[str, Any]:
        user_id = self._clean(user_id)
        module = self._clean(module).casefold()
        action = self._clean(action).casefold()
        if not user_id or not module or not action:
            raise EnterpriseGovernanceError("Informe usuario, modulo e acao.")
        if action not in self.ACTIONS:
            raise EnterpriseGovernanceError("Acao de permissao desconhecida.")
        access = self._access_for_user(user_id, company_id=company_id, branch_id=branch_id)
        if not access:
            return {"allowed": False, "reason": "Usuario sem acesso ativo para a filial.", "access": None}
        permissions = self._permissions(access.get("permissions_payload"))
        profile = self._clean(access.get("access_profile") or access.get("role")).casefold()
        if profile in {"administrador", "admin", "erp completo"}:
            return {"allowed": True, "reason": "Perfil administrativo.", "access": access}
        module_rule = permissions.get(module)
        allowed = self._allows(module_rule, action)
        return {
            "allowed": allowed,
            "reason": "Permissao concedida." if allowed else "Acao nao permitida pelo perfil.",
            "access": access,
        }

    def upsert_branch_parameter(self, values: dict[str, Any]) -> int:
        normalized = self._normalize_parameter(values)
        if not normalized["parameter_key"]:
            raise EnterpriseGovernanceError("Informe a chave do parametro.")
        existing = self.repository.find_by_field(
            "erp_branch_parameters",
            "parameter_key",
            normalized["parameter_key"],
        )
        if existing:
            self.repository.update("erp_branch_parameters", int(existing["id"]), {**existing, **normalized})
            return int(existing["id"])
        return self.repository.create("erp_branch_parameters", normalized)

    def list_branch_parameters(self, group: str = "") -> list[dict[str, Any]]:
        filters = {"parameter_group": group} if self._clean(group) else {}
        return self.repository.list_records("erp_branch_parameters", filters=filters, limit=1000)

    def search_audit(self, filters: dict[str, Any] | None = None, *, limit: int = 500) -> list[dict[str, Any]]:
        data = filters or {}
        where = ["company_id = ?", "branch_id = ?"]
        params: list[Any] = [*self.repository.scope_values()]
        for field in ("user_id", "action", "entity_type", "entity_id", "source"):
            value = self._clean(data.get(field))
            if value:
                where.append(f"{field} = ?")
                params.append(value)
        date_from = self._clean(data.get("date_from"))
        date_to = self._clean(data.get("date_to"))
        if date_from:
            where.append("occurred_at >= ?")
            params.append(date_from)
        if date_to:
            where.append("occurred_at <= ?")
            params.append(date_to)
        term = self._clean(data.get("term"))
        if term:
            like = f"%{term}%"
            where.append(
                "(user_name LIKE ? OR before_payload LIKE ? OR after_payload LIKE ? OR metadata LIKE ?)"
            )
            params.extend([like, like, like, like])
        params.append(int(limit))
        rows = self.repository.query(
            f"""
            SELECT *
            FROM operational_audit_log
            WHERE {" AND ".join(where)}
            ORDER BY occurred_at DESC, id DESC
            LIMIT ?
            """,
            tuple(params),
        )
        return [dict(row) for row in rows]

    def seed_release_checklist(self, release_code: str = "") -> dict[str, Any]:
        code = self._clean(release_code) or f"REL-{date.today().isoformat()}"
        created = 0
        kept = 0
        for item_key, requirement, category, severity in self.DEFAULT_RELEASE_ITEMS:
            existing = self._release_item(code, item_key)
            values = {
                "release_code": code,
                "item_key": item_key,
                "category": category,
                "requirement": requirement,
                "status": "Pendente",
                "severity": severity,
                "owner": "",
                "due_at": "",
                "evidence": "",
                "resolved_at": "",
                "notes": "",
            }
            if existing:
                kept += 1
                continue
            self.repository.create("erp_release_checklist_items", values)
            created += 1
        return {"release_code": code, "created": created, "kept": kept}

    def resolve_release_item(self, item_id: int, *, evidence: str = "", notes: str = "") -> None:
        item = self.repository.find_by_id("erp_release_checklist_items", int(item_id))
        if not item:
            raise EnterpriseGovernanceError("Item de release nao encontrado.")
        self.repository.update(
            "erp_release_checklist_items",
            int(item_id),
            {
                **item,
                "status": "Concluido",
                "evidence": self._clean(evidence) or item.get("evidence") or "",
                "resolved_at": datetime.now().isoformat(timespec="seconds"),
                "notes": self._clean(notes) or item.get("notes") or "",
            },
        )

    def release_readiness(self, release_code: str = "") -> dict[str, Any]:
        filters = {"release_code": self._clean(release_code)} if self._clean(release_code) else {}
        rows = self.repository.list_records("erp_release_checklist_items", filters=filters, limit=1000)
        blockers = [
            row
            for row in rows
            if row.get("status") != "Concluido" and row.get("severity") in {"Critica", "Alta"}
        ]
        return {
            "release_code": self._clean(release_code),
            "total": len(rows),
            "completed": sum(1 for row in rows if row.get("status") == "Concluido"),
            "blocked": len(blockers),
            "ready": bool(rows) and not blockers,
            "blockers": blockers,
        }

    def _access_for_user(self, user_id: str, *, company_id: str = "", branch_id: str = "") -> dict[str, Any] | None:
        company_id = self._clean(company_id) or self.repository.company_id
        branch_id = self._clean(branch_id) or self.repository.branch_id
        rows = self.repository.query(
            """
            SELECT *
            FROM expedire_user_branch_access
            WHERE user_id = ?
              AND company_id = ?
              AND branch_id = ?
              AND active = 1
            ORDER BY id DESC
            LIMIT 1
            """,
            (user_id, company_id, branch_id),
        )
        return dict(rows[0]) if rows else None

    def _release_item(self, release_code: str, item_key: str) -> dict[str, Any] | None:
        rows = self.repository.query(
            """
            SELECT *
            FROM erp_release_checklist_items
            WHERE company_id = ?
              AND branch_id = ?
              AND release_code = ?
              AND item_key = ?
            LIMIT 1
            """,
            (*self.repository.scope_values(), release_code, item_key),
        )
        return dict(rows[0]) if rows else None

    def _normalize_parameter(self, values: dict[str, Any]) -> dict[str, Any]:
        source = values or {}
        return {
            "parameter_key": self._clean(source.get("parameter_key")).casefold(),
            "parameter_group": self._clean(source.get("parameter_group") or "geral"),
            "parameter_value": self._clean(source.get("parameter_value")),
            "value_type": self._clean(source.get("value_type") or "text"),
            "description": self._clean(source.get("description")),
            "active": self._int_bool(source.get("active", 1)),
        }

    @staticmethod
    def _permissions(raw: Any) -> dict[str, Any]:
        text = str(raw or "").strip()
        if not text:
            return {}
        try:
            loaded = json.loads(text)
        except json.JSONDecodeError:
            return {}
        return loaded if isinstance(loaded, dict) else {}

    @staticmethod
    def _allows(rule: Any, action: str) -> bool:
        if rule is True:
            return True
        if isinstance(rule, dict):
            value = rule.get(action) or rule.get("*")
            return bool(value)
        if isinstance(rule, list):
            return action in {str(item).casefold() for item in rule}
        return False

    @staticmethod
    def _clean(value: Any) -> str:
        return str(value or "").strip()

    @staticmethod
    def _int_bool(value: Any) -> int:
        if isinstance(value, bool):
            return 1 if value else 0
        return 1 if str(value or "").strip().casefold() in {"1", "true", "sim", "yes", "ativo"} else 0
