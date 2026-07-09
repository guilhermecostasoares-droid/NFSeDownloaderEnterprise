from datetime import datetime

from app.models import ServiceInvoiceRecord
from app.repositories.base_repository import BaseRepository


class ServiceInvoiceRepository(BaseRepository):
    """Repositório da gestão interna de NFS-e."""

    def __init__(self, db):
        super().__init__(db)
        self.table_name = "service_invoices"
        self.model = ServiceInvoiceRecord

    def upsert_from_request(self, request, source_file: str = ""):
        now = datetime.now().isoformat(timespec="seconds")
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
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'Pendente', ?, ?)
            ON CONFLICT(customer_invoice, transport_code)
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
            ),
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
    ):
        now = datetime.now().isoformat(timespec="seconds")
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
                now=now,
            ),
        )

    def upsert_many_values(self, records):
        now = datetime.now().isoformat(timespec="seconds")
        parameters = [
            self._upsert_parameters(now=now, **record)
            for record in records
        ]
        if not parameters:
            return
        cursor = self.db.connection.cursor()
        cursor.executemany(self._upsert_sql(), parameters)
        self.db.connection.commit()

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
                created_at,
                updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(customer_invoice, transport_code)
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
            now,
            now,
        )

    def update_issue_result(self, request, result):
        now = datetime.now().isoformat(timespec="seconds")
        self.execute(
            """
            UPDATE service_invoices
            SET
                nfse_number = ?,
                issue_status = ?,
                issue_details = ?,
                updated_at = ?
            WHERE customer_invoice = ?
              AND transport_code = ?
            """,
            (
                result.get("nfse_number", ""),
                result.get("status", ""),
                result.get("details", ""),
                now,
                request.customer_invoice,
                request.transport_code,
            ),
        )

    def update_download_result(self, result):
        customer_invoice = result.get("customer_invoice", "")
        if not customer_invoice:
            return
        now = datetime.now().isoformat(timespec="seconds")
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
            """,
            (
                result.get("number", ""),
                result.get("access_key", ""),
                result.get("xml_path", ""),
                result.get("pdf_path", ""),
                result.get("upload_status", ""),
                now,
                customer_invoice,
            ),
        )

    def update_upload_status(self, record_id, upload_status, details=""):
        if not record_id:
            return
        now = datetime.now().isoformat(timespec="seconds")
        if details:
            self.execute(
                """
                UPDATE service_invoices
                SET
                    upload_status = ?,
                    issue_details = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (upload_status, details, now, record_id),
            )
            return
        self.execute(
            """
            UPDATE service_invoices
            SET
                upload_status = ?,
                updated_at = ?
            WHERE id = ?
            """,
            (upload_status, now, record_id),
        )

    def update_management_fields(self, record_id, values):
        if not record_id:
            return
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
        self.execute(
            f"""
            UPDATE service_invoices
            SET {", ".join(assignments)}
            WHERE id = ?
            """,
            tuple(parameters),
        )

    def last(self, limit=1000):
        rows = self.query(
            """
            SELECT *
            FROM service_invoices
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,),
        )
        return [ServiceInvoiceRecord.from_row(row) for row in rows]

    def filter_records(self, filters=None, limit=1000):
        filters = filters or {}
        where = []
        parameters = []

        term = (filters.get("term") or "").strip()
        if term:
            like = f"%{term}%"
            where.append(
                """(
                    customer_invoice LIKE ?
                    OR nfse_number LIKE ?
                    OR nfse_access_key LIKE ?
                    OR transport_code LIKE ?
                    OR customer_document LIKE ?
                    OR vehicle_plate LIKE ?
                    OR management_group LIKE ?
                    OR management_tag LIKE ?
                )"""
            )
            parameters.extend([like] * 8)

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

        sql = """
            SELECT *
            FROM service_invoices
        """
        if where:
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
            WHERE customer_invoice LIKE ?
               OR nfse_number LIKE ?
               OR nfse_access_key LIKE ?
               OR transport_code LIKE ?
               OR customer_document LIKE ?
               OR vehicle_plate LIKE ?
               OR management_group LIKE ?
               OR management_tag LIKE ?
            ORDER BY id DESC
            LIMIT ?
            """,
            (term, term, term, term, term, term, term, term, limit),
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
