from __future__ import annotations

from types import SimpleNamespace

from app.controllers.base_controller import BaseController
from app.services.service_recipient_import_service import ServiceRecipientImportService
from app.services.service_recipient_service import ServiceRecipientService


class CadastrosController(BaseController):
    """Compatibilidade: cadastros fiscais agora gravam e leem Relacionamentos."""

    def list_recipients(
        self,
        term: str = "",
        *,
        state: str = "",
        document_kind: str = "",
        limit: int = 500,
    ):
        repository = self.container.erp_foundation_repository
        where = [repository.scope_where(), "(is_customer = 1 OR is_payer = 1)"]
        params = [*repository.scope_values()]
        if term:
            like = f"%{str(term).strip()}%"
            where.append("(code LIKE ? OR name LIKE ? OR document LIKE ? OR city LIKE ?)")
            params.extend([like, like, like, like])
        if state:
            where.append("state = ?")
            params.append(str(state).strip().upper())
        if document_kind == "cnpj":
            where.append("LENGTH(document) = 14")
        elif document_kind == "cpf":
            where.append("LENGTH(document) = 11")
        rows = repository.query(
            f"""
            SELECT *
            FROM erp_parties
            WHERE {" AND ".join(where)}
            ORDER BY name COLLATE NOCASE
            LIMIT ?
            """,
            (*params, int(limit)),
        )
        return [self._party_as_recipient(dict(row)) for row in rows]

    def get_recipient(self, recipient_id):
        party = self.container.erp_foundation_service.find_record("party", recipient_id)
        return self._party_as_recipient(party) if party else None

    def create_recipient(self, values: dict) -> int:
        normalized = ServiceRecipientService.normalize_values(values)
        errors = ServiceRecipientService.validate_values(normalized)
        if errors:
            raise ValueError("\n".join(errors))
        return self.container.erp_foundation_service.create_record(
            "party",
            self._recipient_values_to_party(normalized),
        )

    def update_recipient(self, recipient_id: int, values: dict) -> None:
        if self.get_recipient(recipient_id) is None:
            raise ValueError("Relacionamento nao encontrado.")
        normalized = ServiceRecipientService.normalize_values(values)
        errors = ServiceRecipientService.validate_values(normalized, exclude_id=recipient_id)
        if errors:
            raise ValueError("\n".join(errors))
        self.container.erp_foundation_service.update_record(
            "party",
            recipient_id,
            self._recipient_values_to_party(normalized),
        )

    def delete_recipient(self, recipient_id: int) -> None:
        if self.get_recipient(recipient_id) is None:
            raise ValueError("Relacionamento nao encontrado.")
        self.container.erp_foundation_service.delete_record("party", recipient_id)

    def import_recipients_from_spreadsheet(self, source=None) -> dict:
        import_service = ServiceRecipientImportService()
        raw_rows = import_service.load_rows(source=source)
        parsed_rows = import_service.parse_rows(raw_rows, validate=False)
        stats = {"total": len(parsed_rows), "created": 0, "updated": 0}
        repository = self.container.erp_foundation_repository

        for values in parsed_rows:
            if not values.get("name") and values.get("document"):
                fallback_name = self._lookup_customer_name(values["document"])
                if fallback_name:
                    values["name"] = fallback_name

            errors = ServiceRecipientService.validate_values(values)
            if errors:
                raise ValueError(
                    f"Relacionamento {values.get('code') or 'sem codigo'} invalido: "
                    + "; ".join(errors)
                )

            existing = repository.find_by_field("erp_parties", "code", values["code"])
            if existing:
                self.container.erp_foundation_service.update_record(
                    "party",
                    int(existing["id"]),
                    self._recipient_values_to_party(values),
                )
                stats["updated"] += 1
            else:
                self.container.erp_foundation_service.create_record(
                    "party",
                    self._recipient_values_to_party(values),
                )
                stats["created"] += 1

        return stats

    def _lookup_customer_name(self, document: str) -> str:
        normalized_document = ServiceRecipientService.normalize_document(document)
        if not normalized_document:
            return ""
        rows = self.container.service_invoice_repository.query(
            """
            SELECT customer_name
            FROM service_invoices
            WHERE customer_document = ?
              AND TRIM(customer_name) != ''
            ORDER BY updated_at DESC, id DESC
            LIMIT 1
            """,
            (normalized_document,),
        )
        if not rows:
            return ""
        return str(rows[0]["customer_name"] or "").strip()

    @staticmethod
    def _recipient_values_to_party(values: dict) -> dict:
        return {
            "code": values.get("code", ""),
            "document": values.get("document", ""),
            "municipal_registration": values.get("municipal_registration", ""),
            "name": values.get("name", ""),
            "party_type": "Cliente",
            "is_customer": True,
            "is_payer": True,
            "address_street": values.get("address_street", ""),
            "address_number": values.get("address_number", ""),
            "address_district": values.get("address_district", ""),
            "city": values.get("address_city", ""),
            "state": values.get("address_state", ""),
            "address_zip": values.get("address_zip", ""),
            "municipality_code": values.get("municipality_code", ""),
            "active": True,
        }

    @staticmethod
    def _party_as_recipient(party: dict) -> SimpleNamespace:
        return SimpleNamespace(
            id=party.get("id"),
            code=party.get("code", ""),
            document=party.get("document", ""),
            municipal_registration=party.get("municipal_registration", ""),
            name=party.get("name", ""),
            address_street=party.get("address_street", ""),
            address_number=party.get("address_number", ""),
            address_complement="",
            address_district=party.get("address_district", ""),
            address_city=party.get("city", ""),
            address_state=party.get("state", ""),
            address_zip=party.get("address_zip", ""),
            municipality_code=party.get("municipality_code", ""),
        )
