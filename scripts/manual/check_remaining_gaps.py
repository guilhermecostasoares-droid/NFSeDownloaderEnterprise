"""Check remaining SAP import gaps."""
from __future__ import annotations

import sqlite3

from app.database import Database
from app.repositories.service_invoice_repository import ServiceInvoiceRepository
from app.services.management_upload_import_service import ManagementUploadImportService

XLSX = r"c:\Users\user\Downloads\export (3).xlsx"


def main() -> None:
    conn = sqlite3.connect("database/nfse_enterprise.db")
    conn.row_factory = sqlite3.Row
    svc = ManagementUploadImportService()
    parsed = svc.load_upload_rows(XLSX)
    db = Database()
    repo = ServiceInvoiceRepository(db)

    bad = conn.execute(
        """
        SELECT id, customer_invoice, transport_code, center, service_value
        FROM service_invoices
        WHERE LENGTH(transport_code) > 15
        """
    ).fetchall()
    print(f"Concatenated transport count: {len(bad)}")
    for row in bad:
        sap_rows = [item for item in parsed if item.customer_invoice == row["customer_invoice"]]
        sap_transport = sap_rows[0].transport_code if sap_rows else ""
        matches = (
            repo._find_records_for_sap_upload(row["customer_invoice"], sap_transport)
            if sap_rows
            else []
        )
        print(
            f"id={row['id']} nfe={row['customer_invoice']} db_tr={row['transport_code']} "
            f"sap_tr={sap_transport} matches={len(matches)} center={row['center']!r}"
        )

    empty = conn.execute(
        "SELECT COUNT(*) AS cnt FROM service_invoices WHERE center IS NULL OR center = ''"
    ).fetchone()["cnt"]
    print(f"\nEmpty center total: {empty}")

    failures = []
    for sap_row in parsed:
        if not repo._find_records_for_sap_upload(sap_row.customer_invoice, sap_row.transport_code):
            failures.append((sap_row.customer_invoice, sap_row.transport_code))
    print(f"SAP rows not found in DB: {len(failures)}", failures)

    conn.close()


if __name__ == "__main__":
    main()
