import unittest
from datetime import date
from pathlib import Path

from app.core.tenant_context import TenantContext
from app.repositories.erp_foundation_repository import ErpFoundationRepository
from app.repositories.service_invoice_repository import ServiceInvoiceRepository
from app.services.erp_foundation_service import ErpFoundationService
from app.services.management_upload_import_service import (
    ManagementUploadImportService,
    SapUploadImportRow,
    build_sap_transport_description,
    format_sap_date,
)
from tests.helpers import MemoryDatabase

FIXTURES = Path(__file__).resolve().parent / "fixtures"
SAP_FIXTURE = FIXTURES / "sap_upload_import.csv"
SAP_EXPORT_3_FIXTURE = FIXTURES / "sap_export_3_style.csv"
REAL_SAP_FILE = Path(r"c:\Users\user\Downloads\export (3).xlsx")


class ManagementUploadImportTest(unittest.TestCase):
    def setUp(self):
        self.db = MemoryDatabase()
        self.repository = ServiceInvoiceRepository(self.db)
        self.relationship_repository = ErpFoundationRepository(
            self.db,
            tenant_context=TenantContext(),
        )
        self.relationship_service = ErpFoundationService(self.relationship_repository)
        self.service = ManagementUploadImportService()

    def tearDown(self):
        self.db.close()

    def _create_relationship(self, code="9840"):
        self.relationship_service.create_record(
            "party",
            {
                "code": code,
                "document": "17469701006612",
                "municipal_registration": "94102",
                "name": "ARCELORMITTAL BRASIL S/A",
                "party_type": "Cliente",
                "is_customer": True,
                "is_payer": True,
                "address_street": "AV GETULIO VARGAS",
                "address_number": "100",
                "address_district": "CENTRO INDUSTRIAL",
                "city": "JOAO MONLEVADE",
                "state": "MG",
                "address_zip": "35930900",
                "municipality_code": "3136207",
            }
        )

    def test_build_sap_transport_description(self):
        description = build_sap_transport_description(
            nota_fiscal="2051949",
            data_nf=date(2026, 5, 21),
            transporte="6102555395",
            centro="9840",
        )
        self.assertIn("2051949", description)
        self.assertIn("21.05.2026", description)
        self.assertIn("6102555395", description)
        self.assertIn("9840", description)
        self.assertIn("JOAO MONLEVADE-MG", description)

    def test_format_sap_date(self):
        self.assertEqual(format_sap_date(date(2026, 5, 21)), "21.05.2026")
        self.assertEqual(format_sap_date(None), "")

    def test_load_upload_rows_from_fixture(self):
        rows = self.service.load_upload_rows(str(SAP_FIXTURE))
        target = next(row for row in rows if row.customer_invoice == "2051949")

        self.assertEqual(len(rows), 3)
        self.assertEqual(target.transport_code, "6102555395")
        self.assertEqual(target.nfse_number, "38839")
        self.assertTrue(target.upload_completed)
        self.assertEqual(target.center, "9840")
        self.assertEqual(target.service_value, 894.24)
        self.assertEqual(target.customer_invoice_issue_date, date(2026, 5, 21))
        self.assertEqual(target.municipal_service, "16.02")
        self.assertEqual(target.national_service, "160201")
        self.assertIn("2051949", target.description)

        pending = next(row for row in rows if row.customer_invoice == "2050980")
        self.assertFalse(pending.upload_completed)
        self.assertEqual(pending.service_value, 894.26)

        stats = self.service.last_parse_stats
        self.assertEqual(stats["rows_in_spreadsheet"], 3)
        self.assertEqual(stats["parsed_rows"], 3)
        self.assertEqual(stats["upload_completed_rows"], 2)
        self.assertEqual(stats["skipped_without_nfse"], 1)

    def test_apply_sap_update_maps_fields_and_tomador(self):
        self._create_relationship()
        self.repository.upsert_many_values(
            [
                {
                    "customer_invoice": "2051949",
                    "transport_code": "6102555395",
                    "upload_status": "Pendente",
                    "issue_status": "Pendente",
                },
            ]
        )

        rows = self.service.load_upload_rows(str(SAP_FIXTURE))
        target = next(row for row in rows if row.customer_invoice == "2051949")
        stats = self.repository.apply_upload_status_from_sap(
            [target],
            recipient_repository=self.relationship_repository,
        )

        self.assertEqual(stats["updated"], 1)
        self.assertEqual(stats["fields_updated"], 1)
        self.assertEqual(stats["tomador_not_found"], 0)

        updated = self.repository.filter_records(
            {"customer_invoice_start": "2051949", "customer_invoice_end": "2051949"}
        )[0]
        self.assertEqual(updated.upload_status, "Sim")
        self.assertEqual(updated.nfse_number, "38839")
        self.assertEqual(updated.issue_status, "Emitida")
        self.assertEqual(updated.center, "9840")
        self.assertEqual(updated.service_value, 894.24)
        self.assertEqual(updated.municipal_service, "16.02")
        self.assertEqual(updated.national_service, "160201")
        self.assertEqual(updated.customer_name, "ARCELORMITTAL BRASIL S/A")
        self.assertEqual(updated.customer_document, "17469701006612")
        self.assertEqual(updated.customer_invoice_issue_date, date(2026, 5, 21))
        self.assertIn("6102555395", updated.description)

    def test_apply_sap_update_without_nfse_updates_fields_only(self):
        self._create_relationship()
        self.repository.upsert_many_values(
            [
                {
                    "customer_invoice": "2050980",
                    "transport_code": "6102551643",
                    "upload_status": "Pendente",
                    "issue_status": "Pendente",
                },
            ]
        )

        rows = self.service.load_upload_rows(str(SAP_FIXTURE))
        target = next(row for row in rows if row.customer_invoice == "2050980")
        stats = self.repository.apply_upload_status_from_sap(
            [target],
            recipient_repository=self.relationship_repository,
        )

        self.assertEqual(stats["updated"], 1)
        updated = self.repository.filter_records(
            {"customer_invoice_start": "2050980", "customer_invoice_end": "2050980"}
        )[0]
        self.assertEqual(updated.upload_status, "Pendente")
        self.assertEqual(updated.center, "9840")
        self.assertEqual(updated.service_value, 894.26)
        self.assertEqual(updated.customer_name, "ARCELORMITTAL BRASIL S/A")

    def test_apply_sap_update_counts_tomador_not_found(self):
        self.repository.upsert_many_values(
            [
                {
                    "customer_invoice": "9999999",
                    "transport_code": "123",
                    "upload_status": "Pendente",
                },
            ]
        )

        rows = self.service.load_upload_rows(str(SAP_FIXTURE))
        target = next(row for row in rows if row.customer_invoice == "9999999")
        stats = self.repository.apply_upload_status_from_sap(
            [target],
            recipient_repository=self.relationship_repository,
        )

        self.assertEqual(stats["tomador_not_found"], 1)
        self.assertEqual(stats["updated"], 1)
        updated = self.repository.filter_records(
            {"customer_invoice_start": "9999999", "customer_invoice_end": "9999999"}
        )[0]
        self.assertEqual(updated.center, "9999")
        self.assertEqual(updated.customer_name, "")

    def test_load_upload_rows_from_export_3_style_fixture(self):
        rows = self.service.load_upload_rows(str(SAP_EXPORT_3_FIXTURE))
        pending = next(row for row in rows if row.customer_invoice == "2054297")

        self.assertEqual(pending.transport_code, "6102561865")
        self.assertFalse(pending.upload_completed)
        self.assertEqual(pending.center, "9840")
        self.assertEqual(pending.service_value, 894.25)
        self.assertEqual(pending.customer_invoice_issue_date, date(2026, 6, 1))

        completed = next(row for row in rows if row.customer_invoice == "2051949")
        self.assertTrue(completed.upload_completed)
        self.assertEqual(completed.nfse_number, "38839")

    def test_apply_sap_update_fallback_when_transport_missing_in_db(self):
        self._create_relationship()
        self.repository.upsert_many_values(
            [
                {
                    "customer_invoice": "2054297",
                    "transport_code": "",
                    "upload_status": "Pendente",
                    "issue_status": "Pendente",
                },
            ]
        )

        rows = self.service.load_upload_rows(str(SAP_EXPORT_3_FIXTURE))
        target = next(row for row in rows if row.customer_invoice == "2054297")
        stats = self.repository.apply_upload_status_from_sap(
            [target],
            recipient_repository=self.relationship_repository,
        )

        self.assertEqual(stats["matched"], 1)
        self.assertEqual(stats["updated"], 1)
        self.assertEqual(stats["not_found"], 0)

        updated = self.repository.filter_records(
            {"customer_invoice_start": "2054297", "customer_invoice_end": "2054297"}
        )[0]
        self.assertEqual(updated.transport_code, "6102561865")
        self.assertEqual(updated.center, "9840")
        self.assertEqual(updated.service_value, 894.25)
        self.assertEqual(updated.customer_name, "ARCELORMITTAL BRASIL S/A")
        self.assertEqual(updated.upload_status, "Pendente")
        self.assertEqual(updated.issue_status, "Emissão Pendente")

    def test_apply_sap_update_matches_concatenated_entrada_transport(self):
        self._create_relationship()
        self.repository.upsert_many_values(
            [
                {
                    "customer_invoice": "2063936",
                    "transport_code": "6102586922",
                    "nfse_number": "39238",
                    "upload_status": "Sim",
                    "issue_status": "Concluída",
                    "center": "9840",
                    "service_value": 174.86,
                    "customer_name": "ARCELORMITTAL BRASIL S/A",
                    "source_kind": "XML Portal Nacional",
                },
            ]
        )
        self.repository.upsert_entrada_import_records(
            [
                {
                    "customer_invoice": "2063936",
                    "transport_code": "61025857656102586922",
                    "source_row": 14076,
                    "source_file": "entradas.csv",
                },
            ]
        )

        rows = self.service.load_upload_rows(str(SAP_EXPORT_3_FIXTURE))
        target = SapUploadImportRow(
            customer_invoice="2063936",
            transport_code="6102586922",
            nfse_number="39238",
            upload_completed=True,
            customer_invoice_issue_date=date(2026, 7, 1),
            center="9840",
            service_value=174.86,
            description=build_sap_transport_description(
                nota_fiscal="2063936",
                data_nf=date(2026, 7, 1),
                transporte="6102586922",
                centro="9840",
            ),
        )
        stats = self.repository.apply_upload_status_from_sap(
            [target],
            recipient_repository=self.relationship_repository,
        )

        self.assertEqual(stats["matched"], 1)
        self.assertGreaterEqual(stats["updated"], 1)

        records = self.repository.filter_records(
            {"customer_invoice_start": "2063936", "customer_invoice_end": "2063936"}
        )
        entrada = next(record for record in records if record.source_kind == "Descarga/Entrada")
        complete = next(record for record in records if record.source_kind == "XML Portal Nacional")

        self.assertEqual(entrada.transport_code, "61025857656102586922")
        self.assertEqual(entrada.center, "9840")
        self.assertEqual(entrada.service_value, 174.86)
        self.assertEqual(entrada.customer_name, "ARCELORMITTAL BRASIL S/A")
        self.assertEqual(entrada.nfse_number, "39238")
        self.assertEqual(entrada.upload_status, "Sim")
        self.assertEqual(complete.transport_code, "6102586922")

    def test_transport_codes_match_suffix(self):
        self.assertTrue(
            ServiceInvoiceRepository._transport_codes_match(
                "61025857656102586922",
                "6102586922",
            )
        )
        self.assertTrue(
            ServiceInvoiceRepository._transport_codes_match(
                "6102586922",
                "6102586922",
            )
        )
        self.assertFalse(
            ServiceInvoiceRepository._transport_codes_match(
                "6102585765",
                "6102586922",
            )
        )

    def test_match_by_customer_invoice_without_transport(self):
        self._create_relationship()
        self.repository.upsert_many_values(
            [
                {
                    "customer_invoice": "2051949",
                    "transport_code": "9999999999",
                    "upload_status": "Pendente",
                },
            ]
        )

        rows = self.service.load_upload_rows(str(SAP_FIXTURE))
        target = next(row for row in rows if row.customer_invoice == "2051949")
        stats = self.repository.apply_upload_status_from_sap(
            [target],
            recipient_repository=self.relationship_repository,
        )

        self.assertEqual(stats["matched"], 1)
        self.assertEqual(stats["updated"], 1)
        self.assertEqual(stats["not_found"], 0)
        updated = self.repository.filter_records(
            {"customer_invoice_start": "2051949", "customer_invoice_end": "2051949"}
        )[0]
        self.assertEqual(updated.transport_code, "6102555395")

    def test_filters_by_upload_status(self):
        self.repository.upsert_many_values(
            [
                {
                    "customer_invoice": "1001",
                    "transport_code": "TR1",
                    "nfse_number": "7601",
                    "upload_status": "Pendente",
                },
                {
                    "customer_invoice": "1002",
                    "transport_code": "TR2",
                    "nfse_number": "7602",
                    "upload_status": "Sim",
                },
            ]
        )

        pending = self.repository.filter_records({"status": "upload_pendente"})
        completed = self.repository.filter_records({"status": "upload_concluido"})

        self.assertEqual(len(pending), 1)
        self.assertEqual(pending[0].customer_invoice, "1001")
        self.assertEqual(len(completed), 1)
        self.assertEqual(completed[0].customer_invoice, "1002")

    @unittest.skipUnless(REAL_SAP_FILE.is_file(), "Planilha SAP real indisponível")
    def test_sap_import_sets_nfse_and_issue_status(self):
        self._create_relationship()
        self.repository.upsert_many_values(
            [
                {
                    "customer_invoice": "2051949",
                    "transport_code": "6102555395",
                    "upload_status": "Pendente",
                    "issue_status": "Pendente",
                },
            ]
        )

        rows = self.service.load_upload_rows(str(REAL_SAP_FILE))
        target = next(
            (row for row in rows if row.customer_invoice == "2051949"),
            None,
        )
        if target is None:
            self.skipTest("NF 2051949 ausente na planilha SAP real.")
        stats = self.repository.apply_upload_status_from_sap(
            [target],
            recipient_repository=self.relationship_repository,
        )

        self.assertEqual(stats["updated"], 1)
        updated = self.repository.filter_records(
            {"customer_invoice_start": "2051949", "customer_invoice_end": "2051949"}
        )
        self.assertEqual(updated[0].upload_status, "Sim")
        self.assertEqual(updated[0].nfse_number, "38839")
        self.assertEqual(updated[0].issue_status, "Emitida")

    @unittest.skipUnless(REAL_SAP_FILE.is_file(), "Planilha SAP real indisponível")
    def test_apply_upload_status_from_sap(self):
        self._create_relationship()
        self.repository.upsert_many_values(
            [
                {
                    "customer_invoice": "2054297",
                    "transport_code": "",
                    "upload_status": "Pendente",
                    "issue_status": "Pendente",
                },
            ]
        )

        rows = self.service.load_upload_rows(str(REAL_SAP_FILE))
        target = next(row for row in rows if row.customer_invoice == "2054297")
        stats = self.repository.apply_upload_status_from_sap(
            [target],
            recipient_repository=self.relationship_repository,
        )

        self.assertEqual(stats["matched"], 1)
        self.assertEqual(stats["updated"], 1)
        updated = self.repository.filter_records(
            {"customer_invoice_start": "2054297", "customer_invoice_end": "2054297"}
        )
        self.assertEqual(updated[0].transport_code, "6102561865")
        self.assertEqual(updated[0].center, "9840")

    @unittest.skipUnless(REAL_SAP_FILE.is_file(), "Planilha SAP real indisponível")
    def test_load_upload_rows_normalizes_leading_zeros(self):
        rows = self.service.load_upload_rows(str(REAL_SAP_FILE))
        sample = next(row for row in rows if row.customer_invoice == "2054297")
        self.assertEqual(sample.transport_code, "6102561865")
        self.assertFalse(sample.upload_completed)
        self.assertEqual(sample.center, "9840")

        parse_stats = self.service.last_parse_stats
        self.assertEqual(parse_stats["rows_in_spreadsheet"], 285)
        self.assertEqual(parse_stats["parsed_rows"], len(rows))
        self.assertGreater(parse_stats["upload_completed_rows"], 0)
        self.assertGreater(parse_stats["skipped_without_nfse"], 0)


if __name__ == "__main__":
    unittest.main()
