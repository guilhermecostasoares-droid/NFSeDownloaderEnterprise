import unittest
from datetime import date

from app.models.entities.service_invoice_record import ServiceInvoiceRecord
from app.services.management_export_service import (
    download_export_row,
    management_export_row,
)


class ManagementExportTest(unittest.TestCase):
    def test_management_export_includes_hidden_description(self):
        record = ServiceInvoiceRecord(
            customer_invoice="2051949",
            nfse_number="38839",
            issue_date=date(2026, 6, 1),
            description="Descricao arquivada da NFS-e",
        )

        row = management_export_row(record)

        self.assertEqual(row["Descricao NFS-e"], "Descricao arquivada da NFS-e")
        self.assertEqual(row["Data emissao"], "01/06/2026")
        self.assertEqual(row["Emissao"], "Emitida")

    def test_management_export_shows_pending_emission_without_nfse(self):
        record = ServiceInvoiceRecord(
            customer_invoice="2051949",
            service_value=150.0,
            issue_status="Emissão Pendente",
        )

        row = management_export_row(record)

        self.assertEqual(row["Emissao"], "Emissão Pendente")

    def test_management_export_shows_sem_custo_sap_without_value(self):
        record = ServiceInvoiceRecord(
            customer_invoice="2051949",
            service_value=0,
        )

        row = management_export_row(record)

        self.assertEqual(row["Emissao"], "Sem custo SAP")

    def test_download_export_uses_importable_headers(self):
        record = ServiceInvoiceRecord(
            customer_invoice="2051949",
            customer_invoice_issue_date=date(2026, 5, 25),
            nfse_number="38839",
            nfse_access_key="123",
            issue_date=date(2026, 6, 1),
        )

        row = download_export_row(record)

        self.assertEqual(row["Numero NFS-e"], "38839")
        self.assertEqual(row["Chave de acesso"], "123")
        self.assertEqual(row["Data de emissao"], "01/06/2026")
        self.assertEqual(row["NF cliente"], "2051949")
        self.assertEqual(row["Data NF cliente"], "25/05/2026")


if __name__ == "__main__":
    unittest.main()
