import tempfile
import unittest
from pathlib import Path

from app.services.download_validation import validate_download_start
from app.services.spreadsheet_import_service import SpreadsheetImportService


class SpreadsheetImportServiceTest(unittest.TestCase):
    def test_imports_csv_and_preserves_identifiers(self):
        path = Path(__file__).parent / "fixtures" / "notas.csv"
        invoices = SpreadsheetImportService().load(path)

        self.assertEqual([item.number for item in invoices], ["000123", "456"])
        self.assertEqual(invoices[0].municipality, "Salvador")
        self.assertEqual(invoices[1].access_key, "CHAVE456")
        self.assertEqual(invoices[0].customer_invoice, "NFCLI001")
        self.assertEqual(invoices[1].customer_invoice, "NFCLI002")
        self.assertEqual(invoices[0].customer_invoice_issue_date.isoformat(), "2026-06-27")
        self.assertEqual(invoices[1].customer_invoice_issue_date.isoformat(), "2026-06-28")
        self.assertEqual(invoices[0].source_row, 2)
        self.assertEqual(invoices[0].issue_date.isoformat(), "2026-06-15")

    def test_customer_invoice_is_required_only_for_upload(self):
        invoices = SpreadsheetImportService().load(
            Path(__file__).parent / "fixtures" / "notas.csv"
        )
        invoices = [invoice for invoice in invoices if invoice.number == "000123"]
        object.__setattr__(invoices[0], "customer_invoice", "")

        with tempfile.NamedTemporaryFile(suffix=".pfx") as cert:
            with self.assertRaisesRegex(ValueError, "Nota fiscal do cliente"):
                validate_download_start(
                    invoices,
                    certificate_path=cert.name,
                    certificate_password="senha",
                    download_xml=True,
                    download_pdf=True,
                    upload_to_portal=True,
                )

    def test_customer_invoice_issue_date_is_required_for_upload(self):
        invoices = SpreadsheetImportService().load(
            Path(__file__).parent / "fixtures" / "notas.csv"
        )
        invoices = [invoice for invoice in invoices if invoice.number == "000123"]
        object.__setattr__(invoices[0], "customer_invoice_issue_date", None)

        with tempfile.NamedTemporaryFile(suffix=".pfx") as cert:
            with self.assertRaisesRegex(ValueError, "Data de emissão da NF cliente"):
                validate_download_start(
                    invoices,
                    certificate_path=cert.name,
                    certificate_password="senha",
                    download_xml=True,
                    download_pdf=True,
                    upload_to_portal=True,
                )


if __name__ == "__main__":
    unittest.main()
