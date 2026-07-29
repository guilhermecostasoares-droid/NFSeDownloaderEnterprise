from __future__ import annotations

from datetime import date
from typing import Any

from app.core.company_identity import (
    cnpj_branch_order,
    cnpj_prefix_fallback,
    cnpj_root,
    generate_branch_id,
    generate_company_id,
)
from app.services.auth_service import AuthService


class ErpFoundationService:
    """Business rules for the first ERP foundation slice."""

    COMPANY_FIELDS = (
        "name",
        "legal_name",
        "trade_name",
        "nickname",
        "document",
        "document_root",
        "document_prefix",
        "state_registration",
        "municipal_registration",
        "tax_regime",
        "email",
        "phone",
        "address_street",
        "address_number",
        "address_complement",
        "address_district",
        "address_city",
        "address_state",
        "address_zip",
        "address_country",
        "municipality_code",
        "responsible_name",
        "responsible_email",
        "active",
        "notes",
    )
    BRANCH_FIELDS = (
        "company_id",
        "name",
        "code",
        "legal_name",
        "trade_name",
        "nickname",
        "document",
        "document_root",
        "document_prefix",
        "branch_order",
        "state_registration",
        "municipal_registration",
        "municipality_code",
        "address_street",
        "address_number",
        "address_complement",
        "address_district",
        "address_city",
        "address_state",
        "address_zip",
        "address_country",
        "email",
        "phone",
        "responsible_name",
        "responsible_email",
        "fiscal_environment",
        "timezone",
        "sap_terminal",
        "sap_node",
        "active",
        "config_payload",
        "notes",
    )
    USER_ACCESS_FIELDS = (
        "user_id",
        "user_name",
        "company_id",
        "branch_id",
        "role",
        "function_name",
        "department",
        "access_profile",
        "permissions_payload",
        "starts_at",
        "ends_at",
        "active",
    )

    PARTY_TYPES = {"Fornecedor", "Terceiro", "Transportadora", "Cliente", "Pagador", "Parceiro", "Outros"}
    CONTRACT_TYPES = {"Cliente", "Fornecedor", "Terceiro", "Transportadora"}
    CONTRACT_STATUSES = {"Ativo", "Pendente", "Vencido", "Encerrado", "Cancelado"}
    DRIVER_STATUSES = {"Ativo", "Bloqueado", "Inativo"}
    VEHICLE_STATUSES = {"Ativo", "Manutencao", "Bloqueado", "Inativo"}
    OWNERSHIPS = {"Proprio", "Terceiro", "Agregado"}
    MAINTENANCE_TYPES = {"Preventiva", "Corretiva", "Preditiva", "Inspecao"}
    MAINTENANCE_STATUSES = {"Aberta", "Em andamento", "Concluida", "Cancelada"}
    PAYABLE_STATUSES = {"Aberto", "Aprovado", "Pago", "Cancelado"}
    RECEIVABLE_STATUSES = {"Aberto", "Faturado", "Recebido", "Cancelado"}
    ACCOUNT_TYPES = {"Receita", "Despesa", "Ativo", "Passivo", "Resultado"}
    EMPLOYEE_STATUSES = {"Ativo", "Afastado", "Ferias", "Inativo"}
    EMPLOYMENT_TYPES = {"CLT", "PJ", "Terceiro", "Temporario", "Estagiario", "Outros"}
    OPPORTUNITY_STAGES = {"Prospeccao", "Qualificacao", "Proposta", "Negociacao", "Ganho", "Perdido"}
    TRANSPORT_DOC_TYPES = {"CT-e", "MDF-e", "CIOT", "NF-e", "NFS-e"}
    TRANSPORT_DOC_STATUSES = {
        "Rascunho",
        "Validado",
        "Preparado",
        "Emitido",
        "Rejeitado",
        "Cancelado",
        "Encerrado",
    }
    TRIP_STATUSES = {
        "Planejada",
        "Programada",
        "Chegada",
        "Em operacao",
        "Liberada",
        "Em transito",
        "Concluida",
        "Cancelada",
    }

    def __init__(self, repository):
        self.repository = repository

    def list_companies(self) -> list[dict[str, Any]]:
        return [
            dict(row)
            for row in self.repository.query(
                "SELECT * FROM expedire_companies ORDER BY name COLLATE NOCASE"
            )
        ]

    def list_branches(self, company_id: str = "") -> list[dict[str, Any]]:
        if company_id:
            rows = self.repository.query(
                """
                SELECT *
                FROM expedire_branches
                WHERE company_id = ?
                ORDER BY name COLLATE NOCASE
                """,
                (company_id,),
            )
        else:
            rows = self.repository.query(
                "SELECT * FROM expedire_branches ORDER BY company_id, name COLLATE NOCASE"
            )
        return [dict(row) for row in rows]

    def create_company(self, values: dict[str, Any]) -> str:
        company_id = generate_company_id()
        normalized = self._normalize_company(values)
        if not normalized["name"]:
            raise ValueError("Informe o nome da empresa.")
        document = normalized["document"]
        existing = self._find_company_by_document(document)
        if existing:
            raise ValueError("Ja existe empresa com raiz de CNPJ compativel.")
        now = date.today().isoformat()
        columns = ("company_id", *self.COMPANY_FIELDS, "created_at", "updated_at")
        placeholders = ", ".join("?" for _ in columns)
        self.repository.execute(
            f"""
            INSERT INTO expedire_companies({", ".join(columns)})
            VALUES ({placeholders})
            """,
            (company_id, *(normalized.get(field) for field in self.COMPANY_FIELDS), now, now),
        )
        return company_id

    def update_company(self, company_id: str, values: dict[str, Any]) -> None:
        company_id = self._clean(company_id)
        before = self._find_company(company_id)
        if before is None:
            raise ValueError("Empresa nao encontrada.")
        normalized = self._normalize_company({**before, **(values or {})})
        if not normalized["name"]:
            raise ValueError("Informe o nome da empresa.")
        existing = self._find_company_by_document(normalized["document"])
        if existing and self._clean(existing.get("company_id")) != company_id:
            raise ValueError("Ja existe empresa com raiz de CNPJ compativel.")
        now = date.today().isoformat()
        assignments = ", ".join(f"{field} = ?" for field in self.COMPANY_FIELDS)
        self.repository.execute(
            f"""
            UPDATE expedire_companies
            SET {assignments},
                updated_at = ?
            WHERE company_id = ?
            """,
            (*(normalized.get(field) for field in self.COMPANY_FIELDS), now, company_id),
        )

    def delete_company(self, company_id: str) -> None:
        company_id = self._clean(company_id)
        if self._find_company(company_id) is None:
            raise ValueError("Empresa nao encontrada.")
        branches = self.repository.query(
            "SELECT branch_id FROM expedire_branches WHERE company_id = ? LIMIT 1",
            (company_id,),
        )
        if branches:
            raise ValueError("Exclua ou transfira as filiais desta empresa antes de excluir a empresa.")
        accesses = self.repository.query(
            "SELECT id FROM expedire_user_branch_access WHERE company_id = ? LIMIT 1",
            (company_id,),
        )
        if accesses:
            raise ValueError("Exclua os acessos desta empresa antes de excluir a empresa.")
        self.repository.execute(
            "DELETE FROM expedire_companies WHERE company_id = ?",
            (company_id,),
        )

    def create_branch(self, values: dict[str, Any]) -> str:
        branch_id = generate_branch_id()
        normalized = self._normalize_branch(values)
        name = normalized["name"]
        document = normalized["document"]
        matched_company = self._find_company_by_document(document)
        company_id = self._clean((matched_company or {}).get("company_id")) or self._clean(
            normalized.get("company_id")
        )
        normalized["company_id"] = company_id
        if not company_id:
            raise ValueError("Informe uma empresa ou um CNPJ de filial compativel com uma matriz cadastrada.")
        if not name:
            raise ValueError("Informe o nome da filial.")
        existing = []
        if document:
            existing = self.repository.query(
                "SELECT branch_id FROM expedire_branches WHERE document = ? LIMIT 1",
                (document,),
            )
        if existing:
            raise ValueError("Ja existe filial com este CNPJ.")
        now = date.today().isoformat()
        columns = ("branch_id", *self.BRANCH_FIELDS, "created_at", "updated_at")
        placeholders = ", ".join("?" for _ in columns)
        self.repository.execute(
            f"""
            INSERT INTO expedire_branches({", ".join(columns)})
            VALUES ({placeholders})
            """,
            (branch_id, *(normalized.get(field) for field in self.BRANCH_FIELDS), now, now),
        )
        return branch_id

    def update_branch(self, branch_id: str, values: dict[str, Any]) -> None:
        branch_id = self._clean(branch_id)
        before = self._find_branch(branch_id)
        if before is None:
            raise ValueError("Filial nao encontrada.")
        normalized = self._normalize_branch({**before, **(values or {})})
        name = normalized["name"]
        document = normalized["document"]
        matched_company = self._find_company_by_document(document)
        company_id = self._clean((matched_company or {}).get("company_id")) or self._clean(
            normalized.get("company_id")
        )
        normalized["company_id"] = company_id
        if not company_id:
            raise ValueError("Informe uma empresa ou um CNPJ de filial compativel com uma matriz cadastrada.")
        if not name:
            raise ValueError("Informe o nome da filial.")
        if document:
            existing = self.repository.query(
                """
                SELECT branch_id
                FROM expedire_branches
                WHERE document = ?
                  AND branch_id <> ?
                LIMIT 1
                """,
                (document, branch_id),
            )
            if existing:
                raise ValueError("Ja existe filial com este CNPJ.")
        now = date.today().isoformat()
        assignments = ", ".join(f"{field} = ?" for field in self.BRANCH_FIELDS)
        self.repository.execute(
            f"""
            UPDATE expedire_branches
            SET {assignments},
                updated_at = ?
            WHERE branch_id = ?
            """,
            (*(normalized.get(field) for field in self.BRANCH_FIELDS), now, branch_id),
        )

    def delete_branch(self, branch_id: str) -> None:
        branch_id = self._clean(branch_id)
        if self._find_branch(branch_id) is None:
            raise ValueError("Filial nao encontrada.")
        accesses = self.repository.query(
            "SELECT id FROM expedire_user_branch_access WHERE branch_id = ? LIMIT 1",
            (branch_id,),
        )
        if accesses:
            raise ValueError("Exclua os acessos desta filial antes de excluir a filial.")
        self.repository.execute(
            "DELETE FROM expedire_branches WHERE branch_id = ?",
            (branch_id,),
        )

    def list_user_access(self, user_id: str = "") -> list[dict[str, Any]]:
        if user_id:
            rows = self.repository.query(
                """
                SELECT access.*, company.name AS company_name, branch.name AS branch_name
                FROM expedire_user_branch_access access
                LEFT JOIN expedire_companies company ON company.company_id = access.company_id
                LEFT JOIN expedire_branches branch ON branch.branch_id = access.branch_id
                WHERE access.user_id = ?
                ORDER BY access.active DESC, company.name, branch.name
                """,
                (self._clean(user_id),),
            )
        else:
            rows = self.repository.query(
                """
                SELECT access.*, company.name AS company_name, branch.name AS branch_name
                FROM expedire_user_branch_access access
                LEFT JOIN expedire_companies company ON company.company_id = access.company_id
                LEFT JOIN expedire_branches branch ON branch.branch_id = access.branch_id
                ORDER BY access.user_id, access.active DESC, company.name, branch.name
                """
            )
        return [dict(row) for row in rows]

    def grant_user_branch_access(self, values: dict[str, Any]) -> int:
        normalized = self._normalize_user_access(values)
        if not normalized["user_id"]:
            raise ValueError("Informe o usuario.")
        if not normalized["company_id"] or not normalized["branch_id"]:
            raise ValueError("Informe empresa e filial.")
        now = date.today().isoformat()
        existing = self.repository.query(
            """
            SELECT id
            FROM expedire_user_branch_access
            WHERE user_id = ?
              AND company_id = ?
              AND branch_id = ?
            ORDER BY id
            LIMIT 1
            """,
            (normalized["user_id"], normalized["company_id"], normalized["branch_id"]),
        )
        if existing:
            fields = tuple(field for field in self.USER_ACCESS_FIELDS if field not in {"user_id", "company_id", "branch_id"})
            assignments = ", ".join(f"{field} = ?" for field in fields)
            self.repository.execute(
                f"""
                UPDATE expedire_user_branch_access
                SET {assignments},
                    updated_at = ?
                WHERE id = ?
                """,
                (*(normalized.get(field) for field in fields), now, int(existing[0]["id"])),
            )
            return int(existing[0]["id"])

        columns = (*self.USER_ACCESS_FIELDS, "created_at", "updated_at")
        placeholders = ", ".join("?" for _ in columns)
        cursor = self.repository.execute(
            f"""
            INSERT INTO expedire_user_branch_access({", ".join(columns)})
            VALUES ({placeholders})
            """,
            (*(normalized.get(field) for field in self.USER_ACCESS_FIELDS), now, now),
        )
        return int(getattr(cursor, "lastrowid", 0) or 0)

    def update_user_access(self, access_id: int, values: dict[str, Any]) -> None:
        access_id = int(access_id)
        before = self._find_user_access(access_id)
        if before is None:
            raise ValueError("Acesso nao encontrado.")
        normalized = self._normalize_user_access({**before, **(values or {})})
        if not normalized["user_id"]:
            raise ValueError("Informe o usuario.")
        if not normalized["company_id"] or not normalized["branch_id"]:
            raise ValueError("Informe empresa e filial.")
        duplicate = self.repository.query(
            """
            SELECT id
            FROM expedire_user_branch_access
            WHERE user_id = ?
              AND company_id = ?
              AND branch_id = ?
              AND id <> ?
            LIMIT 1
            """,
            (normalized["user_id"], normalized["company_id"], normalized["branch_id"], access_id),
        )
        if duplicate:
            raise ValueError("Ja existe acesso para este usuario, empresa e filial.")
        now = date.today().isoformat()
        assignments = ", ".join(f"{field} = ?" for field in self.USER_ACCESS_FIELDS)
        self.repository.execute(
            f"""
            UPDATE expedire_user_branch_access
            SET {assignments},
                updated_at = ?
            WHERE id = ?
            """,
            (*(normalized.get(field) for field in self.USER_ACCESS_FIELDS), now, access_id),
        )

    def delete_user_access(self, access_id: int) -> None:
        access_id = int(access_id)
        if self._find_user_access(access_id) is None:
            raise ValueError("Acesso nao encontrado.")
        self.repository.execute(
            "DELETE FROM expedire_user_branch_access WHERE id = ?",
            (access_id,),
        )

    def _find_company(self, company_id: str) -> dict[str, Any] | None:
        rows = self.repository.query(
            "SELECT * FROM expedire_companies WHERE company_id = ? LIMIT 1",
            (self._clean(company_id),),
        )
        return dict(rows[0]) if rows else None

    def _find_branch(self, branch_id: str) -> dict[str, Any] | None:
        rows = self.repository.query(
            "SELECT * FROM expedire_branches WHERE branch_id = ? LIMIT 1",
            (self._clean(branch_id),),
        )
        return dict(rows[0]) if rows else None

    def _find_user_access(self, access_id: int) -> dict[str, Any] | None:
        rows = self.repository.query(
            "SELECT * FROM expedire_user_branch_access WHERE id = ? LIMIT 1",
            (int(access_id),),
        )
        return dict(rows[0]) if rows else None

    def _normalize_company(self, values: dict[str, Any]) -> dict[str, Any]:
        source = values or {}
        name = self._clean(source.get("name") or source.get("trade_name") or source.get("legal_name"))
        legal_name = self._clean(source.get("legal_name") or source.get("razao_social") or name)
        trade_name = self._clean(source.get("trade_name") or source.get("nome_fantasia") or name)
        document = self._digits(source.get("document") or source.get("cnpj"))
        return {
            "name": name,
            "legal_name": legal_name,
            "trade_name": trade_name,
            "nickname": self._clean(source.get("nickname") or source.get("apelido")),
            "document": document,
            "document_root": cnpj_root(document),
            "document_prefix": cnpj_prefix_fallback(document),
            "state_registration": self._clean(source.get("state_registration") or source.get("inscricao_estadual")),
            "municipal_registration": self._clean(source.get("municipal_registration") or source.get("inscricao_municipal")),
            "tax_regime": self._clean(source.get("tax_regime") or source.get("regime_tributario")),
            "email": self._clean(source.get("email")),
            "phone": self._clean(source.get("phone") or source.get("telefone")),
            "address_street": self._clean(source.get("address_street") or source.get("endereco")),
            "address_number": self._clean(source.get("address_number") or source.get("numero")),
            "address_complement": self._clean(source.get("address_complement") or source.get("complemento")),
            "address_district": self._clean(source.get("address_district") or source.get("bairro")),
            "address_city": self._clean(source.get("address_city") or source.get("cidade")),
            "address_state": self._clean(source.get("address_state") or source.get("uf")).upper()[:2],
            "address_zip": self._digits(source.get("address_zip") or source.get("cep")),
            "address_country": self._clean(source.get("address_country") or "Brasil"),
            "municipality_code": self._digits(source.get("municipality_code") or source.get("codigo_municipio")),
            "responsible_name": self._clean(source.get("responsible_name") or source.get("responsavel")),
            "responsible_email": self._clean(source.get("responsible_email")),
            "active": self._int_bool(source.get("active", 1)),
            "notes": self._clean(source.get("notes") or source.get("observacoes")),
        }

    def _normalize_branch(self, values: dict[str, Any]) -> dict[str, Any]:
        source = values or {}
        document = self._digits(source.get("document") or source.get("cnpj"))
        company_defaults = {}
        company_id = self._clean(source.get("company_id"))
        if company_id:
            rows = self.repository.query(
                "SELECT * FROM expedire_companies WHERE company_id = ? LIMIT 1",
                (company_id,),
            )
            company_defaults = dict(rows[0]) if rows else {}
        name = self._clean(source.get("name") or source.get("trade_name") or source.get("legal_name"))
        legal_name = self._clean(source.get("legal_name") or source.get("razao_social") or name)
        trade_name = self._clean(source.get("trade_name") or source.get("nome_fantasia") or name)
        return {
            "company_id": company_id,
            "name": name,
            "code": self._clean(source.get("code") or source.get("codigo")).upper(),
            "legal_name": legal_name,
            "trade_name": trade_name,
            "nickname": self._clean(source.get("nickname") or source.get("apelido")),
            "document": document,
            "document_root": cnpj_root(document),
            "document_prefix": cnpj_prefix_fallback(document),
            "branch_order": cnpj_branch_order(document),
            "state_registration": self._clean(source.get("state_registration") or source.get("inscricao_estadual")),
            "municipal_registration": self._clean(source.get("municipal_registration") or source.get("inscricao_municipal")),
            "municipality_code": self._digits(source.get("municipality_code") or source.get("codigo_municipio")),
            "address_street": self._clean(source.get("address_street") or source.get("endereco") or company_defaults.get("address_street")),
            "address_number": self._clean(source.get("address_number") or source.get("numero") or company_defaults.get("address_number")),
            "address_complement": self._clean(source.get("address_complement") or source.get("complemento") or company_defaults.get("address_complement")),
            "address_district": self._clean(source.get("address_district") or source.get("bairro") or company_defaults.get("address_district")),
            "address_city": self._clean(source.get("address_city") or source.get("cidade") or company_defaults.get("address_city")),
            "address_state": self._clean(source.get("address_state") or source.get("uf") or company_defaults.get("address_state")).upper()[:2],
            "address_zip": self._digits(source.get("address_zip") or source.get("cep") or company_defaults.get("address_zip")),
            "address_country": self._clean(source.get("address_country") or company_defaults.get("address_country") or "Brasil"),
            "email": self._clean(source.get("email") or company_defaults.get("email")),
            "phone": self._clean(source.get("phone") or source.get("telefone") or company_defaults.get("phone")),
            "responsible_name": self._clean(source.get("responsible_name") or source.get("responsavel") or company_defaults.get("responsible_name")),
            "responsible_email": self._clean(source.get("responsible_email") or company_defaults.get("responsible_email")),
            "fiscal_environment": self._environment(source.get("fiscal_environment")),
            "timezone": self._clean(source.get("timezone") or "America/Sao_Paulo"),
            "sap_terminal": self._clean(source.get("sap_terminal")),
            "sap_node": self._clean(source.get("sap_node")),
            "active": self._int_bool(source.get("active", 1)),
            "config_payload": self._clean(source.get("config_payload")),
            "notes": self._clean(source.get("notes") or source.get("observacoes")),
        }

    def _normalize_user_access(self, values: dict[str, Any]) -> dict[str, Any]:
        source = values or {}
        return {
            "user_id": self._clean(source.get("user_id") or source.get("username") or source.get("usuario")),
            "user_name": self._clean(source.get("user_name") or source.get("name") or source.get("nome")),
            "company_id": self._clean(source.get("company_id")),
            "branch_id": self._clean(source.get("branch_id")),
            "role": self._clean(source.get("role") or source.get("perfil")),
            "function_name": self._clean(source.get("function_name") or source.get("funcao")),
            "department": self._clean(source.get("department") or source.get("departamento")),
            "access_profile": self._clean(source.get("access_profile") or source.get("perfil_acesso")),
            "permissions_payload": self._clean(source.get("permissions_payload") or source.get("permissoes")),
            "starts_at": self._clean(source.get("starts_at") or source.get("data_inicial")),
            "ends_at": self._clean(source.get("ends_at") or source.get("data_final")),
            "active": self._int_bool(source.get("active", 1)),
        }

    def _find_company_by_document(self, document: Any) -> dict[str, Any] | None:
        root = cnpj_root(document)
        prefix = cnpj_prefix_fallback(document)
        if root:
            rows = self.repository.query(
                """
                SELECT *
                FROM expedire_companies
                WHERE document_root = ?
                   OR substr(replace(replace(replace(document, '.', ''), '/', ''), '-', ''), 1, ?) = ?
                ORDER BY active DESC, name
                LIMIT 1
                """,
                (root, len(root), root),
            )
            if rows:
                return dict(rows[0])
        if prefix:
            rows = self.repository.query(
                """
                SELECT *
                FROM expedire_companies
                WHERE document_prefix = ?
                   OR substr(replace(replace(replace(document, '.', ''), '/', ''), '-', ''), 1, 5) = ?
                ORDER BY active DESC, name
                LIMIT 1
                """,
                (prefix, prefix),
            )
            if rows:
                return dict(rows[0])
        return None

    def list_records(
        self,
        kind: str,
        *,
        term: str = "",
        filters: dict[str, Any] | None = None,
        limit: int = 500,
    ) -> list[dict[str, Any]]:
        return self.repository.list_records(
            self._table_for(kind),
            term=term,
            filters=filters,
            limit=limit,
        )

    def sync_employees_from_users(self, users: list[dict[str, Any]] | None) -> dict[str, int]:
        created_employees = 0
        updated_employees = 0
        linked_users = 0
        for source in users or []:
            if not isinstance(source, dict):
                continue
            employee_values = self._employee_from_user(source)
            if not employee_values["code"] or not employee_values["name"]:
                continue
            existing = self._find_employee_for_user(employee_values)
            normalized = self._normalize("employee", employee_values)
            if existing:
                self.repository.update("erp_employees", int(existing["id"]), {**existing, **normalized})
                employee_id = int(existing["id"])
                updated_employees += 1
            else:
                employee_id = self.repository.create("erp_employees", normalized)
                created_employees += 1
            self._upsert_employee_system_user(employee_id, source, normalized)
            linked_users += 1
        return {
            "created_employees": created_employees,
            "updated_employees": updated_employees,
            "linked_users": linked_users,
        }

    def list_system_login_users(self, limit: int = 500) -> list[dict[str, Any]]:
        rows = self.repository.query(
            """
            SELECT
                login.id,
                login.user_id,
                login.username,
                employee.name,
                login.email,
                login.document AS CPF,
                login.role,
                login.access_profile,
                login.company_id,
                login.branch_id,
                login.password_hash,
                login.first_access,
                login.active
            FROM erp_employee_system_users login
            LEFT JOIN erp_employees employee ON employee.id = login.employee_id
            WHERE login.company_id = ?
              AND login.branch_id = ?
              AND login.active = 1
            ORDER BY employee.name, login.user_id
            LIMIT ?
            """,
            (*self.repository.scope_values(), int(limit)),
        )
        return [dict(row) for row in rows]

    def find_record(self, kind: str, record_id: int) -> dict[str, Any] | None:
        return self.repository.find_by_id(self._table_for(kind), int(record_id))

    def create_record(self, kind: str, values: dict[str, Any]) -> int:
        normalized = self._normalize(kind, values)
        normalized = self.repository.with_auto_identifiers(self._table_for(kind), normalized)
        self._validate(kind, normalized)
        self._check_duplicates(kind, normalized)

        if kind == "maintenance_order":
            return self._create_maintenance_order(normalized)
        return self.repository.create(self._table_for(kind), normalized)

    def preview_auto_values(self, kind: str, values: dict[str, Any] | None = None) -> dict[str, Any]:
        normalized = self._normalize(kind, values or {})
        return self.repository.with_auto_identifiers(self._table_for(kind), normalized)

    def update_record(self, kind: str, record_id: int, values: dict[str, Any]) -> None:
        table = self._table_for(kind)
        normalized = self._normalize(kind, values)
        self._validate(kind, normalized)
        self._check_duplicates(kind, normalized, exclude_id=int(record_id))
        self.repository.update(table, int(record_id), normalized)

    def delete_record(self, kind: str, record_id: int) -> None:
        self.repository.delete(self._table_for(kind), int(record_id))

    def _create_maintenance_order(self, values: dict[str, Any]) -> int:
        order_id = self.repository.create("erp_maintenance_orders", values)
        if int(values.get("generate_payable") or 0):
            payable_id = self._create_payable_from_order(order_id, values)
            self.repository.update_field(
                "erp_maintenance_orders",
                order_id,
                "payable_id",
                payable_id,
            )
        return order_id

    def _create_payable_from_order(self, order_id: int, values: dict[str, Any]) -> int:
        order_number = str(values["order_number"])
        title_number = order_number if order_number.startswith("OS-") else f"OS-{order_number}"
        existing = self.repository.find_by_field(
            "erp_accounts_payable",
            "title_number",
            title_number,
        )
        if existing:
            return int(existing["id"])
        return self.repository.create(
            "erp_accounts_payable",
            {
                "title_number": title_number,
                "supplier_id": values.get("supplier_id"),
                "source_type": "maintenance_order",
                "source_id": str(order_id),
                "cost_center": values.get("cost_center", ""),
                "description": values.get("description", ""),
                "amount": values.get("total_amount", 0),
                "due_date": values.get("due_at", ""),
                "paid_at": "",
                "status": "Aberto",
            },
        )

    def _employee_from_user(self, source: dict[str, Any]) -> dict[str, Any]:
        document = self._digits(self._first_user_value(source, "CPF", "cpf", "document", "Documento"))
        username = self._first_user_value(source, "username", "usuario", "Usuario", "Usuário", "UsuÃ¡rio")
        name = self._first_user_value(source, "Nome", "name", "nome", "display_name") or username
        email = self._first_user_value(source, "Email", "email")
        code = (
            document
            or username
            or email
            or self._clean(name).replace(" ", "_")
        )
        return {
            "code": code,
            "name": name,
            "document": document,
            "email": email,
            "phone": self._first_user_value(source, "Celular", "Telefone", "phone", "telefone"),
            "role": self._first_user_value(source, "Função", "Funcao", "FunÃ§Ã£o", "role", "funcao"),
            "department": self._first_user_value(source, "Departamento", "Setor", "department"),
            "cost_center": self._first_user_value(source, "Centro de custo", "CentroCusto", "cost_center"),
            "employment_type": self._first_user_value(source, "Tipo contrato", "Vinculo", "employment_type") or "Outros",
            "admission_date": self._first_user_value(source, "Admissao", "Admissão", "admission_date"),
            "status": self._status_from_user(source),
            "aso_expires_at": self._first_user_value(source, "ASO", "Validade ASO", "aso_expires_at"),
            "training_status": self._first_user_value(source, "Treinamento", "Status treinamento", "training_status"),
            "source_type": "Users",
            "source_id": username or document or email,
        }

    def _find_employee_for_user(self, values: dict[str, Any]) -> dict[str, Any] | None:
        for field in ("document", "source_id", "code"):
            value = values.get(field)
            if value:
                found = self.repository.find_by_field("erp_employees", field, value)
                if found:
                    return dict(found)
        return None

    def _upsert_employee_system_user(
        self,
        employee_id: int,
        source: dict[str, Any],
        employee: dict[str, Any],
    ) -> int:
        username = self._first_user_value(source, "username", "usuario", "Usuario", "Usuário", "UsuÃ¡rio")
        email = self._first_user_value(source, "Email", "email")
        document = self._digits(self._first_user_value(source, "CPF", "cpf", "document", "Documento"))
        user_id = username or email or document or employee.get("code")
        password_hash = self._clean(source.get("password_hash"))
        plain_password = self._first_user_value(source, "Senha", "password", "senha")
        if plain_password and not password_hash:
            password_hash = AuthService.hash_password(plain_password)
        normalized = self._normalize(
            "employee_system_user",
            {
                "employee_id": employee_id,
                "user_id": user_id,
                "username": username or user_id,
                "email": email,
                "document": document,
                "role": employee.get("role"),
                "access_profile": self._first_user_value(
                    source,
                    "Perfil de Acesso",
                    "Perfil",
                    "access_profile",
                    "perfil_acesso",
                ),
                "auth_source": "Users",
                "source_id": user_id,
                "password_hash": password_hash,
                "first_access": AuthService.requires_password_setup(source),
                "active": 1 if employee.get("status") == "Ativo" else 0,
            },
        )
        existing = self.repository.find_by_field("erp_employee_system_users", "user_id", normalized["user_id"])
        if existing:
            self.repository.update(
                "erp_employee_system_users",
                int(existing["id"]),
                {**existing, **normalized},
            )
            return int(existing["id"])
        return self.repository.create("erp_employee_system_users", normalized)

    def _normalize(self, kind: str, values: dict[str, Any]) -> dict[str, Any]:
        source = values or {}
        if kind == "party":
            party_type = self._choice(source.get("party_type"), self.PARTY_TYPES, "Fornecedor")
            return {
                "code": self._clean(source.get("code")).upper(),
                "name": self._clean(source.get("name")),
                "document": self._digits(source.get("document")),
                "party_type": party_type,
                "is_customer": self._role_bool(source, "is_customer", party_type == "Cliente"),
                "is_supplier": self._role_bool(source, "is_supplier", party_type == "Fornecedor"),
                "is_carrier": self._role_bool(source, "is_carrier", party_type == "Transportadora"),
                "is_third_party": self._role_bool(source, "is_third_party", party_type == "Terceiro"),
                "is_payer": self._role_bool(source, "is_payer", party_type in {"Cliente", "Pagador"}),
                "email": self._clean(source.get("email")),
                "phone": self._clean(source.get("phone")),
                "city": self._clean(source.get("city")),
                "state": self._clean(source.get("state")).upper()[:2],
                "municipal_registration": self._clean(source.get("municipal_registration")),
                "address_street": self._clean(source.get("address_street")),
                "address_number": self._clean(source.get("address_number")),
                "address_district": self._clean(source.get("address_district")),
                "address_zip": self._digits(source.get("address_zip")),
                "municipality_code": self._digits(source.get("municipality_code")),
                "payment_terms": self._clean(source.get("payment_terms")),
                "active": self._int_bool(source.get("active", 1)),
                "notes": self._clean(source.get("notes")),
            }
        if kind == "cost_center":
            return {
                "code": self._clean(source.get("code")).upper(),
                "name": self._clean(source.get("name")),
                "manager": self._clean(source.get("manager")),
                "active": self._int_bool(source.get("active", 1)),
                "notes": self._clean(source.get("notes")),
            }
        if kind == "chart_account":
            return {
                "code": self._clean(source.get("code")),
                "name": self._clean(source.get("name")),
                "account_type": self._choice(source.get("account_type"), self.ACCOUNT_TYPES, "Despesa"),
                "parent_code": self._clean(source.get("parent_code")),
                "active": self._int_bool(source.get("active", 1)),
                "notes": self._clean(source.get("notes")),
            }
        if kind == "contract":
            return {
                "contract_number": self._clean(source.get("contract_number")).upper(),
                "party_id": self._optional_int(source.get("party_id")),
                "contract_type": self._choice(source.get("contract_type"), self.CONTRACT_TYPES, "Fornecedor"),
                "status": self._choice(source.get("status"), self.CONTRACT_STATUSES, "Ativo"),
                "starts_at": self._clean(source.get("starts_at")),
                "ends_at": self._clean(source.get("ends_at")),
                "value": self._money(source.get("value")),
                "billing_rule": self._clean(source.get("billing_rule")),
                "adjustment_rule": self._clean(source.get("adjustment_rule")),
                "cost_center": self._clean(source.get("cost_center")),
                "notes": self._clean(source.get("notes")),
            }
        if kind == "driver":
            return {
                "code": self._clean(source.get("code")).upper(),
                "name": self._clean(source.get("name")),
                "document": self._digits(source.get("document")),
                "cnh_number": self._clean(source.get("cnh_number")),
                "cnh_category": self._clean(source.get("cnh_category")).upper(),
                "cnh_expires_at": self._clean(source.get("cnh_expires_at")),
                "phone": self._clean(source.get("phone")),
                "status": self._choice(source.get("status"), self.DRIVER_STATUSES, "Ativo"),
                "notes": self._clean(source.get("notes")),
            }
        if kind == "vehicle":
            return {
                "code": self._clean(source.get("code")).upper(),
                "plate": self._clean(source.get("plate")).upper().replace("-", ""),
                "vehicle_type": self._clean(source.get("vehicle_type")),
                "ownership": self._choice(source.get("ownership"), self.OWNERSHIPS, "Proprio"),
                "status": self._choice(source.get("status"), self.VEHICLE_STATUSES, "Ativo"),
                "driver_id": self._optional_int(source.get("driver_id")),
                "third_party_id": self._optional_int(source.get("third_party_id")),
                "renavam": self._digits(source.get("renavam")),
                "document_expires_at": self._clean(source.get("document_expires_at")),
                "odometer": self._money(source.get("odometer")),
                "notes": self._clean(source.get("notes")),
            }
        if kind == "maintenance_order":
            return {
                "order_number": self._clean(source.get("order_number")).upper(),
                "asset_kind": self._clean(source.get("asset_kind")) or "vehicle",
                "vehicle_id": self._optional_int(source.get("vehicle_id")),
                "equipment_id": self._clean(source.get("equipment_id")),
                "supplier_id": self._optional_int(source.get("supplier_id")),
                "cost_center": self._clean(source.get("cost_center")),
                "maintenance_type": self._choice(
                    source.get("maintenance_type"),
                    self.MAINTENANCE_TYPES,
                    "Corretiva",
                ),
                "status": self._choice(source.get("status"), self.MAINTENANCE_STATUSES, "Aberta"),
                "opened_at": self._clean(source.get("opened_at")) or date.today().isoformat(),
                "due_at": self._clean(source.get("due_at")),
                "closed_at": self._clean(source.get("closed_at")),
                "description": self._clean(source.get("description")),
                "total_amount": self._money(source.get("total_amount")),
                "generate_payable": self._int_bool(source.get("generate_payable")),
                "payable_id": self._optional_int(source.get("payable_id")),
            }
        if kind == "account_payable":
            return {
                "title_number": self._clean(source.get("title_number")).upper(),
                "supplier_id": self._optional_int(source.get("supplier_id")),
                "source_type": self._clean(source.get("source_type")),
                "source_id": self._clean(source.get("source_id")),
                "cost_center": self._clean(source.get("cost_center")),
                "description": self._clean(source.get("description")),
                "amount": self._money(source.get("amount")),
                "due_date": self._clean(source.get("due_date")),
                "paid_at": self._clean(source.get("paid_at")),
                "status": self._choice(source.get("status"), self.PAYABLE_STATUSES, "Aberto"),
            }
        if kind == "financial_automation_item":
            return {
                "item_type": self._clean(source.get("item_type")) or "Info",
                "status": self._clean(source.get("status")) or "Aberto",
                "source_type": self._clean(source.get("source_type")),
                "source_id": self._clean(source.get("source_id")),
                "title_kind": self._clean(source.get("title_kind")),
                "title_id": self._optional_int(source.get("title_id")),
                "title_number": self._clean(source.get("title_number")).upper(),
                "party_id": self._optional_int(source.get("party_id")),
                "amount": self._money(source.get("amount")),
                "due_date": self._clean(source.get("due_date")),
                "message": self._clean(source.get("message")),
                "resolved_at": self._clean(source.get("resolved_at")),
            }
        if kind == "account_receivable":
            return {
                "title_number": self._clean(source.get("title_number")).upper(),
                "customer_id": self._optional_int(source.get("customer_id")),
                "source_type": self._clean(source.get("source_type")),
                "source_id": self._clean(source.get("source_id")),
                "cost_center": self._clean(source.get("cost_center")),
                "description": self._clean(source.get("description")),
                "amount": self._money(source.get("amount")),
                "due_date": self._clean(source.get("due_date")),
                "received_at": self._clean(source.get("received_at")),
                "status": self._choice(source.get("status"), self.RECEIVABLE_STATUSES, "Aberto"),
            }
        if kind == "employee":
            return {
                "code": self._clean(source.get("code")).upper(),
                "name": self._clean(source.get("name")),
                "document": self._digits(source.get("document")),
                "email": self._clean(source.get("email")),
                "phone": self._clean(source.get("phone")),
                "role": self._clean(source.get("role")),
                "department": self._clean(source.get("department")),
                "cost_center": self._clean(source.get("cost_center")),
                "employment_type": self._choice(source.get("employment_type"), self.EMPLOYMENT_TYPES, "Outros"),
                "admission_date": self._clean(source.get("admission_date")),
                "termination_date": self._clean(source.get("termination_date")),
                "status": self._choice(source.get("status"), self.EMPLOYEE_STATUSES, "Ativo"),
                "aso_expires_at": self._clean(source.get("aso_expires_at")),
                "training_status": self._clean(source.get("training_status")),
                "bank_name": self._clean(source.get("bank_name")),
                "bank_agency": self._clean(source.get("bank_agency")),
                "bank_account": self._clean(source.get("bank_account")),
                "pix_key": self._clean(source.get("pix_key")),
                "salary_amount": self._money(source.get("salary_amount")),
                "source_type": self._clean(source.get("source_type")),
                "source_id": self._clean(source.get("source_id")),
                "notes": self._clean(source.get("notes")),
            }
        if kind == "employee_system_user":
            return {
                "employee_id": self._optional_int(source.get("employee_id")),
                "user_id": self._clean(source.get("user_id") or source.get("username") or source.get("usuario")),
                "username": self._clean(source.get("username") or source.get("usuario") or source.get("user_id")),
                "email": self._clean(source.get("email")),
                "document": self._digits(source.get("document")),
                "role": self._clean(source.get("role")),
                "access_profile": self._clean(source.get("access_profile") or source.get("perfil_acesso")),
                "auth_source": self._clean(source.get("auth_source") or "Users"),
                "source_id": self._clean(source.get("source_id")),
                "password_hash": self._clean(source.get("password_hash")),
                "first_access": self._int_bool(source.get("first_access", 0)),
                "active": self._int_bool(source.get("active", 1)),
                "last_login_at": self._clean(source.get("last_login_at")),
                "notes": self._clean(source.get("notes")),
            }
        if kind == "opportunity":
            return {
                "opportunity_number": self._clean(source.get("opportunity_number")).upper(),
                "customer_id": self._optional_int(source.get("customer_id")),
                "title": self._clean(source.get("title")),
                "stage": self._choice(source.get("stage"), self.OPPORTUNITY_STAGES, "Prospeccao"),
                "expected_value": self._money(source.get("expected_value")),
                "expected_close_at": self._clean(source.get("expected_close_at")),
                "owner": self._clean(source.get("owner")),
                "notes": self._clean(source.get("notes")),
            }
        if kind == "transport_fiscal_document":
            document_type = self._choice(
                source.get("document_type"),
                self.TRANSPORT_DOC_TYPES | {"CT-e OS", "SOT"},
                "CT-e",
            )
            return {
                "document_number": self._clean(source.get("document_number")).upper(),
                "document_type": document_type,
                "status": self._choice(source.get("status"), self.TRANSPORT_DOC_STATUSES, "Rascunho"),
                "environment": self._homologation_only(source.get("environment")),
                "model": self._clean(source.get("model")) or self._model_for(document_type),
                "series": self._clean(source.get("series")),
                "issuer_cnpj": self._digits(source.get("issuer_cnpj")),
                "customer_id": self._optional_int(source.get("customer_id")),
                "carrier_id": self._optional_int(source.get("carrier_id")),
                "vehicle_id": self._optional_int(source.get("vehicle_id")),
                "driver_id": self._optional_int(source.get("driver_id")),
                "source_type": self._clean(source.get("source_type")),
                "source_id": self._clean(source.get("source_id")),
                "xml_path": self._clean(source.get("xml_path")),
                "pdf_path": self._clean(source.get("pdf_path")),
                "issue_date": self._clean(source.get("issue_date")),
                "total_amount": self._money(source.get("total_amount")),
                "access_key": self._clean(source.get("access_key")),
                "protocol": self._clean(source.get("protocol")),
                "rejection_code": self._clean(source.get("rejection_code")),
                "rejection_message": self._clean(source.get("rejection_message")),
                "payload_json": self._clean(source.get("payload_json")),
                "validation_status": self._clean(source.get("validation_status")) or "Pendente",
                "validation_errors": self._clean(source.get("validation_errors")),
                "signed_xml_path": self._clean(source.get("signed_xml_path")),
                "notes": self._clean(source.get("notes")),
            }
        if kind == "fiscal_certificate":
            return {
                "label": self._clean(source.get("label")),
                "certificate_path": self._clean(source.get("certificate_path")),
                "password_env": self._clean(source.get("password_env")),
                "subject": self._clean(source.get("subject")),
                "issuer": self._clean(source.get("issuer")),
                "serial_number": self._clean(source.get("serial_number")),
                "holder_document": self._digits(source.get("holder_document")),
                "valid_from": self._clean(source.get("valid_from")),
                "valid_until": self._clean(source.get("valid_until")),
                "environment": self._homologation_only(source.get("environment")),
                "active": self._int_bool(source.get("active", 1)),
            }
        if kind == "fiscal_series":
            document_type = self._choice(
                source.get("document_type"),
                self.TRANSPORT_DOC_TYPES | {"CT-e OS", "SOT"},
                "CT-e",
            )
            return {
                "document_type": document_type,
                "model": self._clean(source.get("model")) or self._model_for(document_type),
                "series": self._clean(source.get("series")),
                "next_number": self._optional_int(source.get("next_number")) or 1,
                "environment": self._homologation_only(source.get("environment")),
                "active": self._int_bool(source.get("active", 1)),
            }
        if kind == "fiscal_attempt":
            return {
                "fiscal_document_id": self._optional_int(source.get("fiscal_document_id")),
                "document_type": self._clean(source.get("document_type")),
                "environment": self._homologation_only(source.get("environment")),
                "status": self._clean(source.get("status")) or "Preparado",
                "request_xml_path": self._clean(source.get("request_xml_path")),
                "signed_xml_path": self._clean(source.get("signed_xml_path")),
                "response_payload": self._clean(source.get("response_payload")),
                "protocol": self._clean(source.get("protocol")),
                "access_key": self._clean(source.get("access_key")),
                "rejection_code": self._clean(source.get("rejection_code")),
                "rejection_message": self._clean(source.get("rejection_message")),
            }
        if kind == "fiscal_emission_profile":
            document_type = self._choice(
                source.get("document_type"),
                self.TRANSPORT_DOC_TYPES | {"CT-e OS", "SOT", "NFC-e"},
                "CT-e",
            )
            return {
                "name": self._clean(source.get("name")),
                "document_type": document_type,
                "environment": self._environment(source.get("environment")),
                "model": self._clean(source.get("model")) or self._model_for(document_type),
                "series": self._clean(source.get("series")),
                "issuer_cnpj": self._digits(source.get("issuer_cnpj")),
                "issuer_state_registration": self._digits(source.get("issuer_state_registration")),
                "issuer_municipal_registration": self._clean(source.get("issuer_municipal_registration")),
                "emission_provider": self._clean(source.get("emission_provider")),
                "certificate_id": self._optional_int(source.get("certificate_id")),
                "service_taker_id": self._optional_int(source.get("service_taker_id")),
                "tax_regime": self._clean(source.get("tax_regime")),
                "cfop": self._digits(source.get("cfop")),
                "cst": self._digits(source.get("cst")),
                "municipal_service_code": self._clean(source.get("municipal_service_code")),
                "operation_nature": self._clean(source.get("operation_nature")),
                "default_payload_json": self._clean(source.get("default_payload_json")),
                "active": self._int_bool(source.get("active", 1)),
                "notes": self._clean(source.get("notes")),
            }
        if kind == "cte_profile":
            return {
                "name": self._clean(source.get("name")),
                "profile_scope": self._clean(source.get("profile_scope") or "branch"),
                "user_id": self._clean(source.get("user_id")),
                "invoice_reuse_policy": self._choice(
                    source.get("invoice_reuse_policy"),
                    {"block_same_branch", "allow_same_branch"},
                    "block_same_branch",
                ),
                "environment": self._homologation_only(source.get("environment")),
                "uf": self._clean(source.get("uf") or "MG").upper()[:2],
                "issuer_cnpj": self._digits(source.get("issuer_cnpj")),
                "issuer_state_registration": self._digits(source.get("issuer_state_registration")),
                "series": self._clean(source.get("series") or "1"),
                "cfop": self._digits(source.get("cfop")),
                "cst": self._digits(source.get("cst")),
                "modal": self._clean(source.get("modal") or "01"),
                "service_type": self._clean(source.get("service_type") or "0"),
                "cte_type": self._clean(source.get("cte_type") or "0"),
                "globalized": self._clean(source.get("globalized") or "0"),
                "origin_municipality_code": self._digits(source.get("origin_municipality_code")),
                "destination_municipality_code": self._digits(source.get("destination_municipality_code")),
                "service_taker_id": self._optional_int(source.get("service_taker_id")),
                "service_taker_role": self._clean(source.get("service_taker_role") or "remetente"),
                "freight_components_json": self._clean(source.get("freight_components_json")),
                "default_payload_json": self._clean(source.get("default_payload_json")),
                "active": self._int_bool(source.get("active", 1)),
            }
        if kind == "cte_linked_invoice":
            access_key = self._digits(source.get("access_key"))
            return {
                "cte_document_id": self._optional_int(source.get("cte_document_id")),
                "batch_id": self._optional_int(source.get("batch_id")),
                "sender_document_source": self._clean(
                    source.get("sender_document_source") or "terminal_notas_fiscais"
                ),
                "sender_document_id": self._clean(source.get("sender_document_id") or access_key),
                "access_key": access_key,
                "invoice_number": self._clean(source.get("invoice_number")),
                "invoice_series": self._clean(source.get("invoice_series")),
                "invoice_model": self._clean(source.get("invoice_model") or "55"),
                "issuer_document": self._digits(source.get("issuer_document")),
                "issuer_name": self._clean(source.get("issuer_name")),
                "recipient_document": self._digits(source.get("recipient_document")),
                "recipient_name": self._clean(source.get("recipient_name")),
                "total_amount": self._money(source.get("total_amount")),
                "gross_weight": self._money(source.get("gross_weight")),
                "net_weight": self._money(source.get("net_weight")),
                "volumes": self._money(source.get("volumes")),
                "allocated_freight": self._money(source.get("allocated_freight")),
                "xml_path": self._clean(source.get("xml_path")),
                "xml_hash": self._clean(source.get("xml_hash")),
                "payload_json": self._clean(source.get("payload_json")),
                "fiscal_rule_code": self._clean(source.get("fiscal_rule_code")),
                "fiscal_rule_result": self._clean(source.get("fiscal_rule_result")),
            }
        if kind == "cte_batch_job":
            return {
                "batch_number": self._clean(source.get("batch_number")).upper(),
                "mode": self._clean(source.get("mode") or "one_per_invoice"),
                "allocation_method": self._clean(source.get("allocation_method") or "invoice_weight"),
                "total_freight_value": self._money(source.get("total_freight_value")),
                "service_taker_id": self._optional_int(source.get("service_taker_id")),
                "profile_id": self._optional_int(source.get("profile_id")),
                "status": self._clean(source.get("status") or "Criado"),
                "requested_keys": self._clean(source.get("requested_keys")),
                "created_documents": self._clean(source.get("created_documents")),
                "errors": self._clean(source.get("errors")),
            }
        if kind == "cte_sync_state":
            return {
                "issuer_cnpj": self._digits(source.get("issuer_cnpj")),
                "environment": self._environment(source.get("environment")),
                "series": self._clean(source.get("series")),
                "last_nsu": self._clean(source.get("last_nsu") or "0"),
                "max_nsu": self._clean(source.get("max_nsu") or "0"),
                "last_sync_at": self._clean(source.get("last_sync_at")),
                "status": self._clean(source.get("status")),
                "message": self._clean(source.get("message")),
            }
        if kind == "route":
            return {
                "route_code": self._clean(source.get("route_code")).upper(),
                "name": self._clean(source.get("name")),
                "origin_zip": self._digits(source.get("origin_zip")),
                "origin_address": self._clean(source.get("origin_address")),
                "origin_city": self._clean(source.get("origin_city")),
                "origin_state": self._clean(source.get("origin_state")).upper()[:2],
                "origin_latitude": self._money(source.get("origin_latitude")),
                "origin_longitude": self._money(source.get("origin_longitude")),
                "destination_zip": self._digits(source.get("destination_zip")),
                "destination_address": self._clean(source.get("destination_address")),
                "destination_city": self._clean(source.get("destination_city")),
                "destination_state": self._clean(source.get("destination_state")).upper()[:2],
                "destination_latitude": self._money(source.get("destination_latitude")),
                "destination_longitude": self._money(source.get("destination_longitude")),
                "distance_km": self._money(source.get("distance_km")),
                "distance_source": self._clean(source.get("distance_source")),
                "estimated_duration_min": self._optional_int(source.get("estimated_duration_min")) or 0,
                "toll_estimate": self._money(source.get("toll_estimate")),
                "active": self._int_bool(source.get("active", 1)),
                "notes": self._clean(source.get("notes")),
            }
        if kind == "trip":
            return {
                "trip_number": self._clean(source.get("trip_number")).upper(),
                "status": self._choice(source.get("status"), self.TRIP_STATUSES, "Planejada"),
                "trip_type": self._clean(source.get("trip_type")),
                "operation_origin": self._clean(source.get("operation_origin")),
                "route_id": self._optional_int(source.get("route_id")),
                "origin_zip": self._digits(source.get("origin_zip")),
                "origin_address": self._clean(source.get("origin_address")),
                "origin_city": self._clean(source.get("origin_city")),
                "origin_state": self._clean(source.get("origin_state")).upper()[:2],
                "destination_zip": self._digits(source.get("destination_zip")),
                "destination_address": self._clean(source.get("destination_address")),
                "destination_city": self._clean(source.get("destination_city")),
                "destination_state": self._clean(source.get("destination_state")).upper()[:2],
                "distance_km": self._money(source.get("distance_km")),
                "planned_departure_at": self._clean(source.get("planned_departure_at")),
                "planned_arrival_at": self._clean(source.get("planned_arrival_at")),
                "actual_departure_at": self._clean(source.get("actual_departure_at")),
                "actual_arrival_at": self._clean(source.get("actual_arrival_at")),
                "carrier_id": self._optional_int(source.get("carrier_id")),
                "vehicle_id": self._optional_int(source.get("vehicle_id")),
                "tractor_plate": self._clean(source.get("tractor_plate")).upper().replace("-", ""),
                "trailer_plates": self._clean(source.get("trailer_plates")).upper(),
                "driver_id": self._optional_int(source.get("driver_id")),
                "driver_name": self._clean(source.get("driver_name")),
                "driver_document": self._digits(source.get("driver_document")),
                "shipper_id": self._optional_int(source.get("shipper_id")),
                "recipient_id": self._optional_int(source.get("recipient_id")),
                "cte_document_ids": self._clean(source.get("cte_document_ids")),
                "fiscal_document_ids": self._clean(source.get("fiscal_document_ids")),
                "mdfe_document_id": self._optional_int(source.get("mdfe_document_id")),
                "ciot_document_id": self._optional_int(source.get("ciot_document_id")),
                "third_party_contract_id": self._optional_int(source.get("third_party_contract_id")),
                "cargo_value": self._money(source.get("cargo_value")),
                "freight_value": self._money(source.get("freight_value")),
                "weight": self._money(source.get("weight")),
                "volumes": self._money(source.get("volumes")),
                "source_type": self._clean(source.get("source_type")),
                "source_id": self._clean(source.get("source_id")),
                "notes": self._clean(source.get("notes")),
            }
        if kind == "trip_cte_link":
            return {
                "trip_id": self._optional_int(source.get("trip_id")),
                "cte_document_id": self._optional_int(source.get("cte_document_id")),
                "access_key": self._clean(source.get("access_key")),
                "document_number": self._clean(source.get("document_number")),
                "series": self._clean(source.get("series")),
                "total_amount": self._money(source.get("total_amount")),
            }
        if kind == "trip_document_link":
            return {
                "trip_id": self._optional_int(source.get("trip_id")),
                "fiscal_document_id": self._optional_int(source.get("fiscal_document_id")),
                "document_type": self._clean(source.get("document_type")),
                "access_key": self._clean(source.get("access_key")),
                "document_number": self._clean(source.get("document_number")),
                "series": self._clean(source.get("series")),
                "total_amount": self._money(source.get("total_amount")),
            }
        if kind == "trip_readiness_item":
            return {
                "trip_id": self._optional_int(source.get("trip_id")),
                "trip_number": self._clean(source.get("trip_number")).upper(),
                "item_type": self._clean(source.get("item_type")),
                "severity": self._clean(source.get("severity")),
                "category": self._clean(source.get("category")),
                "message": self._clean(source.get("message")),
                "status": self._clean(source.get("status") or "Aberto"),
                "source": self._clean(source.get("source") or "operational_readiness"),
                "resolved_at": self._clean(source.get("resolved_at")),
            }
        if kind == "trip_workflow_event":
            return {
                "trip_id": self._optional_int(source.get("trip_id")),
                "trip_number": self._clean(source.get("trip_number")).upper(),
                "from_status": self._clean(source.get("from_status")),
                "to_status": self._clean(source.get("to_status")),
                "event_at": self._clean(source.get("event_at")),
                "actor": self._clean(source.get("actor")),
                "source": self._clean(source.get("source") or "trip_workflow"),
                "message": self._clean(source.get("message")),
            }
        if kind == "trip_productivity_snapshot":
            return {
                "trip_id": self._optional_int(source.get("trip_id")),
                "trip_number": self._clean(source.get("trip_number")).upper(),
                "status": self._clean(source.get("status")),
                "planned_departure_at": self._clean(source.get("planned_departure_at")),
                "planned_arrival_at": self._clean(source.get("planned_arrival_at")),
                "actual_departure_at": self._clean(source.get("actual_departure_at")),
                "actual_arrival_at": self._clean(source.get("actual_arrival_at")),
                "planned_duration_min": self._optional_int(source.get("planned_duration_min")) or 0,
                "actual_duration_min": self._optional_int(source.get("actual_duration_min")) or 0,
                "delay_departure_min": self._optional_int(source.get("delay_departure_min")) or 0,
                "delay_arrival_min": self._optional_int(source.get("delay_arrival_min")) or 0,
                "cycle_efficiency": self._money(source.get("cycle_efficiency")),
                "freight_value": self._money(source.get("freight_value")),
                "distance_km": self._money(source.get("distance_km")),
                "weight": self._money(source.get("weight")),
                "productivity_status": self._clean(source.get("productivity_status")),
                "message": self._clean(source.get("message")),
            }
        if kind == "branch_parameter":
            return {
                "parameter_key": self._clean(source.get("parameter_key")).casefold(),
                "parameter_group": self._clean(source.get("parameter_group") or "geral"),
                "parameter_value": self._clean(source.get("parameter_value")),
                "value_type": self._clean(source.get("value_type") or "text"),
                "description": self._clean(source.get("description")),
                "active": self._int_bool(source.get("active", 1)),
            }
        if kind == "release_checklist_item":
            return {
                "release_code": self._clean(source.get("release_code")).upper(),
                "item_key": self._clean(source.get("item_key")).casefold(),
                "category": self._clean(source.get("category")),
                "requirement": self._clean(source.get("requirement")),
                "status": self._clean(source.get("status") or "Pendente"),
                "severity": self._clean(source.get("severity") or "Media"),
                "owner": self._clean(source.get("owner")),
                "due_at": self._clean(source.get("due_at")),
                "evidence": self._clean(source.get("evidence")),
                "resolved_at": self._clean(source.get("resolved_at")),
                "notes": self._clean(source.get("notes")),
            }
        if kind == "audit_log":
            return {
                "occurred_at": self._clean(source.get("occurred_at")),
                "user_id": self._clean(source.get("user_id")),
                "user_name": self._clean(source.get("user_name")),
                "action": self._clean(source.get("action")),
                "entity_type": self._clean(source.get("entity_type")),
                "entity_id": self._clean(source.get("entity_id")),
                "source": self._clean(source.get("source")),
                "before_payload": self._clean(source.get("before_payload")),
                "after_payload": self._clean(source.get("after_payload")),
                "metadata": self._clean(source.get("metadata")),
            }
        raise ValueError(f"Tipo ERP desconhecido: {kind}")

    def _validate(self, kind: str, values: dict[str, Any]) -> None:
        errors: list[str] = []
        if kind in {"party", "driver", "vehicle", "cost_center", "chart_account", "employee"} and not values.get("code"):
            errors.append("Informe o codigo.")
        if kind in {"party", "driver", "cost_center", "chart_account", "employee"} and not values.get("name"):
            errors.append("Informe o nome.")
        if kind == "employee_system_user":
            if not values.get("employee_id"):
                errors.append("Vincule o usuario a um colaborador.")
            if not values.get("user_id"):
                errors.append("Informe o usuario/login.")
        if kind == "contract":
            if not values.get("contract_number"):
                errors.append("Informe o numero do contrato.")
            if not values.get("party_id"):
                errors.append("Vincule o contrato a uma parte.")
        if kind == "vehicle" and not values.get("plate"):
            errors.append("Informe a placa.")
        if kind == "maintenance_order":
            if not values.get("order_number"):
                errors.append("Informe o numero da OS.")
            if not values.get("vehicle_id") and not values.get("equipment_id"):
                errors.append("Vincule a OS a um veiculo ou equipamento.")
            if values.get("generate_payable") and not values.get("supplier_id"):
                errors.append("Informe o fornecedor para gerar contas a pagar.")
            if values.get("generate_payable") and values.get("total_amount", 0) <= 0:
                errors.append("Informe o valor da OS para gerar contas a pagar.")
        if kind == "account_payable":
            if not values.get("title_number"):
                errors.append("Informe o numero do titulo.")
            if not values.get("supplier_id"):
                errors.append("Informe o fornecedor.")
            if values.get("amount", 0) <= 0:
                errors.append("Informe um valor maior que zero.")
        if kind == "financial_automation_item":
            if not values.get("item_type"):
                errors.append("Informe o tipo do item financeiro.")
            if not values.get("message"):
                errors.append("Informe a mensagem do item financeiro.")
        if kind == "account_receivable":
            if not values.get("title_number"):
                errors.append("Informe o numero do titulo.")
            if not values.get("customer_id"):
                errors.append("Informe o cliente/pagador.")
            if values.get("amount", 0) <= 0:
                errors.append("Informe um valor maior que zero.")
        if kind == "opportunity":
            if not values.get("opportunity_number"):
                errors.append("Informe o numero da oportunidade.")
            if not values.get("title"):
                errors.append("Informe o titulo da oportunidade.")
        if kind == "transport_fiscal_document" and not values.get("document_number"):
            errors.append("Informe o numero do documento fiscal.")
        if kind == "fiscal_certificate":
            if not values.get("label"):
                errors.append("Informe o rotulo do certificado.")
            if not values.get("certificate_path"):
                errors.append("Informe o caminho do certificado A1.")
        if kind == "fiscal_series":
            if not values.get("series"):
                errors.append("Informe a serie fiscal.")
            if values.get("environment") != "homologacao":
                errors.append("Series fiscais estao liberadas apenas em homologacao.")
        if kind == "fiscal_emission_profile":
            if not values.get("name"):
                errors.append("Informe o nome do perfil fiscal.")
            if not values.get("document_type"):
                errors.append("Informe o tipo de documento do perfil.")
        if kind == "cte_profile" and not values.get("name"):
            errors.append("Informe o nome do perfil CT-e.")
        if kind == "cte_batch_job":
            if not values.get("batch_number"):
                errors.append("Informe o numero do lote CT-e.")
            if values.get("total_freight_value", 0) <= 0:
                errors.append("Informe o valor total do frete.")
        if kind == "cte_linked_invoice":
            if not values.get("cte_document_id"):
                errors.append("Informe o CT-e vinculado.")
            if len(str(values.get("access_key") or "")) != 44:
                errors.append("Informe a chave NF-e com 44 digitos.")
        if kind == "cte_sync_state" and len(str(values.get("issuer_cnpj") or "")) != 14:
            errors.append("Informe o CNPJ emitente com 14 digitos.")
        if kind == "route":
            if not values.get("route_code"):
                errors.append("Informe o codigo da rota.")
            if not values.get("name"):
                errors.append("Informe o nome da rota.")
            if not values.get("origin_address") and not values.get("origin_zip"):
                errors.append("Informe origem por endereco ou CEP.")
            if not values.get("destination_address") and not values.get("destination_zip"):
                errors.append("Informe destino por endereco ou CEP.")
        if kind == "trip":
            if not values.get("trip_number"):
                errors.append("Informe o numero da viagem.")
            if not values.get("origin_address") and not values.get("origin_zip"):
                errors.append("Informe a origem da viagem.")
            if not values.get("destination_address") and not values.get("destination_zip"):
                errors.append("Informe o destino da viagem.")
        if kind == "trip_cte_link":
            if not values.get("trip_id"):
                errors.append("Informe a viagem.")
            if not values.get("cte_document_id"):
                errors.append("Informe o CT-e.")
        if kind == "trip_document_link":
            if not values.get("trip_id"):
                errors.append("Informe a viagem.")
            if not values.get("fiscal_document_id"):
                errors.append("Informe o documento fiscal.")
        if kind == "trip_readiness_item":
            if not values.get("trip_id"):
                errors.append("Informe a viagem.")
            if not values.get("message"):
                errors.append("Informe a pendencia.")
        if kind == "trip_workflow_event":
            if not values.get("trip_id"):
                errors.append("Informe a viagem.")
            if not values.get("to_status"):
                errors.append("Informe o status de destino.")
        if kind == "trip_productivity_snapshot":
            if not values.get("trip_id"):
                errors.append("Informe a viagem.")
        if kind == "branch_parameter" and not values.get("parameter_key"):
            errors.append("Informe a chave do parametro.")
        if kind == "release_checklist_item":
            if not values.get("release_code"):
                errors.append("Informe o codigo do release.")
            if not values.get("item_key"):
                errors.append("Informe a chave do item.")
            if not values.get("requirement"):
                errors.append("Informe o requisito.")
        if errors:
            raise ValueError("\n".join(errors))

    def _check_duplicates(
        self,
        kind: str,
        values: dict[str, Any],
        *,
        exclude_id: int | None = None,
    ) -> None:
        table = self._table_for(kind)
        if kind == "fiscal_emission_profile":
            existing = self.repository.query(
                """
                SELECT id
                FROM erp_fiscal_emission_profiles
                WHERE company_id = ?
                  AND branch_id = ?
                  AND document_type = ?
                  AND name = ?
                  AND environment = ?
                LIMIT 1
                """,
                (
                    self.repository.company_id,
                    self.repository.branch_id,
                    values.get("document_type"),
                    values.get("name"),
                    values.get("environment"),
                ),
            )
            if existing and int(existing[0]["id"]) != int(exclude_id or 0):
                raise ValueError("Ja existe perfil fiscal para este tipo, nome e ambiente.")
            return
        fields = {
            "party": ("code",),
            "cost_center": ("code",),
            "chart_account": ("code",),
            "contract": ("contract_number",),
            "driver": ("code",),
            "vehicle": ("code", "plate"),
            "maintenance_order": ("order_number",),
            "account_payable": ("title_number",),
            "financial_automation_item": (),
            "account_receivable": ("title_number",),
            "employee": ("code",),
            "employee_system_user": ("user_id",),
            "opportunity": ("opportunity_number",),
            "transport_fiscal_document": ("document_number",),
            "fiscal_certificate": ("label",),
            "fiscal_series": ("series",),
            "fiscal_attempt": (),
            "fiscal_emission_profile": ("name",),
            "cte_profile": ("name",),
            "cte_linked_invoice": (),
            "cte_batch_job": ("batch_number",),
            "cte_sync_state": (),
            "route": ("route_code",),
            "trip": ("trip_number",),
            "trip_cte_link": (),
            "trip_document_link": (),
            "trip_readiness_item": (),
            "trip_workflow_event": (),
            "trip_productivity_snapshot": (),
            "branch_parameter": ("parameter_key",),
            "release_checklist_item": ("item_key",),
            "audit_log": (),
        }[kind]
        for field in fields:
            existing = self.repository.find_by_field(table, field, values.get(field))
            if existing and int(existing["id"]) != int(exclude_id or 0):
                raise ValueError(f"Ja existe registro com {field} = {values.get(field)}.")

    @staticmethod
    def _table_for(kind: str) -> str:
        return {
            "party": "erp_parties",
            "cost_center": "erp_cost_centers",
            "chart_account": "erp_chart_accounts",
            "contract": "erp_contracts",
            "driver": "erp_drivers",
            "vehicle": "erp_vehicles",
            "maintenance_order": "erp_maintenance_orders",
            "account_payable": "erp_accounts_payable",
            "financial_automation_item": "erp_financial_automation_items",
            "account_receivable": "erp_accounts_receivable",
            "employee": "erp_employees",
            "employee_system_user": "erp_employee_system_users",
            "opportunity": "erp_opportunities",
            "transport_fiscal_document": "erp_transport_fiscal_documents",
            "fiscal_certificate": "erp_fiscal_certificates",
            "fiscal_series": "erp_fiscal_series",
            "fiscal_attempt": "erp_fiscal_emission_attempts",
            "fiscal_emission_profile": "erp_fiscal_emission_profiles",
            "cte_profile": "erp_cte_profiles",
            "cte_linked_invoice": "erp_cte_linked_invoices",
            "cte_batch_job": "erp_cte_batch_jobs",
            "cte_sync_state": "erp_cte_sync_states",
            "route": "erp_routes",
            "trip": "erp_trips",
            "trip_cte_link": "erp_trip_cte_links",
            "trip_document_link": "erp_trip_document_links",
            "trip_readiness_item": "erp_trip_readiness_items",
            "trip_workflow_event": "erp_trip_workflow_events",
            "trip_productivity_snapshot": "erp_trip_productivity_snapshots",
            "branch_parameter": "erp_branch_parameters",
            "release_checklist_item": "erp_release_checklist_items",
            "audit_log": "operational_audit_log",
        }[kind]

    @staticmethod
    def _clean(value: Any) -> str:
        return str(value or "").strip()

    @classmethod
    def _first_user_value(cls, source: dict[str, Any], *keys: str) -> str:
        for key in keys:
            text = cls._clean(source.get(key))
            if text:
                return text
        return ""

    @classmethod
    def _status_from_user(cls, source: dict[str, Any]) -> str:
        raw = cls._first_user_value(source, "Status", "status", "Ativo")
        text = raw.strip().casefold()
        if text in {"0", "false", "nao", "não", "inativo", "bloqueado", "desligado"}:
            return "Inativo"
        if text in {"afastado", "afastada"}:
            return "Afastado"
        if text in {"ferias", "férias"}:
            return "Ferias"
        return "Ativo"

    @classmethod
    def _digits(cls, value: Any) -> str:
        return "".join(char for char in cls._clean(value) if char.isdigit())

    @classmethod
    def _choice(cls, value: Any, allowed: set[str], fallback: str) -> str:
        text = cls._clean(value)
        return text if text in allowed else fallback

    @staticmethod
    def _optional_int(value: Any) -> int | None:
        text = str(value or "").strip()
        if not text:
            return None
        try:
            return int(float(text))
        except ValueError:
            return None

    @staticmethod
    def _money(value: Any) -> float:
        text = str(value or "0").strip()
        if "," in text:
            text = text.replace(".", "").replace(",", ".")
        try:
            return float(text)
        except ValueError:
            return 0.0

    @staticmethod
    def _int_bool(value: Any) -> int:
        if isinstance(value, bool):
            return 1 if value else 0
        text = str(value or "").strip().casefold()
        return 1 if text in {"1", "true", "sim", "yes", "ativo"} else 0

    @classmethod
    def _role_bool(cls, source: dict[str, Any], field: str, fallback: bool) -> int:
        if field not in source:
            return 1 if fallback else 0
        return cls._int_bool(source.get(field))

    @staticmethod
    def _homologation_only(value: Any) -> str:
        text = str(value or "homologacao").strip().casefold()
        if text in {"homologacao", "homolog", "producao_restrita", "2"}:
            return "homologacao"
        return "homologacao"

    @staticmethod
    def _environment(value: Any) -> str:
        text = str(value or "homologacao").strip().casefold()
        if text in {"producao", "prod", "1"}:
            return "producao"
        return "homologacao"

    @staticmethod
    def _model_for(document_type: str) -> str:
        return {
            "CT-e": "57",
            "CT-e OS": "67",
            "MDF-e": "58",
            "NF-e": "55",
            "NFC-e": "65",
            "CIOT": "CIOT",
            "SOT": "SOT",
            "NFS-e": "NFS-e",
        }.get(document_type, "")
