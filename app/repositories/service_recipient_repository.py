from datetime import datetime

from app.models.entities.service_recipient import ServiceRecipient
from app.repositories.base_repository import BaseRepository


class ServiceRecipientRepository(BaseRepository):
    scoped = True

    """Repositório de tomadores de serviço."""

    def __init__(self, db, audit_service=None, tenant_context=None):
        super().__init__(db, tenant_context=tenant_context)
        self.table_name = "service_recipients"
        self.model = ServiceRecipient
        self.audit_service = audit_service

    def list_all(
        self,
        term: str = "",
        *,
        state: str = "",
        document_kind: str = "",
        limit: int = 500,
    ) -> list[ServiceRecipient]:
        sql = f"""
            SELECT *
            FROM {self.table_name}
        """
        where: list[str] = []
        parameters: list[str | int] = []
        self.append_scope(where, parameters)
        cleaned_term = (term or "").strip()
        if cleaned_term:
            like_term = f"%{cleaned_term}%"
            where.append(
                """
                (
                    code LIKE ?
                    OR document LIKE ?
                    OR name LIKE ?
                    OR address_city LIKE ?
                    OR municipal_registration LIKE ?
                )
                """
            )
            parameters.extend([like_term] * 5)

        cleaned_state = (state or "").strip().upper()
        if cleaned_state:
            where.append("UPPER(TRIM(address_state)) = ?")
            parameters.append(cleaned_state)

        if document_kind == "cpf":
            where.append("LENGTH(document) = 11")
        elif document_kind == "cnpj":
            where.append("LENGTH(document) = 14")

        sql += "\nWHERE " + "\n  AND ".join(where)
        sql += " ORDER BY name COLLATE NOCASE ASC, code ASC LIMIT ?"
        parameters.append(int(limit))
        rows = self.query(sql, tuple(parameters))
        return [self.model.from_row(row) for row in rows]

    def find_by_document(self, document: str) -> ServiceRecipient | None:
        rows = self.query(
            f"""
            SELECT *
            FROM {self.table_name}
            WHERE document = ?
              AND company_id = ?
              AND branch_id = ?
            """,
            (document, *self.scope_values()),
        )
        if not rows:
            return None
        return self.model.from_row(rows[0])

    def find_by_code(self, code: str) -> ServiceRecipient | None:
        rows = self.query(
            f"""
            SELECT *
            FROM {self.table_name}
            WHERE code = ?
              AND company_id = ?
              AND branch_id = ?
            """,
            (code, *self.scope_values()),
        )
        if not rows:
            return None
        return self.model.from_row(rows[0])

    def create(self, values: dict) -> int:
        now = datetime.now().isoformat(timespec="seconds")
        cursor = self.execute(
            f"""
            INSERT INTO {self.table_name}
            (
                code,
                document,
                municipal_registration,
                name,
                address_street,
                address_number,
                address_complement,
                address_district,
                address_city,
                address_state,
                address_zip,
                municipality_code,
                created_at,
                updated_at,
                company_id,
                branch_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                values["code"],
                values["document"],
                values["municipal_registration"],
                values["name"],
                values["address_street"],
                values["address_number"],
                values["address_complement"],
                values["address_district"],
                values["address_city"],
                values["address_state"],
                values["address_zip"],
                values["municipality_code"],
                now,
                now,
                self.company_id,
                self.branch_id,
            ),
        )
        recipient_id = int(cursor.lastrowid)
        self._audit(
            "create",
            recipient_id,
            after=self._find_row(recipient_id),
            source="service_recipient_repository",
        )
        self._sync_party(values)
        return recipient_id

    def upsert(self, values: dict) -> tuple[int, str]:
        existing = self.find_by_code(values["code"])
        if existing is None:
            return self.create(values), "created"

        self.update(existing.id, values)
        return existing.id, "updated"

    def update(self, recipient_id: int, values: dict) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        before = self._find_row(recipient_id)
        self.execute(
            f"""
            UPDATE {self.table_name}
            SET code = ?,
                document = ?,
                municipal_registration = ?,
                name = ?,
                address_street = ?,
                address_number = ?,
                address_complement = ?,
                address_district = ?,
                address_city = ?,
                address_state = ?,
                address_zip = ?,
                municipality_code = ?,
                updated_at = ?
            WHERE id = ?
              AND company_id = ?
              AND branch_id = ?
            """,
            (
                values["code"],
                values["document"],
                values["municipal_registration"],
                values["name"],
                values["address_street"],
                values["address_number"],
                values["address_complement"],
                values["address_district"],
                values["address_city"],
                values["address_state"],
                values["address_zip"],
                values["municipality_code"],
                now,
                recipient_id,
                self.company_id,
                self.branch_id,
            ),
        )
        self._audit(
            "update",
            recipient_id,
            before=before,
            after=self._find_row(recipient_id),
            source="service_recipient_repository",
        )
        self._sync_party(values)

    def delete(self, record_id):
        before = self._find_row(record_id)
        self.execute(
            f"""
            DELETE
            FROM {self.table_name}
            WHERE id = ?
              AND company_id = ?
              AND branch_id = ?
            """,
            (record_id, self.company_id, self.branch_id),
        )
        result = None
        self._audit(
            "delete",
            record_id,
            before=before,
            after=None,
            source="service_recipient_repository",
        )
        return result

    def _find_row(self, recipient_id: int):
        rows = self.query(
            f"""
            SELECT *
            FROM {self.table_name}
            WHERE id = ?
              AND company_id = ?
              AND branch_id = ?
            """,
            (recipient_id, self.company_id, self.branch_id),
        )
        return dict(rows[0]) if rows else None

    def _audit(self, action, record_id="", before=None, after=None, source="", metadata=None):
        if self.audit_service is None:
            return
        self.audit_service.log(
            action=action,
            entity_type=self.table_name,
            entity_id=str(record_id or ""),
            before=before,
            after=after,
            source=source,
            metadata=metadata,
        )

    def _sync_party(self, values: dict) -> None:
        try:
            self.execute(
                """
                INSERT INTO erp_parties(
                    company_id,
                    branch_id,
                    code,
                    name,
                    document,
                    party_type,
                    is_customer,
                    is_payer,
                    municipal_registration,
                    city,
                    state,
                    address_street,
                    address_number,
                    address_district,
                    address_zip,
                    municipality_code,
                    active,
                    created_at,
                    updated_at
                )
                VALUES (?, ?, ?, ?, ?, 'Cliente', 1, 1, ?, ?, ?, ?, ?, ?, ?, ?, 1, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                ON CONFLICT(company_id, branch_id, code) DO UPDATE SET
                    name = excluded.name,
                    document = excluded.document,
                    party_type = excluded.party_type,
                    is_customer = 1,
                    is_payer = 1,
                    municipal_registration = excluded.municipal_registration,
                    city = excluded.city,
                    state = excluded.state,
                    address_street = excluded.address_street,
                    address_number = excluded.address_number,
                    address_district = excluded.address_district,
                    address_zip = excluded.address_zip,
                    municipality_code = excluded.municipality_code,
                    updated_at = CURRENT_TIMESTAMP
                """,
                (
                    self.company_id,
                    self.branch_id,
                    values["code"],
                    values["name"],
                    values["document"],
                    values.get("municipal_registration", ""),
                    values.get("address_city", ""),
                    values.get("address_state", ""),
                    values.get("address_street", ""),
                    values.get("address_number", ""),
                    values.get("address_district", ""),
                    values.get("address_zip", ""),
                    values.get("municipality_code", ""),
                ),
            )
        except Exception:
            if hasattr(self.db, "rollback"):
                self.db.rollback()
            raise
