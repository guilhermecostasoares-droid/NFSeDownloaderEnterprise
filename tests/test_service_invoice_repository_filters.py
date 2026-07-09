import sqlite3
import unittest
from datetime import date

from app.database.migrations import Migrations
from app.repositories.service_invoice_repository import ServiceInvoiceRepository


class MemoryDatabase:
    def __init__(self):
        self.connection = sqlite3.connect(":memory:")
        self.connection.row_factory = sqlite3.Row
        Migrations.run(self)

    def execute(self, sql, parameters=()):
        cursor = self.connection.cursor()
        cursor.execute(sql, parameters)
        self.connection.commit()
        return cursor

    def query(self, sql, parameters=()):
        cursor = self.connection.cursor()
        cursor.execute(sql, parameters)
        return cursor.fetchall()


class ServiceInvoiceRepositoryFiltersTest(unittest.TestCase):
    def test_filters_by_nfse_customer_invoice_and_dates(self):
        repository = ServiceInvoiceRepository(MemoryDatabase())
        repository.upsert_many_values(
            [
                {
                    "customer_invoice": "2051949",
                    "transport_code": "6102555395",
                    "nfse_number": "38839",
                    "issue_date": date(2026, 6, 1),
                    "customer_invoice_issue_date": date(2026, 5, 25),
                },
                {
                    "customer_invoice": "2053000",
                    "transport_code": "6102555396",
                    "nfse_number": "38999",
                    "issue_date": date(2026, 7, 1),
                    "customer_invoice_issue_date": date(2026, 6, 5),
                },
            ]
        )

        rows = repository.filter_records(
            {
                "nfse_number_start": "38800",
                "nfse_number_end": "38890",
                "issue_date_start": date(2026, 6, 1),
                "issue_date_end": date(2026, 6, 30),
                "customer_invoice_start": "2051000",
                "customer_invoice_end": "2052000",
                "customer_invoice_issue_date_start": date(2026, 5, 1),
                "customer_invoice_issue_date_end": date(2026, 5, 31),
            }
        )

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].customer_invoice, "2051949")
        self.assertEqual(rows[0].nfse_number, "38839")

    def test_updates_management_fields(self):
        repository = ServiceInvoiceRepository(MemoryDatabase())
        repository.upsert_values(
            customer_invoice="2051949",
            transport_code="6102555395",
            nfse_number="38839",
        )
        record = repository.last(1)[0]

        repository.update_management_fields(
            record.id,
            {
                "customer_invoice_issue_date": date(2026, 5, 25),
                "upload_status": "Pendente",
                "description": "Descricao editada",
            },
        )

        updated = repository.last(1)[0]
        self.assertEqual(updated.customer_invoice_issue_date, date(2026, 5, 25))
        self.assertEqual(updated.upload_status, "Pendente")
        self.assertEqual(updated.description, "Descricao editada")


if __name__ == "__main__":
    unittest.main()
