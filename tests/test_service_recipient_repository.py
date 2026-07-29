import unittest

from app.core.tenant_context import TenantContext
from app.repositories.service_recipient_repository import ServiceRecipientRepository
from tests.helpers import MemoryDatabase


class ServiceRecipientRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.database = MemoryDatabase()
        self.repository = ServiceRecipientRepository(self.database)

    def tearDown(self):
        self.database.close()

    def _sample_values(self, **overrides):
        values = {
            "code": "9840",
            "document": "17469701006612",
            "municipal_registration": "94102",
            "name": "ARCELORMITTAL BRASIL S/A",
            "address_street": "AV GETULIO VARGAS",
            "address_number": "100",
            "address_complement": "A",
            "address_district": "CENTRO INDUSTRIAL",
            "address_city": "JOÃO MONLEVADE",
            "address_state": "MG",
            "address_zip": "35930900",
            "municipality_code": "3136207",
        }
        values.update(overrides)
        return values

    def test_create_and_find_by_id(self):
        recipient_id = self.repository.create(self._sample_values())
        recipient = self.repository.find_by_id(recipient_id)

        self.assertIsNotNone(recipient)
        self.assertEqual(recipient.code, "9840")
        self.assertEqual(recipient.document, "17469701006612")
        self.assertEqual(recipient.name, "ARCELORMITTAL BRASIL S/A")
        self.assertEqual(recipient.address_city, "JOÃO MONLEVADE")

    def test_list_all_with_search(self):
        self.repository.create(self._sample_values())
        self.repository.create(
            self._sample_values(
                code="9870",
                document="17469701003273",
                name="OUTRO TOMADOR",
                address_city="SABARÁ",
            )
        )

        all_rows = self.repository.list_all()
        filtered = self.repository.list_all(term="sabar")

        self.assertEqual(len(all_rows), 2)
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0].code, "9870")

    def test_update_recipient(self):
        recipient_id = self.repository.create(self._sample_values())
        updated_values = self._sample_values(name="ARCELORMITTAL BRASIL S.A")
        self.repository.update(recipient_id, updated_values)

        recipient = self.repository.find_by_id(recipient_id)
        self.assertEqual(recipient.name, "ARCELORMITTAL BRASIL S.A")

    def test_delete_recipient(self):
        recipient_id = self.repository.create(self._sample_values())
        self.repository.delete(recipient_id)
        self.assertIsNone(self.repository.find_by_id(recipient_id))

    def test_find_by_document_and_code(self):
        self.repository.create(self._sample_values())
        by_document = self.repository.find_by_document("17469701006612")
        by_code = self.repository.find_by_code("9840")

        self.assertIsNotNone(by_document)
        self.assertIsNotNone(by_code)
        self.assertEqual(by_document.id, by_code.id)

    def test_recipients_are_isolated_by_branch_scope(self):
        branch_a = ServiceRecipientRepository(
            self.database,
            tenant_context=TenantContext(company_id="empresa", branch_id="filial-a"),
        )
        branch_b = ServiceRecipientRepository(
            self.database,
            tenant_context=TenantContext(company_id="empresa", branch_id="filial-b"),
        )

        branch_a.create(self._sample_values(name="Tomador A"))
        branch_b.create(self._sample_values(name="Tomador B"))

        self.assertEqual(branch_a.find_by_code("9840").name, "Tomador A")
        self.assertEqual(branch_b.find_by_code("9840").name, "Tomador B")
        self.assertEqual(len(branch_a.list_all()), 1)
        self.assertEqual(len(branch_b.list_all()), 1)


if __name__ == "__main__":
    unittest.main()
