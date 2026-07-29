from datetime import datetime

from app.models import ServiceInvoiceRecord
from app.repositories.base_repository import BaseRepository
from app.services.invoice_status_resolver import (
    ISSUE_COMPLETED_VALUE,
    ISSUE_EMITTED_VALUE,
    ISSUE_NO_SAP_COST_VALUE,
    ISSUE_PENDING_VALUE,
    UPLOAD_COMPLETED_VALUE,
    is_upload_completed,
    resolve_persisted_issue_status,
)
from app.services.management_dimension_filter import append_dimension_filters
from app.services.management_search_parser import append_search_terms_filter, parse_search_terms
from app.services.management_status_filter import append_status_filter


class ServiceInvoiceRepository(BaseRepository):
    scoped = True

    """Repositório da gestão interna de NFS-e."""

    def __init__(self, db, sync_service=None, audit_service=None, tenant_context=None):
        super().__init__(db, tenant_context=tenant_context)
        self.table_name = "service_invoices"
        self.model = ServiceInvoiceRecord
        self.sync_service = sync_service
        self.audit_service = audit_service

    def _row_by_key(self, customer_invoice: str, transport_code: str = ""):
        rows = self.query(
            """
            SELECT *
            FROM service_invoices
            WHERE customer_invoice = ?
              AND transport_code = ?
              AND company_id = ?
              AND branch_id = ?
            """,
            (customer_invoice, transport_code or "", *self.scope_values()),
        )
        return dict(rows[0]) if rows else None

    def _row_by_id(self, record_id):
        rows = self.query(
            """
            SELECT *
            FROM service_invoices
            WHERE id = ?
              AND company_id = ?
              AND branch_id = ?
            """,
            (record_id, *self.scope_values()),
        )
        return dict(rows[0]) if rows else None

    def _audit(self, action, entity_id="", before=None, after=None, source="", metadata=None):
        if self.audit_service is None:
            return
        self.audit_service.log(
            action=action,
            entity_type=self.table_name,
            entity_id=str(entity_id or ""),
            before=before,
            after=after,
            source=source,
            metadata=metadata,
        )

    @staticmethod
    def _key_id(customer_invoice: str, transport_code: str = "") -> str:
        return f"{customer_invoice}|{transport_code or ''}"

    def upsert_from_request(self, request, source_file: str = ""):
        now = datetime.now().isoformat(timespec="seconds")
        before = self._row_by_key(request.customer_invoice, request.transport_code)
        self.execute(
            """
            INSERT INTO service_invoices
            (
                customer_invoice,
                customer_document,
                municipal_service,
                national_service,
                service_value,
                transport_code,
                description,
                source_row,
                source_file,
                issue_status,
                created_at,
                updated_at,
                company_id,
                branch_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pendente', ?, ?, ?, ?)
            ON CONFLICT(company_id, branch_id, customer_invoice, transport_code)
            DO UPDATE SET
                customer_document = excluded.customer_document,
                municipal_service = excluded.municipal_service,
                national_service = excluded.national_service,
                service_value = excluded.service_value,
                description = excluded.description,
                source_row = excluded.source_row,
                source_file = excluded.source_file,
                updated_at = excluded.updated_at
            """,
            (
                request.customer_invoice,
                request.customer_document,
                request.municipal_service,
                request.national_service,
                request.service_value,
                request.transport_code,
                request.description,
                request.source_row,
                source_file,
                now,
                now,
                self.company_id,
                self.branch_id,
            ),
        )
        self._queue_sync_by_key(request.customer_invoice, request.transport_code)
        self._audit(
            "upsert_from_request",
            self._key_id(request.customer_invoice, request.transport_code),
            before=before,
            after=self._row_by_key(request.customer_invoice, request.transport_code),
            source="service_invoice_repository",
        )

    def upsert_values(
        self,
        *,
        customer_invoice: str,
        customer_document: str = "",
        municipal_service: str = "",
        national_service: str = "",
        service_value: float = 0.0,
        transport_code: str = "",
        description: str = "",
        source_row: int | None = None,
        source_file: str = "",
        nfse_number: str = "",
        nfse_access_key: str = "",
        verification_code: str = "",
        issue_date=None,
        customer_invoice_issue_date=None,
        competence: str = "",
        provider_document: str = "",
        provider_name: str = "",
        customer_name: str = "",
        issue_status: str = "Pendente",
        issue_details: str = "",
        net_value: float = 0.0,
        iss_value: float = 0.0,
        center: str = "",
        vehicle_plate: str = "",
        model: str = "",
        management_group: str = "",
        management_tag: str = "",
        source_kind: str = "",
        xml_path: str = "",
        pdf_path: str = "",
        upload_status: str = "",
        payment_status: str = "",
    ):
        now = datetime.now().isoformat(timespec="seconds")
        before = self._row_by_key(customer_invoice, transport_code)
        self.execute(
            self._upsert_sql(),
            self._upsert_parameters(
                customer_invoice=customer_invoice,
                customer_document=customer_document,
                municipal_service=municipal_service,
                national_service=national_service,
                service_value=service_value,
                transport_code=transport_code,
                description=description,
                source_row=source_row,
                source_file=source_file,
                nfse_number=nfse_number,
                nfse_access_key=nfse_access_key,
                verification_code=verification_code,
                issue_date=issue_date,
                customer_invoice_issue_date=customer_invoice_issue_date,
                competence=competence,
                provider_document=provider_document,
                provider_name=provider_name,
                customer_name=customer_name,
                issue_status=issue_status,
                issue_details=issue_details,
                net_value=net_value,
                iss_value=iss_value,
                center=center,
                vehicle_plate=vehicle_plate,
                model=model,
                management_group=management_group,
                management_tag=management_tag,
                source_kind=source_kind,
                xml_path=xml_path,
                pdf_path=pdf_path,
                upload_status=upload_status,
                payment_status=payment_status,
                now=now,
            ),
        )
        self._queue_sync_by_key(customer_invoice, transport_code)
        self._audit(
            "upsert",
            self._key_id(customer_invoice, transport_code),
            before=before,
            after=self._row_by_key(customer_invoice, transport_code),
            source="service_invoice_repository",
        )

    def upsert_many_values(self, records):
        records = list(records or [])
        now = datetime.now().isoformat(timespec="seconds")
        before_by_key = {}
        if self.audit_service is not None:
            before_by_key = {
                self._key_id(record.get("customer_invoice", ""), record.get("transport_code", "")): self._row_by_key(
                    record.get("customer_invoice", ""),
                    record.get("transport_code", ""),
                )
                for record in records[:300]
            }
        parameters = [
            self._upsert_parameters(now=now, **record)
            for record in records
        ]
        if not parameters:
            return
        cursor = self.db.connection.cursor()
        cursor.executemany(self._upsert_sql(), parameters)
        self.db.connection.commit()
        for record in records:
            self._queue_sync_by_key(
                record.get("customer_invoice", ""),
                record.get("transport_code", ""),
                flush=False,
            )
            if self.audit_service is not None:
                key = self._key_id(record.get("customer_invoice", ""), record.get("transport_code", ""))
                self._audit(
                    "bulk_upsert",
                    key,
                    before=before_by_key.get(key),
                    after=self._row_by_key(record.get("customer_invoice", ""), record.get("transport_code", "")),
                    source="service_invoice_repository",
                    metadata={"batch_size": len(records)},
                )
        self._flush_sync_best_effort()

    def upsert_entrada_import_records(self, records):
        records = list(records or [])
        now = datetime.now().isoformat(timespec="seconds")
        before_by_key = {}
        if self.audit_service is not None:
            before_by_key = {
                self._key_id(record.get("customer_invoice", ""), record.get("transport_code", "")): self._row_by_key(
                    record.get("customer_invoice", ""),
                    record.get("transport_code", ""),
                )
                for record in records[:300]
            }
        parameters = [
            (
                record["customer_invoice"],
                record.get("transport_code", ""),
                record.get("source_row"),
                record.get("source_file", ""),
                record.get("issue_status", ISSUE_NO_SAP_COST_VALUE),
                record.get("source_kind", "Descarga/Entrada"),
                now,
                now,
                self.company_id,
                self.branch_id,
                ISSUE_EMITTED_VALUE,
            )
            for record in records
        ]
        if not parameters:
            return
        cursor = self.db.connection.cursor()
        cursor.executemany(self._entrada_import_upsert_sql(), parameters)
        self.db.connection.commit()
        for record in records:
            self._queue_sync_by_key(
                record.get("customer_invoice", ""),
                record.get("transport_code", ""),
                flush=False,
            )
            if self.audit_service is not None:
                key = self._key_id(record.get("customer_invoice", ""), record.get("transport_code", ""))
                self._audit(
                    "entrada_import_upsert",
                    key,
                    before=before_by_key.get(key),
                    after=self._row_by_key(record.get("customer_invoice", ""), record.get("transport_code", "")),
                    source="service_invoice_repository",
                    metadata={"batch_size": len(records)},
                )
        self._flush_sync_best_effort()

    def cleanup_entrada_imported_records(self) -> int:
        """Clear leftover junk fields on entrada rows that still have no SAP cost."""
        now = datetime.now().isoformat(timespec="seconds")
        cursor = self.db.connection.cursor()
        cursor.execute(
            """
            UPDATE service_invoices
            SET
                customer_document = '',
                customer_name = '',
                municipal_service = '',
                national_service = '',
                description = '',
                customer_invoice_issue_date = NULL,
                vehicle_plate = '',
                center = '',
                model = '',
                nfse_access_key = '',
                issue_status = ?,
                updated_at = ?
            WHERE source_kind = 'Descarga/Entrada'
              AND company_id = ?
              AND branch_id = ?
              AND COALESCE(service_value, 0) <= 0
              AND NULLIF(TRIM(nfse_number), '') IS NULL
            """,
            (ISSUE_NO_SAP_COST_VALUE, now, *self.scope_values()),
        )
        self.db.connection.commit()
        changed = cursor.rowcount
        if changed:
            self._queue_all_sync(flush=False)
            self._flush_sync_best_effort()
            self._audit(
                "cleanup_entrada_imported_records",
                "batch",
                source="service_invoice_repository",
                metadata={"changed": changed},
            )
        return changed

    def sync_issue_statuses(self) -> int:
        """Persist Emitida / Emissão Pendente / Sem custo SAP from nfse + valor."""
        now = datetime.now().isoformat(timespec="seconds")
        cursor = self.db.connection.cursor()
        total = 0
        cursor.execute(
            """
            UPDATE service_invoices
            SET issue_status = ?, updated_at = ?
            WHERE NULLIF(TRIM(nfse_number), '') IS NOT NULL
              AND company_id = ?
              AND branch_id = ?
              AND issue_status != ?
            """,
            (ISSUE_EMITTED_VALUE, now, *self.scope_values(), ISSUE_EMITTED_VALUE),
        )
        total += cursor.rowcount
        cursor.execute(
            """
            UPDATE service_invoices
            SET issue_status = ?, updated_at = ?
            WHERE NULLIF(TRIM(nfse_number), '') IS NULL
              AND company_id = ?
              AND branch_id = ?
              AND COALESCE(service_value, 0) > 0
              AND issue_status != ?
            """,
            (ISSUE_PENDING_VALUE, now, *self.scope_values(), ISSUE_PENDING_VALUE),
        )
        total += cursor.rowcount
        cursor.execute(
            """
            UPDATE service_invoices
            SET issue_status = ?, updated_at = ?
            WHERE NULLIF(TRIM(nfse_number), '') IS NULL
              AND company_id = ?
              AND branch_id = ?
              AND COALESCE(service_value, 0) <= 0
              AND issue_status != ?
            """,
            (ISSUE_NO_SAP_COST_VALUE, now, *self.scope_values(), ISSUE_NO_SAP_COST_VALUE),
        )
        total += cursor.rowcount
        self.db.connection.commit()
        if total:
            self._queue_all_sync(flush=False)
            self._flush_sync_best_effort()
            self._audit(
                "sync_issue_statuses",
                "batch",
                source="service_invoice_repository",
                metadata={"changed": total},
            )
        return total

    def sync_issue_status_from_nfse(self) -> int:
        return self.sync_issue_statuses()

    def delete_records_by_invoice_keys(self, keys: list[tuple[str, str]]) -> int:
        if not keys:
            return 0
        cursor = self.db.connection.cursor()
        deleted = 0
        for customer_invoice, transport_code in keys:
            before = self._row_by_key(customer_invoice, transport_code or "")
            self._queue_delete_by_key(customer_invoice, transport_code, flush=False)
            cursor.execute(
                """
                DELETE FROM service_invoices
                WHERE customer_invoice = ?
                  AND transport_code = ?
                  AND company_id = ?
                  AND branch_id = ?
                """,
                (customer_invoice, transport_code or "", *self.scope_values()),
            )
            deleted += cursor.rowcount
            if cursor.rowcount:
                self._audit(
                    "delete",
                    self._key_id(customer_invoice, transport_code),
                    before=before,
                    source="service_invoice_repository",
                )
        self.db.connection.commit()
        if deleted:
            self._flush_sync_best_effort()
        return deleted

    def delete_records_by_customer_invoices(self, customer_invoices: list[str]) -> int:
        """Delete all management rows for the given NF cliente numbers."""
        invoices = [
            str(value or "").strip()
            for value in customer_invoices
            if str(value or "").strip()
        ]
        if not invoices:
            return 0
        cursor = self.db.connection.cursor()
        deleted = 0
        rows_to_delete = self.query(
            f"""
            SELECT *
            FROM service_invoices
            WHERE customer_invoice IN ({", ".join("?" for _ in invoices)})
              AND company_id = ?
              AND branch_id = ?
            """,
            (*invoices, *self.scope_values()),
        )
        for row in rows_to_delete:
            self._queue_delete_by_key(row["customer_invoice"], row["transport_code"], flush=False)
        chunk_size = 400
        for offset in range(0, len(invoices), chunk_size):
            chunk = invoices[offset : offset + chunk_size]
            placeholders = ", ".join("?" for _ in chunk)
            cursor.execute(
                f"""
                DELETE FROM service_invoices
                WHERE customer_invoice IN ({placeholders})
                  AND company_id = ?
                  AND branch_id = ?
                """,
                (*chunk, *self.scope_values()),
            )
            deleted += cursor.rowcount
        self.db.connection.commit()
        if deleted:
            self._flush_sync_best_effort()
            for row in rows_to_delete:
                self._audit(
                    "delete_by_customer_invoice",
                    self._key_id(row["customer_invoice"], row["transport_code"]),
                    before=dict(row),
                    source="service_invoice_repository",
                )
        return deleted

    def _entrada_import_upsert_sql(self):
        return """
            INSERT INTO service_invoices
            (
                customer_invoice,
                transport_code,
                source_row,
                source_file,
                issue_status,
                source_kind,
                created_at,
                updated_at,
                company_id,
                branch_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(company_id, branch_id, customer_invoice, transport_code)
            DO UPDATE SET
                source_row = COALESCE(excluded.source_row, source_row),
                source_file = COALESCE(NULLIF(excluded.source_file, ''), source_file),
                source_kind = COALESCE(NULLIF(excluded.source_kind, ''), source_kind),
                customer_document = '',
                customer_name = '',
                municipal_service = '',
                national_service = '',
                service_value = 0,
                description = '',
                customer_invoice_issue_date = NULL,
                vehicle_plate = '',
                center = '',
                model = '',
                nfse_access_key = '',
                issue_status = CASE
                    WHEN NULLIF(TRIM(nfse_number), '') IS NOT NULL THEN ?
                    ELSE excluded.issue_status
                END,
                updated_at = excluded.updated_at
            """

    def _upsert_sql(self):
        return """
            INSERT INTO service_invoices
            (
                customer_invoice,
                customer_document,
                municipal_service,
                national_service,
                service_value,
                transport_code,
                description,
                source_row,
                source_file,
                nfse_number,
                nfse_access_key,
                verification_code,
                issue_date,
                customer_invoice_issue_date,
                competence,
                provider_document,
                provider_name,
                customer_name,
                issue_status,
                issue_details,
                net_value,
                iss_value,
                center,
                vehicle_plate,
                model,
                management_group,
                management_tag,
                source_kind,
                xml_path,
                pdf_path,
                upload_status,
                payment_status,
                created_at,
                updated_at,
                company_id,
                branch_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(company_id, branch_id, customer_invoice, transport_code)
            DO UPDATE SET
                customer_document = COALESCE(NULLIF(excluded.customer_document, ''), customer_document),
                municipal_service = COALESCE(NULLIF(excluded.municipal_service, ''), municipal_service),
                national_service = COALESCE(NULLIF(excluded.national_service, ''), national_service),
                service_value = CASE
                    WHEN excluded.service_value > 0 THEN excluded.service_value
                    ELSE service_value
                END,
                description = COALESCE(NULLIF(excluded.description, ''), description),
                source_row = COALESCE(excluded.source_row, source_row),
                source_file = COALESCE(NULLIF(excluded.source_file, ''), source_file),
                nfse_number = COALESCE(NULLIF(excluded.nfse_number, ''), nfse_number),
                nfse_access_key = COALESCE(NULLIF(excluded.nfse_access_key, ''), nfse_access_key),
                verification_code = COALESCE(NULLIF(excluded.verification_code, ''), verification_code),
                issue_date = COALESCE(excluded.issue_date, issue_date),
                customer_invoice_issue_date = COALESCE(excluded.customer_invoice_issue_date, customer_invoice_issue_date),
                competence = COALESCE(NULLIF(excluded.competence, ''), competence),
                provider_document = COALESCE(NULLIF(excluded.provider_document, ''), provider_document),
                provider_name = COALESCE(NULLIF(excluded.provider_name, ''), provider_name),
                customer_name = COALESCE(NULLIF(excluded.customer_name, ''), customer_name),
                issue_status = COALESCE(NULLIF(excluded.issue_status, ''), issue_status),
                issue_details = COALESCE(NULLIF(excluded.issue_details, ''), issue_details),
                net_value = CASE WHEN excluded.net_value > 0 THEN excluded.net_value ELSE net_value END,
                iss_value = CASE WHEN excluded.iss_value > 0 THEN excluded.iss_value ELSE iss_value END,
                center = COALESCE(NULLIF(excluded.center, ''), center),
                vehicle_plate = COALESCE(NULLIF(excluded.vehicle_plate, ''), vehicle_plate),
                model = COALESCE(NULLIF(excluded.model, ''), model),
                management_group = COALESCE(NULLIF(excluded.management_group, ''), management_group),
                management_tag = COALESCE(NULLIF(excluded.management_tag, ''), management_tag),
                source_kind = COALESCE(NULLIF(excluded.source_kind, ''), source_kind),
                xml_path = COALESCE(NULLIF(excluded.xml_path, ''), xml_path),
                pdf_path = COALESCE(NULLIF(excluded.pdf_path, ''), pdf_path),
                upload_status = COALESCE(NULLIF(excluded.upload_status, ''), upload_status),
                payment_status = COALESCE(NULLIF(excluded.payment_status, ''), payment_status),
                updated_at = excluded.updated_at
            """

    def _upsert_parameters(
        self,
        *,
        customer_invoice,
        customer_document="",
        municipal_service="",
        national_service="",
        service_value=0.0,
        transport_code="",
        description="",
        source_row=None,
        source_file="",
        nfse_number="",
        nfse_access_key="",
        verification_code="",
        issue_date=None,
        customer_invoice_issue_date=None,
        competence="",
        provider_document="",
        provider_name="",
        customer_name="",
        issue_status="Pendente",
        issue_details="",
        net_value=0.0,
        iss_value=0.0,
        center="",
        vehicle_plate="",
        model="",
        management_group="",
        management_tag="",
        source_kind="",
        xml_path="",
        pdf_path="",
        upload_status="",
        payment_status="",
        now=None,
    ):
        now = now or datetime.now().isoformat(timespec="seconds")
        return (
            customer_invoice,
            customer_document,
            municipal_service,
            national_service,
            service_value,
            transport_code,
            description,
            source_row,
            source_file,
            nfse_number,
            nfse_access_key,
            verification_code,
            issue_date.isoformat() if hasattr(issue_date, "isoformat") else issue_date,
            customer_invoice_issue_date.isoformat() if hasattr(customer_invoice_issue_date, "isoformat") else customer_invoice_issue_date,
            competence,
            provider_document,
            provider_name,
            customer_name,
            issue_status,
            issue_details,
            net_value,
            iss_value,
            center,
            vehicle_plate,
            model,
            management_group,
            management_tag,
            source_kind,
            xml_path,
            pdf_path,
            upload_status,
            payment_status,
            now,
            now,
            self.company_id,
            self.branch_id,
        )

    def update_issue_result(self, request, result):
        now = datetime.now().isoformat(timespec="seconds")
        before = self._row_by_key(request.customer_invoice, request.transport_code)
        nfse_number = str(result.get("nfse_number", "") or "").strip()
        access_key = str(result.get("nfse_access_key", "") or "").strip()
        xml_path = str(result.get("xml_path", "") or "").strip()
        status = str(result.get("status", "") or "").strip()
        if status == "Emitida" or nfse_number or access_key:
            status = ISSUE_EMITTED_VALUE
        self.execute(
            """
            UPDATE service_invoices
            SET
                nfse_number = COALESCE(NULLIF(?, ''), nfse_number),
                nfse_access_key = COALESCE(NULLIF(?, ''), nfse_access_key),
                xml_path = COALESCE(NULLIF(?, ''), xml_path),
                issue_status = ?,
                issue_details = ?,
                updated_at = ?
            WHERE customer_invoice = ?
              AND transport_code = ?
              AND company_id = ?
              AND branch_id = ?
            """,
            (
                nfse_number,
                access_key,
                xml_path,
                status,
                result.get("details", ""),
                now,
                request.customer_invoice,
                request.transport_code,
                *self.scope_values(),
            ),
        )
        self._queue_sync_by_key(request.customer_invoice, request.transport_code)
        self._audit(
            "update_issue_result",
            self._key_id(request.customer_invoice, request.transport_code),
            before=before,
            after=self._row_by_key(request.customer_invoice, request.transport_code),
            source="service_invoice_repository",
        )

    def update_download_result(self, result):
        customer_invoice = result.get("customer_invoice", "")
        if not customer_invoice:
            return
        now = datetime.now().isoformat(timespec="seconds")
        before_rows = [
            dict(row)
            for row in self.query(
                """
                SELECT *
                FROM service_invoices
                WHERE customer_invoice = ?
                  AND company_id = ?
                  AND branch_id = ?
                """,
                (customer_invoice, *self.scope_values()),
            )
        ]
        self.execute(
            """
            UPDATE service_invoices
            SET
                nfse_number = COALESCE(NULLIF(?, ''), nfse_number),
                nfse_access_key = COALESCE(NULLIF(?, ''), nfse_access_key),
                xml_path = COALESCE(NULLIF(?, ''), xml_path),
                pdf_path = COALESCE(NULLIF(?, ''), pdf_path),
                upload_status = COALESCE(NULLIF(?, ''), upload_status),
                updated_at = ?
            WHERE customer_invoice = ?
              AND company_id = ?
              AND branch_id = ?
            """,
            (
                result.get("number", ""),
                result.get("access_key", ""),
                result.get("xml_path", ""),
                result.get("pdf_path", ""),
                result.get("upload_status", ""),
                now,
                customer_invoice,
                *self.scope_values(),
            ),
        )
        self._queue_sync_by_invoice(customer_invoice)
        after_rows = [
            dict(row)
            for row in self.query(
                """
                SELECT *
                FROM service_invoices
                WHERE customer_invoice = ?
                  AND company_id = ?
                  AND branch_id = ?
                """,
                (customer_invoice, *self.scope_values()),
            )
        ]
        self._audit(
            "update_download_result",
            customer_invoice,
            before=before_rows,
            after=after_rows,
            source="service_invoice_repository",
        )

    def update_upload_status(self, record_id, upload_status, details=""):
        if not record_id:
            return
        now = datetime.now().isoformat(timespec="seconds")
        before = self._row_by_id(record_id)
        if details:
            self.execute(
                """
                UPDATE service_invoices
                SET
                    upload_status = ?,
                    issue_details = ?,
                    updated_at = ?
                WHERE id = ?
                  AND company_id = ?
                  AND branch_id = ?
                """,
                (upload_status, details, now, record_id, *self.scope_values()),
            )
            self._queue_sync_by_id(record_id)
            self._audit(
                "update_upload_status",
                record_id,
                before=before,
                after=self._row_by_id(record_id),
                source="service_invoice_repository",
            )
            return
        self.execute(
            """
            UPDATE service_invoices
            SET
                upload_status = ?,
                updated_at = ?
            WHERE id = ?
              AND company_id = ?
              AND branch_id = ?
            """,
            (upload_status, now, record_id, *self.scope_values()),
        )
        self._queue_sync_by_id(record_id)
        self._audit(
            "update_upload_status",
            record_id,
            before=before,
            after=self._row_by_id(record_id),
            source="service_invoice_repository",
        )

    def update_management_fields(self, record_id, values):
        if not record_id:
            return
        before = self._row_by_id(record_id)
        allowed = {
            "customer_invoice",
            "customer_invoice_issue_date",
            "nfse_number",
            "nfse_access_key",
            "issue_date",
            "verification_code",
            "customer_document",
            "customer_name",
            "municipal_service",
            "national_service",
            "service_value",
            "net_value",
            "iss_value",
            "transport_code",
            "center",
            "vehicle_plate",
            "model",
            "management_group",
            "management_tag",
            "description",
            "xml_path",
            "pdf_path",
            "upload_status",
            "payment_status",
            "issue_details",
        }
        assignments = []
        parameters = []
        for key, value in values.items():
            if key not in allowed:
                continue
            assignments.append(f"{key} = ?")
            parameters.append(value.isoformat() if hasattr(value, "isoformat") else value)
        if not assignments:
            return
        assignments.append("updated_at = ?")
        parameters.append(datetime.now().isoformat(timespec="seconds"))
        parameters.append(record_id)
        parameters.extend(self.scope_values())
        self.execute(
            f"""
            UPDATE service_invoices
            SET {", ".join(assignments)}
            WHERE id = ?
              AND company_id = ?
              AND branch_id = ?
            """,
            tuple(parameters),
        )
        self._queue_sync_by_id(record_id)
        self._audit(
            "update_management_fields",
            record_id,
            before=before,
            after=self._row_by_id(record_id),
            source="service_invoice_repository",
            metadata={"fields": sorted(values.keys())},
        )

    def apply_payment_status_from_pending(self, pending_numbers):
        now = datetime.now().isoformat(timespec="seconds")
        pending = [
            self._normalize_nfse_number(number)
            for number in (pending_numbers or [])
            if self._normalize_nfse_number(number)
        ]
        pending_set = set(pending)

        if pending_set:
            placeholders = ", ".join("?" * len(pending_set))
            self.execute(
                f"""
                UPDATE service_invoices
                SET payment_status = 'Pendente', updated_at = ?
                WHERE CAST(NULLIF(TRIM(nfse_number), '') AS INTEGER) IN ({placeholders})
                  AND company_id = ?
                  AND branch_id = ?
                """,
                (now, *sorted(pending_set, key=int), *self.scope_values()),
            )
            self.execute(
                f"""
                UPDATE service_invoices
                SET payment_status = 'Pago', updated_at = ?
                WHERE NULLIF(TRIM(nfse_number), '') IS NOT NULL
                  AND CAST(NULLIF(TRIM(nfse_number), '') AS INTEGER) NOT IN ({placeholders})
                  AND company_id = ?
                  AND branch_id = ?
                """,
                (now, *sorted(pending_set, key=int), *self.scope_values()),
            )
        else:
            self.execute(
                """
                UPDATE service_invoices
                SET payment_status = 'Pago', updated_at = ?
                WHERE NULLIF(TRIM(nfse_number), '') IS NOT NULL
                  AND company_id = ?
                  AND branch_id = ?
                """,
                (now, *self.scope_values()),
            )

        rows = self.query(
            """
            SELECT
                SUM(
                    CASE
                        WHEN NULLIF(TRIM(nfse_number), '') IS NOT NULL
                         AND LOWER(TRIM(COALESCE(payment_status, ''))) = 'pendente'
                        THEN 1 ELSE 0
                    END
                ) AS pending_count,
                SUM(
                    CASE
                        WHEN NULLIF(TRIM(nfse_number), '') IS NOT NULL
                         AND LOWER(TRIM(COALESCE(payment_status, ''))) = 'pago'
                        THEN 1 ELSE 0
                    END
                ) AS paid_count,
                SUM(
                    CASE
                        WHEN NULLIF(TRIM(nfse_number), '') IS NULL
                        THEN 1 ELSE 0
                    END
                ) AS without_nfse_count
            FROM service_invoices
            WHERE company_id = ?
              AND branch_id = ?
            """
            ,
            self.scope_values(),
        )[0]
        self._queue_all_sync(flush=False)
        self._flush_sync_best_effort()
        summary = {
            "pending_in_spreadsheet": len(pending_set),
            "marked_pending": rows["pending_count"] or 0,
            "marked_paid": rows["paid_count"] or 0,
            "without_nfse": rows["without_nfse_count"] or 0,
        }
        self._audit(
            "apply_payment_status_from_pending",
            "batch",
            source="service_invoice_repository",
            metadata=summary,
        )
        return summary

    def apply_upload_status_from_sap(self, rows, recipient_repository=None):
        updated = 0
        already_completed = 0
        not_found = 0
        matched = 0
        tomador_not_found = 0
        fields_updated = 0
        now = datetime.now().isoformat(timespec="seconds")

        for row in rows:
            payload = self._sap_row_payload(row)
            customer_invoice = payload["customer_invoice"]
            transport_code = payload["transport_code"]
            nfse_number = payload["nfse_number"]
            upload_completed = payload["upload_completed"]

            if not customer_invoice:
                continue

            matches = self._find_records_for_sap_upload(customer_invoice, transport_code)
            if not matches:
                not_found += 1
                continue

            matched += 1

            customer_name = ""
            customer_document = ""
            center = payload["center"]
            if center:
                relationship = self._find_relationship_by_code(recipient_repository, center)
                if relationship is None:
                    tomador_not_found += 1
                else:
                    customer_name = self._relationship_value(relationship, "name")
                    customer_document = self._relationship_value(relationship, "document")

            for record in matches:
                before = self._row_by_id(record.id)
                upload_already_done = (
                    upload_completed
                    and is_upload_completed(record.upload_status)
                    and record.nfse_number == nfse_number
                    and resolve_persisted_issue_status(
                        nfse_number=record.nfse_number,
                        issue_status=record.issue_status,
                    )
                    == ISSUE_COMPLETED_VALUE
                )
                if upload_already_done and not self._sap_fields_need_update(record, payload, customer_name, customer_document):
                    already_completed += 1
                    continue

                effective_transport_code = transport_code
                if self._transport_update_would_conflict(record, transport_code):
                    effective_transport_code = ""

                self.execute(
                    """
                    UPDATE service_invoices
                    SET
                        customer_invoice_issue_date = COALESCE(?, customer_invoice_issue_date),
                        center = COALESCE(NULLIF(?, ''), center),
                        customer_name = CASE
                            WHEN NULLIF(?, '') IS NOT NULL THEN ?
                            ELSE customer_name
                        END,
                        customer_document = CASE
                            WHEN NULLIF(?, '') IS NOT NULL THEN ?
                            ELSE customer_document
                        END,
                        service_value = CASE
                            WHEN ? > 0 THEN ?
                            ELSE service_value
                        END,
                        transport_code = COALESCE(NULLIF(?, ''), transport_code),
                        municipal_service = COALESCE(NULLIF(?, ''), municipal_service),
                        national_service = COALESCE(NULLIF(?, ''), national_service),
                        description = COALESCE(NULLIF(?, ''), description),
                        nfse_number = COALESCE(NULLIF(?, ''), nfse_number),
                        upload_status = CASE
                            WHEN ? THEN ?
                            ELSE upload_status
                        END,
                        issue_status = CASE
                            WHEN NULLIF(TRIM(COALESCE(?, nfse_number)), '') IS NOT NULL
                            THEN ?
                            WHEN ? > 0 OR COALESCE(service_value, 0) > 0
                            THEN ?
                            ELSE ?
                        END,
                        updated_at = ?
                    WHERE id = ?
                      AND company_id = ?
                      AND branch_id = ?
                    """,
                    (
                        payload["customer_invoice_issue_date"],
                        center,
                        customer_name,
                        customer_name,
                        customer_document,
                        customer_document,
                        payload["service_value"],
                        payload["service_value"],
                        effective_transport_code,
                        payload["municipal_service"],
                        payload["national_service"],
                        payload["description"],
                        nfse_number,
                        upload_completed,
                        UPLOAD_COMPLETED_VALUE,
                        nfse_number,
                        ISSUE_EMITTED_VALUE,
                        payload["service_value"],
                        ISSUE_PENDING_VALUE,
                        ISSUE_NO_SAP_COST_VALUE,
                        now,
                        record.id,
                        *self.scope_values(),
                    ),
                )
                updated += 1
                fields_updated += 1
                self._audit(
                    "apply_upload_status_from_sap",
                    record.id,
                    before=before,
                    after=self._row_by_id(record.id),
                    source="service_invoice_repository",
                    metadata={
                        "customer_invoice": customer_invoice,
                        "transport_code": transport_code,
                    },
                )

        if updated:
            self._queue_all_sync(flush=False)
            self._flush_sync_best_effort()

        summary = {
            "upload_completed_rows": sum(
                1 for row in rows if self._sap_row_payload(row)["upload_completed"]
            ),
            "updated": updated,
            "fields_updated": fields_updated,
            "matched": matched,
            "already_completed": already_completed,
            "not_found": not_found,
            "tomador_not_found": tomador_not_found,
        }
        if updated or not_found or tomador_not_found:
            self._audit(
                "apply_upload_status_from_sap_summary",
                "batch",
                source="service_invoice_repository",
                metadata=summary,
            )
        return summary

    @staticmethod
    def _find_relationship_by_code(repository, code: str):
        if repository is None:
            return None
        if hasattr(repository, "find_by_code"):
            return repository.find_by_code(code)
        if hasattr(repository, "find_by_field"):
            return repository.find_by_field("erp_parties", "code", str(code or "").strip().upper())
        return None

    @staticmethod
    def _relationship_value(relationship, field: str) -> str:
        if isinstance(relationship, dict):
            return str(relationship.get(field) or "").strip()
        return str(getattr(relationship, field, "") or "").strip()

    @staticmethod
    def _sap_row_payload(row):
        if hasattr(row, "customer_invoice"):
            issue_date = row.customer_invoice_issue_date
            return {
                "customer_invoice": ServiceInvoiceRepository._normalize_document_number(
                    row.customer_invoice
                ),
                "transport_code": ServiceInvoiceRepository._normalize_document_number(
                    row.transport_code
                ),
                "nfse_number": ServiceInvoiceRepository._normalize_nfse_number(
                    row.nfse_number
                ),
                "upload_completed": bool(row.upload_completed),
                "customer_invoice_issue_date": (
                    issue_date.isoformat() if issue_date is not None else None
                ),
                "center": str(row.center or "").strip(),
                "service_value": float(row.service_value or 0),
                "municipal_service": str(row.municipal_service or "").strip(),
                "national_service": str(row.national_service or "").strip(),
                "description": str(row.description or "").strip(),
            }

        issue_date = row.get("customer_invoice_issue_date")
        if hasattr(issue_date, "isoformat"):
            issue_date = issue_date.isoformat()
        return {
            "customer_invoice": ServiceInvoiceRepository._normalize_document_number(
                row.get("customer_invoice", "")
            ),
            "transport_code": ServiceInvoiceRepository._normalize_document_number(
                row.get("transport_code", "")
            ),
            "nfse_number": ServiceInvoiceRepository._normalize_nfse_number(
                row.get("nfse_number", "")
            ),
            "upload_completed": bool(row.get("upload_completed")),
            "customer_invoice_issue_date": issue_date,
            "center": str(row.get("center", "") or "").strip(),
            "service_value": float(row.get("service_value") or 0),
            "municipal_service": str(row.get("municipal_service", "") or "").strip(),
            "national_service": str(row.get("national_service", "") or "").strip(),
            "description": str(row.get("description", "") or "").strip(),
        }

    @staticmethod
    def _sap_fields_need_update(record, payload, customer_name, customer_document):
        issue_date = payload["customer_invoice_issue_date"]
        if issue_date:
            record_date = record.customer_invoice_issue_date
            record_iso = record_date.isoformat() if record_date is not None else None
            if record_iso != issue_date:
                return True
        if payload["center"] and record.center != payload["center"]:
            return True
        if customer_name and record.customer_name != customer_name:
            return True
        if customer_document and record.customer_document != customer_document:
            return True
        if payload["service_value"] > 0 and record.service_value != payload["service_value"]:
            return True
        if payload["transport_code"] and not ServiceInvoiceRepository._transport_codes_match(
            record.transport_code,
            payload["transport_code"],
        ):
            return True
        if payload["municipal_service"] and record.municipal_service != payload["municipal_service"]:
            return True
        if payload["national_service"] and record.national_service != payload["national_service"]:
            return True
        if payload["description"] and record.description != payload["description"]:
            return True
        return False

    def _find_records_for_sap_upload(self, customer_invoice, transport_code=""):
        invoice_matches = self._find_records_by_customer_invoice(customer_invoice)
        if not invoice_matches:
            return []

        if not transport_code:
            return invoice_matches

        transport_matches = [
            record
            for record in invoice_matches
            if self._transport_codes_match(record.transport_code, transport_code)
        ]
        if transport_matches:
            return transport_matches

        if len(invoice_matches) == 1:
            return invoice_matches

        empty_transport_matches = [
            record
            for record in invoice_matches
            if not str(record.transport_code or "").strip()
        ]
        if len(empty_transport_matches) == 1:
            return empty_transport_matches

        incomplete_entrada_matches = [
            record
            for record in invoice_matches
            if self._sap_record_is_incomplete(record)
            and str(record.source_kind or "").strip() == "Descarga/Entrada"
        ]
        if len(incomplete_entrada_matches) == 1:
            return incomplete_entrada_matches

        return []

    def _transport_update_would_conflict(self, record, sap_transport) -> bool:
        record_code = self._normalize_document_number(record.transport_code)
        sap_code = self._normalize_document_number(sap_transport)
        if not sap_code or record_code == sap_code:
            return False
        rows = self.query(
            """
            SELECT 1
            FROM service_invoices
            WHERE customer_invoice = ?
              AND transport_code = ?
              AND id != ?
              AND company_id = ?
              AND branch_id = ?
            LIMIT 1
            """,
            (record.customer_invoice, sap_transport, record.id, *self.scope_values()),
        )
        return bool(rows)

    @staticmethod
    def _transport_codes_match(record_transport, sap_transport) -> bool:
        record_code = ServiceInvoiceRepository._normalize_document_number(record_transport)
        sap_code = ServiceInvoiceRepository._normalize_document_number(sap_transport)
        if not sap_code:
            return not record_code
        if record_code == sap_code:
            return True
        if len(record_code) > len(sap_code) >= 10 and record_code.endswith(sap_code):
            return True
        return False

    @staticmethod
    def _sap_record_is_incomplete(record) -> bool:
        if not str(record.center or "").strip():
            return True
        if float(record.service_value or 0) <= 0:
            return True
        if not str(record.customer_name or "").strip() and not str(
            record.customer_document or ""
        ).strip():
            return True
        return False

    def _find_records_by_customer_invoice(self, customer_invoice):
        rows = self.query(
            """
            SELECT *
            FROM service_invoices
            WHERE CAST(NULLIF(TRIM(customer_invoice), '') AS INTEGER) = ?
              AND company_id = ?
              AND branch_id = ?
            """,
            (int(customer_invoice), *self.scope_values()),
        )
        return [ServiceInvoiceRecord.from_row(row) for row in rows]

    @staticmethod
    def _normalize_document_number(value):
        digits = "".join(char for char in str(value or "") if char.isdigit())
        if not digits:
            return ""
        return str(int(digits))

    @staticmethod
    def _normalize_nfse_number(value):
        digits = "".join(char for char in str(value or "") if char.isdigit())
        if not digits:
            return ""
        return str(int(digits))

    def dashboard_statistics(self):
        from app.services.dashboard_status_counts import STATUS_COUNT_QUERIES

        status_select = ",\n".join(
            f"COALESCE(SUM(CASE WHEN {condition} THEN 1 ELSE 0 END), 0) AS {key}"
            for key, condition in STATUS_COUNT_QUERIES.items()
        )

        row = self.query(
            f"""
            SELECT
                COUNT(*) AS total,
                COALESCE(SUM(
                    CASE
                        WHEN DATE(updated_at) = DATE('now', 'localtime')
                        THEN 1 ELSE 0
                    END
                ), 0) AS updated_today,
                {status_select}
            FROM service_invoices
            WHERE company_id = ?
              AND branch_id = ?
            """
            ,
            self.scope_values(),
        )[0]

        by_status = {
            key: row[key]
            for key in STATUS_COUNT_QUERIES
        }

        by_model = [
            {
                "model": row["model"] or "(sem modelo)",
                "count": row["count"],
            }
            for row in self.query(
                """
                SELECT
                    TRIM(model) AS model,
                    COUNT(*) AS count
                FROM service_invoices
                WHERE company_id = ?
                  AND branch_id = ?
                GROUP BY TRIM(model)
                ORDER BY count DESC,
                    CASE WHEN NULLIF(TRIM(model), '') IS NULL THEN 1 ELSE 0 END,
                    model ASC
                LIMIT 8
                """,
                self.scope_values(),
            )
        ]

        by_group = [
            {
                "management_group": row["management_group"] or "(sem grupo)",
                "count": row["count"],
            }
            for row in self.query(
                """
                SELECT
                    TRIM(management_group) AS management_group,
                    COUNT(*) AS count
                FROM service_invoices
                WHERE company_id = ?
                  AND branch_id = ?
                GROUP BY TRIM(management_group)
                HAVING NULLIF(TRIM(management_group), '') IS NOT NULL
                ORDER BY count DESC, management_group ASC
                LIMIT 6
                """,
                self.scope_values(),
            )
        ]

        return {
            "total": row["total"],
            "updated_today": row["updated_today"],
            "by_status": by_status,
            "by_model": by_model,
            "by_group": by_group,
        }

    def last(self, limit=1000):
        rows = self.query(
            """
            SELECT *
            FROM service_invoices
            WHERE company_id = ?
              AND branch_id = ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (*self.scope_values(), limit),
        )
        return [ServiceInvoiceRecord.from_row(row) for row in rows]

    def filter_records(self, filters=None, limit=1000):
        filters = filters or {}
        where = []
        parameters = []
        self.append_scope(where, parameters)

        search_terms = filters.get("search_terms")
        if search_terms is None:
            search_terms = parse_search_terms(filters.get("term") or "")
        append_search_terms_filter(where, parameters, search_terms)

        self._append_numeric_range(
            where,
            parameters,
            "nfse_number",
            filters.get("nfse_number_start"),
            filters.get("nfse_number_end"),
        )
        self._append_numeric_range(
            where,
            parameters,
            "customer_invoice",
            filters.get("customer_invoice_start"),
            filters.get("customer_invoice_end"),
        )
        self._append_date_range(
            where,
            parameters,
            "issue_date",
            filters.get("issue_date_start"),
            filters.get("issue_date_end"),
        )
        self._append_date_range(
            where,
            parameters,
            "customer_invoice_issue_date",
            filters.get("customer_invoice_issue_date_start"),
            filters.get("customer_invoice_issue_date_end"),
        )
        append_status_filter(where, filters.get("status"))
        append_dimension_filters(where, parameters, filters)

        sql = """
            SELECT *
            FROM service_invoices
        """
        sql += "\nWHERE " + "\n  AND ".join(where)
        sql += "\nORDER BY id DESC\nLIMIT ?"
        parameters.append(limit)
        rows = self.query(sql, tuple(parameters))
        return [ServiceInvoiceRecord.from_row(row) for row in rows]

    def search(self, term="", limit=1000):
        term = f"%{term.strip()}%"
        rows = self.query(
            """
            SELECT *
            FROM service_invoices
            WHERE company_id = ?
              AND branch_id = ?
              AND (
                   customer_invoice LIKE ?
                OR nfse_number LIKE ?
                OR nfse_access_key LIKE ?
                OR transport_code LIKE ?
                OR customer_document LIKE ?
                OR vehicle_plate LIKE ?
                OR management_group LIKE ?
                OR management_tag LIKE ?
              )
            ORDER BY id DESC
            LIMIT ?
            """,
            (*self.scope_values(), term, term, term, term, term, term, term, term, limit),
        )
        return [ServiceInvoiceRecord.from_row(row) for row in rows]

    @staticmethod
    def _append_numeric_range(where, parameters, column, start, end):
        start_digits = ServiceInvoiceRepository._digits(start)
        end_digits = ServiceInvoiceRepository._digits(end)
        if start_digits:
            where.append(f"CAST(NULLIF({column}, '') AS INTEGER) >= ?")
            parameters.append(int(start_digits))
        if end_digits:
            where.append(f"CAST(NULLIF({column}, '') AS INTEGER) <= ?")
            parameters.append(int(end_digits))

    @staticmethod
    def _append_date_range(where, parameters, column, start, end):
        if start:
            where.append(f"date({column}) >= date(?)")
            parameters.append(start.isoformat() if hasattr(start, "isoformat") else start)
        if end:
            where.append(f"date({column}) <= date(?)")
            parameters.append(end.isoformat() if hasattr(end, "isoformat") else end)

    @staticmethod
    def _digits(value):
        return "".join(char for char in str(value or "") if char.isdigit())

    def _queue_sync_by_key(self, customer_invoice, transport_code="", *, flush=False):
        if self.sync_service is None:
            return
        try:
            key = self.sync_service.sync_key(customer_invoice, transport_code)
            self.sync_service.enqueue_key(key)
            if flush:
                self._flush_sync_best_effort()
        except Exception:
            return

    def _queue_delete_by_key(self, customer_invoice, transport_code="", *, flush=False):
        if self.sync_service is None:
            return
        try:
            key = self.sync_service.sync_key(customer_invoice, transport_code)
            self.sync_service.enqueue_key(key, operation="delete")
            if flush:
                self._flush_sync_best_effort()
        except Exception:
            return

    def _queue_sync_by_id(self, record_id, *, flush=False):
        if self.sync_service is None:
            return
        try:
            self.sync_service.enqueue_records_by_ids([int(record_id)])
            if flush:
                self._flush_sync_best_effort()
        except Exception:
            return

    def _queue_sync_by_invoice(self, customer_invoice, *, flush=False):
        if self.sync_service is None:
            return
        try:
            rows = self.query(
                """
                SELECT id
                FROM service_invoices
                WHERE customer_invoice = ?
                  AND company_id = ?
                  AND branch_id = ?
                """,
                (customer_invoice, *self.scope_values()),
            )
            self.sync_service.enqueue_records_by_ids([row["id"] for row in rows])
            if flush:
                self._flush_sync_best_effort()
        except Exception:
            return

    def _queue_all_sync(self, *, flush=False):
        if self.sync_service is None:
            return
        try:
            self.sync_service.enqueue_all()
            if flush:
                self._flush_sync_best_effort()
        except Exception:
            return

    def _flush_sync_best_effort(self):
        if self.sync_service is None:
            return
        try:
            self.sync_service.flush_pending()
        except Exception:
            return
