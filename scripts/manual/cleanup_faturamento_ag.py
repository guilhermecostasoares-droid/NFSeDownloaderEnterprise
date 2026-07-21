"""Remove from management DB all NF cliente with Faturamentos AG filled in entradas."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from app.database.database import Database
from app.repositories.service_invoice_repository import ServiceInvoiceRepository
from app.services.management_entrada_import_service import ManagementEntradaImportService

ENTRADAS_URL = (
    "https://docs.google.com/spreadsheets/d/"
    "1xcRbRIcufUbTy1Znj6mfvT8fPliKgUtxiFXZPDcRlxE/pub?output=csv&gid=829106913"
)


def main() -> None:
    service = ManagementEntradaImportService()
    entradas = service._load_dataframe(ENTRADAS_URL)
    invoices = service._collect_faturamento_ag_excluded_invoices(entradas)
    print(f"NFs com Faturamentos AG preenchido: {len(invoices)}")
    if not invoices:
        print("Nenhuma NF para excluir.")
        return

    db = Database()
    repository = ServiceInvoiceRepository(db)
    before = db.connection.execute("SELECT COUNT(*) FROM service_invoices").fetchone()[0]
    deleted = repository.delete_records_by_customer_invoices(invoices)
    after = db.connection.execute("SELECT COUNT(*) FROM service_invoices").fetchone()[0]
    print(f"Registros na gestão antes: {before}")
    print(f"Registros removidos: {deleted}")
    print(f"Registros na gestão depois: {after}")
    db.close()


if __name__ == "__main__":
    main()
