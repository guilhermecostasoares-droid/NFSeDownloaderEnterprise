"""Test SAP import for specific NFes."""
from __future__ import annotations

import sqlite3

from app.database import Database
from app.repositories.service_invoice_repository import ServiceInvoiceRepository
from app.repositories.service_recipient_repository import ServiceRecipientRepository
from app.services.management_upload_import_service import ManagementUploadImportService

XLSX = r"c:\Users\user\Downloads\export (3).xlsx"
TARGETS = ("2055904", "2055928", "2063647")


def snapshot(conn, nfe: str) -> list[dict]:
    rows = conn.execute(
        """
        SELECT id, customer_invoice, transport_code, center, service_value, customer_name,
               customer_invoice_issue_date, upload_status, nfse_number
        FROM service_invoices
        WHERE customer_invoice = ?
        """,
        (nfe,),
    ).fetchall()
    return [dict(row) for row in rows]


def main() -> None:
    conn = sqlite3.connect("database/nfse_enterprise.db")
    conn.row_factory = sqlite3.Row

    svc = ManagementUploadImportService()
    parsed = svc.load_upload_rows(XLSX)
    targets = [row for row in parsed if row.customer_invoice in TARGETS]

    db = Database()
    repo = ServiceInvoiceRepository(db)
    recip = ServiceRecipientRepository(db)

    for nfe in TARGETS:
        print(f"\n=== {nfe} BEFORE ===")
        print(snapshot(conn, nfe))
        matches = repo._find_records_for_sap_upload(
            targets[0].customer_invoice if nfe == TARGETS[0] else nfe,
            next(row.transport_code for row in targets if row.customer_invoice == nfe),
        )
        print("matches:", [(m.id, m.transport_code, m.center) for m in matches])

    stats = repo.apply_upload_status_from_sap(targets, recipient_repository=recip)
    print("\nStats:", stats)

    for nfe in TARGETS:
        print(f"\n=== {nfe} AFTER ===")
        print(snapshot(conn, nfe))

    conn.close()


if __name__ == "__main__":
    main()
