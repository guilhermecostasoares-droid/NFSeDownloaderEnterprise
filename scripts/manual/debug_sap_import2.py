"""Deep debug for SAP import matching issues."""
from __future__ import annotations

import sqlite3

from app.database import Database
from app.repositories.service_invoice_repository import ServiceInvoiceRepository
from app.services.management_upload_import_service import ManagementUploadImportService

XLSX = r"c:\Users\user\Downloads\export (3).xlsx"
DB_PATH = "database/nfse_enterprise.db"


def main() -> None:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    for nfe in ("2055904", "2055928", "2063647", "2063344"):
        rows = conn.execute(
            """
            SELECT id, customer_invoice, transport_code, center, service_value, customer_name
            FROM service_invoices
            WHERE customer_invoice = ?
            """,
            (nfe,),
        ).fetchall()
        print(f"{nfe}:", [dict(row) for row in rows])

    bad = conn.execute(
        """
        SELECT id, customer_invoice, transport_code, LENGTH(transport_code) AS transport_len
        FROM service_invoices
        WHERE LENGTH(transport_code) > 15
        ORDER BY id DESC
        LIMIT 15
        """
    ).fetchall()
    print("\nLong transport codes:")
    for row in bad:
        print(dict(row))

    svc = ManagementUploadImportService()
    parsed = svc.load_upload_rows(XLSX)
    db = Database()
    repo = ServiceInvoiceRepository(db)

    for sap_row in parsed:
        if sap_row.customer_invoice in ("2063344", "2063347"):
            print("SAP row:", sap_row)

    for nfe in ("2063344", "2063347"):
        rows = repo._find_records_by_customer_invoice(nfe)
        print(f"DB matches for {nfe}:", [(row.id, row.transport_code) for row in rows])
        for sap_row in parsed:
            if sap_row.customer_invoice == nfe:
                matches = repo._find_records_for_sap_upload(
                    sap_row.customer_invoice,
                    sap_row.transport_code,
                )
                print(f"  find with tr {sap_row.transport_code}: {len(matches)}")

    empty_count = conn.execute(
        "SELECT COUNT(*) FROM service_invoices WHERE center IS NULL OR center = ''"
    ).fetchone()[0]
    print(f"\nEmpty center count: {empty_count}")

    conn.close()


if __name__ == "__main__":
    main()
