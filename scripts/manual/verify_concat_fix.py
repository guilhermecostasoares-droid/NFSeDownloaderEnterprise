import sqlite3

from app.database import Database
from app.repositories.service_invoice_repository import ServiceInvoiceRepository
from app.repositories.service_recipient_repository import ServiceRecipientRepository
from app.services.management_upload_import_service import ManagementUploadImportService

conn = sqlite3.connect("database/nfse_enterprise.db")
conn.row_factory = sqlite3.Row
before = conn.execute(
    """
    SELECT COUNT(*) AS cnt
    FROM service_invoices
    WHERE LENGTH(transport_code) > 15
      AND (center IS NULL OR center = '')
    """
).fetchone()["cnt"]
print("Concatenated empty center before:", before)

parsed = ManagementUploadImportService().load_upload_rows(
    r"c:\Users\user\Downloads\export (3).xlsx"
)
db = Database()
stats = ServiceInvoiceRepository(db).apply_upload_status_from_sap(
    parsed,
    recipient_repository=ServiceRecipientRepository(db),
)
print("Stats:", stats)
after = conn.execute(
    """
    SELECT COUNT(*) AS cnt
    FROM service_invoices
    WHERE LENGTH(transport_code) > 15
      AND (center IS NULL OR center = '')
    """
).fetchone()["cnt"]
print("Concatenated empty center after:", after)
conn.close()
