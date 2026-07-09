import tempfile
import unittest
from datetime import date
from pathlib import Path

from app.models.entities.service_invoice_record import ServiceInvoiceRecord
from app.services.municipal_transport_template_export_service import (
    MunicipalTransportTemplateExportService,
)
from openpyxl import load_workbook


class MunicipalTransportTemplateExportTest(unittest.TestCase):
    def test_exports_filtered_records_in_template_layout(self):
        record = ServiceInvoiceRecord(
            customer_invoice="2051949",
            customer_document="17.469.701/0066-12",
            provider_document="25.284.506/0004-43",
            provider_name="TRANSPORTES SAO GERALDO LTDA",
            nfse_number="38839",
            issue_date=date(2026, 6, 1),
            service_value=894.24,
            iss_value=26.83,
            center="9840",
            verification_code="ABC123",
        )
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "modelo.xlsx"

            path = MunicipalTransportTemplateExportService().export([record], output)

            workbook = load_workbook(path)
            sheet = workbook["Base Municipal"]
            self.assertEqual(sheet["A1"].value, "CNPJ Fornecedor")
            self.assertEqual(sheet["A2"].value, 17469701006612)
            self.assertEqual(sheet["B2"].value, 38839)
            self.assertEqual(sheet["C2"].value, "9840")
            self.assertEqual(sheet["D2"].value, "E")
            self.assertEqual(sheet["F2"].value.date(), date(2026, 6, 1))
            self.assertEqual(sheet["G2"].value, 894.24)
            self.assertEqual(sheet["H2"].value, 3.0)
            self.assertEqual(sheet["I2"].value, 25284506000443)
            self.assertEqual(sheet["J2"].value, "TRANSPORTES SAO GERALDO LTDA")
            self.assertEqual(sheet["K2"].value, "2051949")
            self.assertEqual(sheet["L2"].value, "00")
            self.assertEqual(sheet["M2"].value, "Pagamento de frete principal")
            self.assertEqual(sheet["N2"].value, 38839)
            self.assertEqual(sheet["O2"].value, "ABC123")


if __name__ == "__main__":
    unittest.main()
