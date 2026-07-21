import unittest

from app.repositories.service_invoice_repository import ServiceInvoiceRepository
from tests.helpers import MemoryDatabase


class DashboardStatusCountsTest(unittest.TestCase):
    def setUp(self):
        self.db = MemoryDatabase()
        self.repository = ServiceInvoiceRepository(self.db)

    def tearDown(self):
        self.db.close()

    def test_payment_status_counts(self):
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
                {
                    "customer_invoice": "1003",
                    "transport_code": "TR3",
                    "nfse_number": "20000",
                    "payment_status": "Pago",
                },
                {
                    "customer_invoice": "1004",
                    "transport_code": "TR4",
                    "nfse_number": "",
                    "payment_status": "Pendente",
                },
            ]
        )

        statistics = self.repository.dashboard_statistics()

        self.assertEqual(statistics["by_status"]["pagamento_pendente"], 1)
        self.assertEqual(statistics["by_status"]["pagamento_pago"], 2)

    def test_emission_status_counts(self):
        self.repository.upsert_many_values(
            [
                {
                    "customer_invoice": "2001",
                    "transport_code": "TR1",
                    "nfse_number": "7601",
                },
                {
                    "customer_invoice": "2002",
                    "transport_code": "TR2",
                    "nfse_number": "",
                    "service_value": 150.0,
                    "issue_status": "Emissão Pendente",
                },
                {
                    "customer_invoice": "2003",
                    "transport_code": "TR3",
                    "nfse_number": "",
                    "service_value": 0,
                    "issue_status": "Sem custo SAP",
                },
            ]
        )

        statistics = self.repository.dashboard_statistics()

        self.assertEqual(statistics["by_status"]["emissao_emitida"], 1)
        self.assertEqual(statistics["by_status"]["emissao_pendente"], 1)
        self.assertEqual(statistics["by_status"]["sem_custo_sap"], 1)


if __name__ == "__main__":
    unittest.main()
