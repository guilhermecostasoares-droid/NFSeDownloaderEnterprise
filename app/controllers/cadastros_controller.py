from app.controllers.base_controller import BaseController
from app.services.service_recipient_import_service import ServiceRecipientImportService
from app.services.service_recipient_service import ServiceRecipientService


class CadastrosController(BaseController):
    """Controller da aba de cadastros."""

    def list_recipients(
        self,
        term: str = "",
        *,
        state: str = "",
        document_kind: str = "",
        limit: int = 500,
    ):
        if not any(
            str(value or "").strip()
            for value in (term, state, document_kind)
        ):
            return []
        return self.container.service_recipient_repository.list_all(
            term=term,
            state=state,
            document_kind=document_kind,
            limit=limit,
        )

    def get_recipient(self, recipient_id):
        return self.container.service_recipient_repository.find_by_id(recipient_id)

    def create_recipient(self, values: dict) -> int:
        normalized = ServiceRecipientService.normalize_values(values)
        errors = ServiceRecipientService.validate_values(normalized)
        if errors:
            raise ValueError("\n".join(errors))

        repository = self.container.service_recipient_repository
        if repository.find_by_code(normalized["code"]):
            raise ValueError("Já existe um tomador com este código.")

        return repository.create(normalized)

    def update_recipient(self, recipient_id: int, values: dict) -> None:
        repository = self.container.service_recipient_repository
        existing = repository.find_by_id(recipient_id)
        if existing is None:
            raise ValueError("Tomador não encontrado.")

        normalized = ServiceRecipientService.normalize_values(values)
        errors = ServiceRecipientService.validate_values(
            normalized,
            exclude_id=recipient_id,
        )
        if errors:
            raise ValueError("\n".join(errors))

        duplicate_code = repository.find_by_code(normalized["code"])
        if duplicate_code and duplicate_code.id != recipient_id:
            raise ValueError("Já existe um tomador com este código.")

        repository.update(recipient_id, normalized)

    def delete_recipient(self, recipient_id: int) -> None:
        repository = self.container.service_recipient_repository
        if not repository.exists(recipient_id):
            raise ValueError("Tomador não encontrado.")
        repository.delete(recipient_id)

    def import_recipients_from_spreadsheet(self, source=None) -> dict:
        import_service = ServiceRecipientImportService()
        raw_rows = import_service.load_rows(source=source)
        parsed_rows = import_service.parse_rows(raw_rows, validate=False)
        repository = self.container.service_recipient_repository

        stats = {"total": len(parsed_rows), "created": 0, "updated": 0}
        for values in parsed_rows:
            if not values.get("name") and values.get("document"):
                fallback_name = self._lookup_customer_name(values["document"])
                if fallback_name:
                    values["name"] = fallback_name

            errors = ServiceRecipientService.validate_values(values)
            if errors:
                raise ValueError(
                    f"Tomador {values.get('code') or 'sem código'} inválido: "
                    + "; ".join(errors)
                )

            _, action = repository.upsert(values)
            stats[action] += 1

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
