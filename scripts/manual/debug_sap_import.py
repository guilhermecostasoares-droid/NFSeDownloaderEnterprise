"""Debug SAP import against real DB and xlsx."""
from __future__ import annotations

import sqlite3
from collections import defaultdict

import pandas as pd

from app.database import Database
from app.repositories.service_invoice_repository import ServiceInvoiceRepository
from app.services.management_upload_import_service import ManagementUploadImportService

XLSX = r"c:\Users\user\Downloads\export (3).xlsx"
DB_PATH = "database/nfse_enterprise.db"


def main() -> None:
    svc = ManagementUploadImportService()
    parsed = svc.load_upload_rows(XLSX)
    parsed_by_nfe: dict[str, list] = defaultdict(list)
    for row in parsed:
        parsed_by_nfe[row.customer_invoice].append(row)

    db = Database()
    repo = ServiceInvoiceRepository(db)

    not_found = []
    for row in parsed:
        matches = repo._find_records_for_sap_upload(row.customer_invoice, row.transport_code)
        if not matches:
            not_found.append(row)
    print("NOT FOUND:", [(r.customer_invoice, r.transport_code) for r in not_found])

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    empty_center = conn.execute(
        """
        SELECT id, customer_invoice, transport_code, center, service_value, upload_status, nfse_number
        FROM service_invoices
        WHERE (center IS NULL OR center = '')
        ORDER BY id DESC
        LIMIT 30
        """
    ).fetchall()
    print("\nRecent empty center (top 30):")
    for record in empty_center:
        nfe = record["customer_invoice"]
        transport = record["transport_code"] or ""
        in_xlsx = nfe in parsed_by_nfe
        matches = repo._find_records_for_sap_upload(nfe, transport) if in_xlsx else []
        sap_rows = parsed_by_nfe.get(nfe, [])
        print(
            f"  id={record['id']} nfe={nfe} tr={transport} "
            f"in_xlsx={in_xlsx} matches={len(matches)} sap_rows={len(sap_rows)}"
        )

    # Records in xlsx that still lack center after a fresh import check
    still_empty = []
    for row in parsed:
        matches = repo._find_records_for_sap_upload(row.customer_invoice, row.transport_code)
        for match in matches:
            if not (match.center or "").strip():
                still_empty.append((row.customer_invoice, row.transport_code, match.id))

    print(f"\nIn-xlsx matches still empty center: {len(still_empty)}")
    print("Samples:", still_empty[:10])

    df = pd.read_excel(XLSX, dtype=str).fillna("")
    print("\nXLSX columns:", list(df.columns))
    print("XLSX row count:", len(df))

    conn.close()


if __name__ == "__main__":
    main()
