"""Debug concatenated transport SAP import."""
from __future__ import annotations

import sqlite3

from app.database import Database
from app.repositories.service_invoice_repository import ServiceInvoiceRepository
from app.repositories.service_recipient_repository import ServiceRecipientRepository
from app.services.management_upload_import_service import ManagementUploadImportService
from app.services.invoice_status_resolver import (
    is_upload_completed,
    resolve_persisted_issue_status,
    ISSUE_COMPLETED_VALUE,
)

XLSX = r"c:\Users\user\Downloads\export (3).xlsx"
NFE = "2063936"


def main() -> None:
    conn = sqlite3.connect("database/nfse_enterprise.db")
    conn.row_factory = sqlite3.Row

    svc = ManagementUploadImportService()
    sap_row = next(row for row in svc.load_upload_rows(XLSX) if row.customer_invoice == NFE)
    db = Database()
    repo = ServiceInvoiceRepository(db)
    recip = ServiceRecipientRepository(db)

    before = conn.execute(
        "SELECT * FROM service_invoices WHERE customer_invoice = ?",
        (NFE,),
    ).fetchall()
    print("BEFORE:", [dict(row) for row in before])

    matches = repo._find_records_for_sap_upload(sap_row.customer_invoice, sap_row.transport_code)
    payload = repo._sap_row_payload(sap_row)
    recipient = recip.find_by_code(payload["center"])
    for record in matches:
        upload_already_done = (
            payload["upload_completed"]
            and is_upload_completed(record.upload_status)
            and record.nfse_number == payload["nfse_number"]
            and resolve_persisted_issue_status(
                nfse_number=record.nfse_number,
                issue_status=record.issue_status,
            )
            == ISSUE_COMPLETED_VALUE
        )
        need = repo._sap_fields_need_update(
            record,
            payload,
            recipient.name if recipient else "",
            recipient.document if recipient else "",
        )
        print(
            f"record id={record.id} upload_done={upload_already_done} "
            f"need_update={need} center={record.center!r}"
        )

    stats = repo.apply_upload_status_from_sap([sap_row], recipient_repository=recip)
    print("STATS:", stats)

    after = conn.execute(
        "SELECT id, transport_code, center, service_value, customer_name, nfse_number, upload_status FROM service_invoices WHERE customer_invoice = ?",
        (NFE,),
    ).fetchall()
    print("AFTER:", [dict(row) for row in after])
    conn.close()


if __name__ == "__main__":
    main()
