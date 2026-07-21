from datetime import datetime

from app.models.entities.service_recipient import ServiceRecipient
from app.repositories.base_repository import BaseRepository


class ServiceRecipientRepository(BaseRepository):
    """Repositório de tomadores de serviço."""

    def __init__(self, db, audit_service=None):
        super().__init__(db)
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

        if where:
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
            """,
            (document,),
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
            """,
            (code,),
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
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
            ),
        )
        recipient_id = int(cursor.lastrowid)
        self._audit(
            "create",
            recipient_id,
            after=self._find_row(recipient_id),
            source="service_recipient_repository",
        )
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
            ),
        )
        self._audit(
            "update",
            recipient_id,
            before=before,
            after=self._find_row(recipient_id),
            source="service_recipient_repository",
        )

    def delete(self, record_id):
        before = self._find_row(record_id)
        result = super().delete(record_id)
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
            """,
            (recipient_id,),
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
