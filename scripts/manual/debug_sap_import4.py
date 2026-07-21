"""Verify full SAP import coverage."""
from __future__ import annotations

import sqlite3

from app.database import Database
from app.repositories.service_invoice_repository import ServiceInvoiceRepository
from app.repositories.service_recipient_repository import ServiceRecipientRepository
from app.services.management_upload_import_service import ManagementUploadImportService

XLSX = r"c:\Users\user\Downloads\export (3).xlsx"


def main() -> None:
    svc = ManagementUploadImportService()
    parsed = svc.load_upload_rows(XLSX)

    db = Database()
    repo = ServiceInvoiceRepository(db)
    recip = ServiceRecipientRepository(db)

    conn = sqlite3.connect("database/nfse_enterprise.db")
    conn.row_factory = sqlite3.Row

    def empty_center_for_sap_rows() -> list[tuple[str, str, int]]:
        pending = []
        for row in parsed:
            matches = repo._find_records_for_sap_upload(row.customer_invoice, row.transport_code)
            for match in matches:
                db_row = conn.execute(
                    "SELECT center, service_value, customer_name FROM service_invoices WHERE id = ?",
                    (match.id,),
                ).fetchone()
                if db_row and not (db_row["center"] or "").strip():
                    pending.append((row.customer_invoice, row.transport_code, match.id))
        return pending

    before = empty_center_for_sap_rows()
    print(f"Empty center before import: {len(before)}")
    print("Samples:", before[:10])

    stats = repo.apply_upload_status_from_sap(parsed, recipient_repository=recip)
    print("Import stats:", stats)

    after = empty_center_for_sap_rows()
    print(f"Empty center after import: {len(after)}")
    print("Samples:", after[:10])

    # Match failures
    failures = []
    for row in parsed:
        if not repo._find_records_for_sap_upload(row.customer_invoice, row.transport_code):
            failures.append((row.customer_invoice, row.transport_code))
    print(f"Not found: {len(failures)}", failures)

    conn.close()


if __name__ == "__main__":
    main()
