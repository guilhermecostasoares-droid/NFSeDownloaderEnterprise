import unittest
from datetime import date
from pathlib import Path

from app.repositories.service_invoice_repository import ServiceInvoiceRepository
from app.services.management_entrada_import_service import (
    DEFAULT_TRANSPORTADOR_CNPJ,
    ManagementEntradaImportService,
)
from tests.helpers import MemoryDatabase

FIXTURES = Path(__file__).resolve().parent / "fixtures"



ENTRADAS_FIXTURE = FIXTURES / "entradas_entrada_import.csv"



DESCARGAS_FIXTURE = FIXTURES / "descargas_entrada_import.csv"





class ManagementEntradaImportTest(unittest.TestCase):

    def setUp(self):

        self.db = MemoryDatabase()

        self.repository = ServiceInvoiceRepository(self.db)

        self.service = ManagementEntradaImportService()



    def tearDown(self):

        self.db.close()



    def test_import_joins_entradas_with_filtered_descargas(self):

        stats = self.service.import_spreadsheets(

            self.repository,

            entradas_source=str(ENTRADAS_FIXTURE),

            descargas_source=str(DESCARGAS_FIXTURE),

            transportador_cnpj=DEFAULT_TRANSPORTADOR_CNPJ,

            discharge_date_start=date(2025, 1, 1),

            discharge_date_end=date(2025, 2, 28),

        )



        self.assertEqual(stats.descargas_total, 4)

        self.assertEqual(stats.descargas_filtered, 2)

        self.assertEqual(stats.descarga_ids, 2)

        self.assertEqual(stats.entradas_matched, 2)

        self.assertEqual(stats.imported, 2)

        self.assertEqual(stats.updated, 0)

        self.assertEqual(stats.excluded_faturamento_ag, 2)

        self.assertEqual(stats.skipped_duplicates, 0)

        self.assertEqual(stats.entradas_unmatched_descarga, 2)



        records = self.repository.last(10)

        invoices = {record.customer_invoice: record for record in records}

        self.assertNotIn("1001", invoices)

        self.assertIn("1002", invoices)

        self.assertIn("1003", invoices)

        self.assertEqual(invoices["1002"].source_kind, "Descarga/Entrada")

        self.assertEqual(invoices["1002"].service_value, 0.0)

        self.assertEqual(invoices["1002"].customer_name, "")

        self.assertEqual(invoices["1002"].customer_document, "")

        self.assertIsNone(invoices["1002"].customer_invoice_issue_date)

        self.assertEqual(invoices["1002"].description, "")

        self.assertEqual(invoices["1002"].issue_status, "Sem custo SAP")

        self.assertEqual(invoices["1003"].issue_status, "Sem custo SAP")



    def test_date_filter_excludes_late_descargas(self):

        stats = self.service.import_spreadsheets(

            self.repository,

            entradas_source=str(ENTRADAS_FIXTURE),

            descargas_source=str(DESCARGAS_FIXTURE),

            transportador_cnpj=DEFAULT_TRANSPORTADOR_CNPJ,

            discharge_date_start=date(2025, 4, 1),

            discharge_date_end=date(2025, 4, 30),

        )



        self.assertEqual(stats.descargas_filtered, 1)

        self.assertEqual(stats.entradas_matched, 1)

        records = self.repository.last(10)

        self.assertEqual(len(records), 1)

        self.assertEqual(records[0].customer_invoice, "1006")



    def test_transportador_filter(self):

        with self.assertRaises(ValueError):

            self.service.import_spreadsheets(

                self.repository,

                entradas_source=str(ENTRADAS_FIXTURE),

                descargas_source=str(DESCARGAS_FIXTURE),

                transportador_cnpj="11111111000111",

                discharge_date_start=date(2025, 1, 1),

                discharge_date_end=date(2025, 12, 31),

            )



    def test_flexible_cnpj_matches_root_digits(self):

        stats = self.service.import_spreadsheets(

            self.repository,

            entradas_source=str(ENTRADAS_FIXTURE),

            descargas_source=str(DESCARGAS_FIXTURE),

            transportador_cnpj="2528450600043",

            discharge_date_start=date(2025, 1, 1),

            discharge_date_end=date(2025, 1, 31),

        )



        self.assertEqual(stats.entradas_matched, 1)

        self.assertEqual(stats.imported, 1)

        self.assertEqual(stats.excluded_faturamento_ag, 2)



    def test_requires_discharge_date_range(self):

        with self.assertRaises(ValueError):

            self.service.import_spreadsheets(

                self.repository,

                entradas_source=str(ENTRADAS_FIXTURE),

                descargas_source=str(DESCARGAS_FIXTURE),

                transportador_cnpj=DEFAULT_TRANSPORTADOR_CNPJ,

                discharge_date_start=None,

                discharge_date_end=date(2025, 1, 31),

            )



    def test_upsert_cleans_existing_bad_entrada_data(self):

        self.repository.upsert_many_values(

            [

                {

                    "customer_invoice": "1001",

                    "transport_code": "9001",

                    "customer_name": "Tomador errado",

                    "customer_document": "12345678000199",

                    "service_value": 1500.0,

                    "description": "Material A",

                    "customer_invoice_issue_date": date(2025, 1, 14),

                    "source_kind": "Descarga/Entrada",

                }

            ]

        )



        stats = self.service.import_spreadsheets(

            self.repository,

            entradas_source=str(ENTRADAS_FIXTURE),

            descargas_source=str(DESCARGAS_FIXTURE),

            transportador_cnpj=DEFAULT_TRANSPORTADOR_CNPJ,

            discharge_date_start=date(2025, 1, 1),

            discharge_date_end=date(2025, 2, 28),

        )



        self.assertEqual(stats.imported, 2)

        self.assertEqual(stats.updated, 0)

        self.assertGreaterEqual(stats.cleaned_existing, 0)

        self.assertEqual(stats.deleted_excluded, 1)

        invoices = {record.customer_invoice for record in self.repository.last(10)}

        self.assertNotIn("1001", invoices)

        record = next(

            item for item in self.repository.last(10) if item.customer_invoice == "1002"

        )

        self.assertEqual(record.service_value, 0.0)

        self.assertEqual(record.customer_name, "")

        self.assertEqual(record.customer_document, "")

        self.assertIsNone(record.customer_invoice_issue_date)

        self.assertEqual(record.description, "")

        self.assertEqual(record.source_kind, "Descarga/Entrada")



    def test_skips_duplicate_rows_in_spreadsheet(self):

        stats = self.service.import_spreadsheets(

            self.repository,

            entradas_source=str(ENTRADAS_FIXTURE),

            descargas_source=str(DESCARGAS_FIXTURE),

            transportador_cnpj=DEFAULT_TRANSPORTADOR_CNPJ,

            discharge_date_start=date(2025, 1, 1),

            discharge_date_end=date(2025, 1, 31),

        )



        self.assertEqual(stats.excluded_faturamento_ag, 2)

        self.assertEqual(stats.skipped_duplicates, 0)

        self.assertEqual(stats.entradas_matched, 1)

        self.assertEqual(stats.imported, 1)



    def test_skips_faturamentos_ag_plural_column(self):
        entradas_path = FIXTURES / "entradas_faturamentos_ag_plural.csv"
        entradas_path.write_text(
            "Transporte de Entrada,NF,Faturamentos AG\n"
            "abc123,3001,asd1489ass\n"
            "def456,3002,\n",
            encoding="utf-8",
        )
        try:
            stats = self.service.import_spreadsheets(
                self.repository,
                entradas_source=str(entradas_path),
                descargas_source=str(DESCARGAS_FIXTURE),
                transportador_cnpj=DEFAULT_TRANSPORTADOR_CNPJ,
                discharge_date_start=date(2025, 1, 1),
                discharge_date_end=date(2025, 2, 28),
            )
            self.assertEqual(stats.excluded_faturamento_ag, 1)
            invoices = {record.customer_invoice for record in self.repository.last(10)}
            self.assertNotIn("3001", invoices)
            self.assertIn("3002", invoices)
        finally:
            entradas_path.unlink(missing_ok=True)

    def test_skips_faturamento_ag_with_flexible_column_alias(self):

        entradas_path = FIXTURES / "entradas_faturamento_ag_alias.csv"

        entradas_path.write_text(

            "Transporte de Entrada,NF,FaturamentoAG\n"

            "abc123,2001,AG-XYZ\n"

            "def456,2002,\n",

            encoding="utf-8",

        )

        try:

            stats = self.service.import_spreadsheets(

                self.repository,

                entradas_source=str(entradas_path),

                descargas_source=str(DESCARGAS_FIXTURE),

                transportador_cnpj=DEFAULT_TRANSPORTADOR_CNPJ,

                discharge_date_start=date(2025, 1, 1),

                discharge_date_end=date(2025, 2, 28),

            )

            self.assertEqual(stats.excluded_faturamento_ag, 1)

            self.assertEqual(stats.imported, 1)

            invoices = {record.customer_invoice for record in self.repository.last(10)}

            self.assertNotIn("2001", invoices)

            self.assertIn("2002", invoices)

        finally:

            entradas_path.unlink(missing_ok=True)



    def test_cleanup_removes_existing_excluded_records_on_reimport(self):

        self.repository.upsert_many_values(

            [

                {

                    "customer_invoice": "1001",

                    "transport_code": "9001",

                    "source_kind": "Descarga/Entrada",

                    "nfse_number": "50001",

                    "upload_status": "Pendente",

                }

            ]

        )



        stats = self.service.import_spreadsheets(

            self.repository,

            entradas_source=str(ENTRADAS_FIXTURE),

            descargas_source=str(DESCARGAS_FIXTURE),

            transportador_cnpj=DEFAULT_TRANSPORTADOR_CNPJ,

            discharge_date_start=date(2025, 1, 1),

            discharge_date_end=date(2025, 2, 28),

        )



        self.assertEqual(stats.deleted_excluded, 1)

        invoices = {record.customer_invoice for record in self.repository.last(10)}

        self.assertNotIn("1001", invoices)



    def test_excluded_records_are_not_pending_for_upload(self):

        self.repository.upsert_many_values(

            [

                {

                    "customer_invoice": "1001",

                    "transport_code": "9001",

                    "source_kind": "Descarga/Entrada",

                    "nfse_number": "50001",

                    "upload_status": "Pendente",

                }

            ]

        )



        self.service.import_spreadsheets(

            self.repository,

            entradas_source=str(ENTRADAS_FIXTURE),

            descargas_source=str(DESCARGAS_FIXTURE),

            transportador_cnpj=DEFAULT_TRANSPORTADOR_CNPJ,

            discharge_date_start=date(2025, 1, 1),

            discharge_date_end=date(2025, 2, 28),

        )



        pending = self.repository.filter_records(

            {"status": "upload_pendente"},

            limit=100,

        )

        self.assertNotIn("1001", {record.customer_invoice for record in pending})





if __name__ == "__main__":

    unittest.main()

