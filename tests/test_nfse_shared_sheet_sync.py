import unittest

from app.controllers.management_controller import ManagementController
from app.repositories.service_invoice_repository import ServiceInvoiceRepository
from app.services.nfse_shared_sheet_sync_service import NfseSharedSheetSyncService
from tests.helpers import MemoryDatabase


class FakeSharedSyncService:
    flushed = False

    @staticmethod
    def sync_key(customer_invoice, transport_code=""):
        return f"{customer_invoice}|{transport_code or ''}"

    def enqueue_key(self, _key, operation="upsert"):
        self.operation = operation

    def flush_pending(self):
        self.flushed = True


class ExplodingSharedSyncService(FakeSharedSyncService):
    def is_configured(self):
        return True

    def pull_remote_changes(self, **_kwargs):
        raise AssertionError("list_records must not pull remote sheets")

    def flush_pending(self, **_kwargs):
        raise AssertionError("list_records must not flush remote sheets")


class NfseSharedSheetSyncTests(unittest.TestCase):
    def setUp(self):
        self.db = MemoryDatabase()
        self.service = NfseSharedSheetSyncService({}, self.db)
        self.repository = ServiceInvoiceRepository(self.db, sync_service=self.service)

    def tearDown(self):
        self.db.close()

    def test_upsert_does_not_queue_shared_sync_key(self):
        self.repository.upsert_values(
            customer_invoice="2067710",
            transport_code="123",
            nfse_number="155677",
        )

        rows = self.db.query("SELECT * FROM nfse_shared_sync_queue")
        self.assertEqual(len(rows), 0)

    def test_upsert_does_not_flush_shared_sync_queue_automatically(self):
        sync_service = FakeSharedSyncService()
        repository = ServiceInvoiceRepository(self.db, sync_service=sync_service)

        repository.upsert_values(
            customer_invoice="2067711",
            transport_code="124",
            nfse_number="155678",
        )

        self.assertFalse(sync_service.flushed)

    def test_management_list_records_without_filters_returns_empty(self):
        class Container:
            pass

        container = Container()
        container.service_invoice_repository = self.repository
        container.nfse_shared_sync_service = ExplodingSharedSyncService()
        controller = ManagementController(container)
        self.repository.upsert_values(customer_invoice="2067712", transport_code="125")

        records = controller.list_records()

        self.assertEqual(records, [])

    def test_management_list_records_with_search_uses_local_cache_only(self):
        class Container:
            pass

        container = Container()
        container.service_invoice_repository = self.repository
        container.nfse_shared_sync_service = ExplodingSharedSyncService()
        controller = ManagementController(container)
        self.repository.upsert_values(customer_invoice="2067712", transport_code="125")

        records = controller.list_records(term="2067712")

        self.assertEqual(len(records), 1)

    def test_delete_does_not_queue_delete_operation(self):
        self.repository.upsert_values(customer_invoice="2067710", transport_code="123")
        self.service.flush_pending()

        deleted = self.repository.delete_records_by_invoice_keys([("2067710", "123")])

        self.assertEqual(deleted, 1)
        rows = self.db.query("SELECT * FROM nfse_shared_sync_queue")
        self.assertEqual(len(rows), 0)

    def test_shared_sheet_service_is_disabled(self):
        self.assertFalse(self.service.is_configured())
        self.assertEqual(
            self.service.pull_remote_changes(),
            {"remote_rows": 0, "imported": 0, "skipped_pending": 0},
        )
        self.assertEqual(
            self.service.flush_pending(),
            {"pushed": 0, "failed": 0, "pending": 0, "status": "disabled"},
        )


if __name__ == "__main__":
    unittest.main()
