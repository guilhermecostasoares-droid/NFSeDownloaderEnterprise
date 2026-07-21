import unittest
from datetime import date

from app.repositories.service_invoice_repository import ServiceInvoiceRepository
from app.services.management_payment_import_service import ManagementPaymentImportService
from tests.helpers import MemoryDatabase


class ManagementPaymentImportTest(unittest.TestCase):
    def setUp(self):
        self.db = MemoryDatabase()
        self.repository = ServiceInvoiceRepository(self.db)
        self.service = ManagementPaymentImportService()

    def tearDown(self):
        self.db.close()

    def test_apply_payment_status_from_pending(self):
        self.repository.upsert_many_values(
            [
                {
                    "customer_invoice": "1001",
                    "transport_code": "TR1",
                    "nfse_number": "7601",
                },
                {
                    "customer_invoice": "1002",
                    "transport_code": "TR2",
                    "nfse_number": "10142",
                },
                {
                    "customer_invoice": "1003",
                    "transport_code": "TR3",
                    "nfse_number": "20000",
                },
                {
                    "customer_invoice": "1004",
                    "transport_code": "TR4",
                    "nfse_number": "",
                },
            ]
        )

        stats = self.repository.apply_payment_status_from_pending(["7601", "10142"])

        self.assertEqual(stats["pending_in_spreadsheet"], 2)
        self.assertEqual(stats["marked_pending"], 2)
        self.assertEqual(stats["marked_paid"], 1)
        self.assertEqual(stats["without_nfse"], 1)

        records = {record.nfse_number: record for record in self.repository.last(10)}
        self.assertEqual(records["7601"].payment_status, "Pendente")
        self.assertEqual(records["10142"].payment_status, "Pendente")
        self.assertEqual(records["20000"].payment_status, "Pago")
        self.assertEqual(records[""].payment_status, "")

    def test_filters_by_payment_status(self):
        self.repository.upsert_many_values(
            [
                {
                    "customer_invoice": "1001",
                    "transport_code": "TR1",
                    "nfse_number": "7601",
                    "payment_status": "Pendente",
                },
                {
                    "customer_invoice": "1002",
                    "transport_code": "TR2",
                    "nfse_number": "10142",
                    "payment_status": "Pago",
                },
            ]
        )

        pending = self.repository.filter_records({"status": "pagamento_pendente"})
        paid = self.repository.filter_records({"status": "pagamento_pago"})

        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0].nfse_number, "7601")
        self.assertEqual(len(paid), 1)
        self.assertEqual(paid[0].nfse_number, "10142")

    def test_load_pending_numbers_from_sample_spreadsheet(self):
        pending = self.service.load_pending_numbers(
            r"c:\Users\user\Desktop\nwg_0003.xlsx"
        )
        self.assertGreater(len(pending), 0)
        self.assertIn("7601", pending)
        self.assertIn("10142", pending)


if __name__ == "__main__":
    unittest.main()
