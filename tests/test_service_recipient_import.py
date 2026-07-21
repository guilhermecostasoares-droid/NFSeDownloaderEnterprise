import unittest

from app.controllers.cadastros_controller import CadastrosController
from app.repositories.service_invoice_repository import ServiceInvoiceRepository
from app.repositories.service_recipient_repository import ServiceRecipientRepository
from app.services.service_recipient_import_service import ServiceRecipientImportService
from tests.helpers import MemoryDatabase


class _ImportContainer:
    def __init__(self, repository, service_invoice_repository):
        self._service_recipient_repository = repository
        self._service_invoice_repository = service_invoice_repository

    @property
    def service_recipient_repository(self):
        return self._service_recipient_repository

    @property
    def service_invoice_repository(self):
        return self._service_invoice_repository


class ServiceRecipientImportTests(unittest.TestCase):
    def setUp(self):
        self.database = MemoryDatabase()
        self.repository = ServiceRecipientRepository(self.database)
        self.service_invoice_repository = ServiceInvoiceRepository(self.database)
        self.service_invoice_repository.upsert_values(
            customer_invoice="seed-9360",
            customer_document="17469701018467",
            customer_name="ARCELORMITTAL BRASIL S.A.",
        )
        self.controller = CadastrosController(
            _ImportContainer(self.repository, self.service_invoice_repository)
        )
        self.import_service = ServiceRecipientImportService()

    def tearDown(self):
        self.database.close()

    def test_parse_sample_row(self):
        row = {
            "Código": "9840",
            "CNPJ": "17469701006612",
            "Inscrição municipal": "94102",
            "Razão social": "ARCELORMITTAL BRASIL S/A",
            "Endereço": "AV GETULIO VARGAS",
            "Número": "100",
            "Complemento": "A",
            "Bairro": "CENTRO INDUSTRIAL",
            "Municípoi": "JOÃO MONLEVADE",
            "UF": "MG",
            "CEP": "35930900",
            "Código do município do tomador": "3136207",
        }
        parsed = self.import_service.parse_rows([row])[0]
        self.assertEqual(parsed["code"], "9840")
        self.assertEqual(parsed["document"], "17469701006612")
        self.assertEqual(parsed["address_city"], "JOÃO MONLEVADE")
        self.assertEqual(parsed["address_zip"], "35930900")

    @unittest.skip("Depende de planilha externa e rede liberada.")
    def test_import_from_spreadsheet_url(self):
        stats = self.controller.import_recipients_from_spreadsheet()
        self.assertEqual(stats["total"], 20)
        self.assertEqual(stats["created"], 20)
        self.assertEqual(self.repository.count(), 20)

        stats_again = self.controller.import_recipients_from_spreadsheet()
        self.assertEqual(stats_again["updated"], 20)
        self.assertEqual(stats_again["created"], 0)


if __name__ == "__main__":
    unittest.main()
