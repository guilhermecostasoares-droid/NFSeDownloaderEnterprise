import unittest
from datetime import date

from app.core.tenant_context import TenantContext
from app.repositories.service_invoice_repository import ServiceInvoiceRepository
from tests.helpers import MemoryDatabase


class ServiceInvoiceRepositoryFiltersTest(unittest.TestCase):
    def test_records_are_isolated_by_branch_scope(self):
        database = MemoryDatabase()
        branch_a = ServiceInvoiceRepository(
            database,
            tenant_context=TenantContext(company_id="empresa", branch_id="filial-a"),
        )
        branch_b = ServiceInvoiceRepository(
            database,
            tenant_context=TenantContext(company_id="empresa", branch_id="filial-b"),
        )

        branch_a.upsert_values(
            customer_invoice="1001",
            transport_code="TR1",
            nfse_number="500",
            management_group="A",
        )
        branch_b.upsert_values(
            customer_invoice="1001",
            transport_code="TR1",
            nfse_number="900",
            management_group="B",
        )

        self.assertEqual(branch_a.last(10)[0].nfse_number, "500")
        self.assertEqual(branch_b.last(10)[0].nfse_number, "900")
        self.assertEqual(branch_a.dashboard_statistics()["total"], 1)
        self.assertEqual(branch_b.dashboard_statistics()["total"], 1)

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

    def test_dashboard_statistics(self):
        repository = ServiceInvoiceRepository(MemoryDatabase())
        repository.upsert_many_values(
            [
                {
                    "customer_invoice": "1001",
                    "transport_code": "TR1",
                    "nfse_number": "500",
                    "model": "FOGUETINHO",
                    "management_group": "Transportes",
                    "xml_path": "/tmp/a.xml",
                    "pdf_path": "/tmp/a.pdf",
                    "upload_status": "Sim",
                },
                {
                    "customer_invoice": "1002",
                    "transport_code": "TR2",
                    "nfse_number": "501",
                    "model": "DEVOLUCAO",
                    "management_group": "Transportes",
                    "xml_path": "/tmp/b.xml",
                    "upload_status": "Pendente",
                },
                {
                    "customer_invoice": "1003",
                    "transport_code": "TR3",
                    "issue_status": "Erro",
                    "upload_status": "Erro",
                },
            ]
        )

        stats = repository.dashboard_statistics()

        self.assertEqual(stats["total"], 3)
        self.assertEqual(stats["by_status"]["sem_xml"], 1)
        self.assertEqual(stats["by_status"]["sem_pdf"], 2)
        self.assertEqual(stats["by_status"]["sem_nfse"], 1)
        self.assertEqual(stats["by_status"]["upload_pendente"], 1)
        self.assertEqual(stats["by_status"]["upload_concluido"], 1)
        self.assertEqual(stats["by_status"]["com_erro"], 1)
        self.assertEqual(len(stats["by_model"]), 3)
        models = {item["model"]: item["count"] for item in stats["by_model"]}
        self.assertEqual(models["FOGUETINHO"], 1)
        self.assertEqual(models["DEVOLUCAO"], 1)
        self.assertEqual(len(stats["by_group"]), 1)
        self.assertEqual(stats["by_group"][0]["management_group"], "Transportes")

    def test_filters_by_status(self):
        repository = ServiceInvoiceRepository(MemoryDatabase())
        repository.upsert_many_values(
            [
                {
                    "customer_invoice": "1001",
                    "transport_code": "TR1",
                    "nfse_number": "500",
                    "issue_date": date(2026, 6, 1),
                    "xml_path": "/tmp/a.xml",
                    "pdf_path": "",
                    "upload_status": "Pendente",
                },
                {
                    "customer_invoice": "1002",
                    "transport_code": "TR2",
                    "nfse_number": "501",
                    "issue_date": date(2026, 6, 2),
                    "xml_path": "/tmp/b.xml",
                    "pdf_path": "/tmp/b.pdf",
                    "upload_status": "Sim",
                },
                {
                    "customer_invoice": "1003",
                    "transport_code": "TR3",
                    "nfse_number": "",
                    "service_value": 200.0,
                    "issue_status": "Emissão Pendente",
                    "pdf_path": "/tmp/c.pdf",
                },
            ]
        )

        sem_pdf = repository.filter_records({"status": "sem_pdf"})
        self.assertEqual(len(sem_pdf), 1)
        self.assertEqual(sem_pdf[0].customer_invoice, "1001")

        upload_concluido = repository.filter_records({"status": "upload_concluido"})
        self.assertEqual(len(upload_concluido), 1)
        self.assertEqual(upload_concluido[0].customer_invoice, "1002")

        sem_nfse = repository.filter_records({"status": "sem_nfse"})
        self.assertEqual(len(sem_nfse), 1)
        self.assertEqual(sem_nfse[0].customer_invoice, "1003")

        emissao_pendente = repository.filter_records({"status": "emissao_pendente"})
        self.assertEqual(len(emissao_pendente), 1)
        self.assertEqual(emissao_pendente[0].customer_invoice, "1003")

        emissao_emitida = repository.filter_records({"status": "emissao_emitida"})
        self.assertEqual(len(emissao_emitida), 2)
        invoices = {row.customer_invoice for row in emissao_emitida}
        self.assertEqual(invoices, {"1001", "1002"})

        # Compatibilidade com chave antiga
        emissao_concluida = repository.filter_records({"status": "emissao_concluida"})
        self.assertEqual(len(emissao_concluida), 2)

        sem_custo = repository.filter_records({"status": "sem_custo_sap"})
        self.assertEqual(len(sem_custo), 0)

        pendente_arquivos = repository.filter_records({"status": "pendente_arquivos"})
        self.assertEqual(len(pendente_arquivos), 1)
        self.assertEqual(pendente_arquivos[0].customer_invoice, "1001")

    def test_filters_by_multiple_statuses(self):
        repository = ServiceInvoiceRepository(MemoryDatabase())
        repository.upsert_many_values(
            [
                {
                    "customer_invoice": "1001",
                    "transport_code": "TR1",
                    "nfse_number": "500",
                    "xml_path": "",
                    "pdf_path": "/tmp/a.pdf",
                    "payment_status": "Pendente",
                },
                {
                    "customer_invoice": "1002",
                    "transport_code": "TR2",
                    "nfse_number": "501",
                    "xml_path": "/tmp/b.xml",
                    "pdf_path": "/tmp/b.pdf",
                    "payment_status": "Pago",
                },
                {
                    "customer_invoice": "1003",
                    "transport_code": "TR3",
                    "nfse_number": "502",
                    "xml_path": "/tmp/c.xml",
                    "pdf_path": "/tmp/c.pdf",
                    "payment_status": "",
                },
            ]
        )

        rows = repository.filter_records(
            {"status": ["sem_xml", "pagamento_pendente"]}
        )
        invoices = {row.customer_invoice for row in rows}

        self.assertEqual(invoices, {"1001"})

    def test_filters_upload_and_payment_pending_with_and_logic(self):
        repository = ServiceInvoiceRepository(MemoryDatabase())
        repository.upsert_many_values(
            [
                {
                    "customer_invoice": "2001",
                    "transport_code": "TR1",
                    "nfse_number": "500",
                    "upload_status": "Sim",
                    "payment_status": "Pendente",
                },
                {
                    "customer_invoice": "2002",
                    "transport_code": "TR2",
                    "nfse_number": "501",
                    "upload_status": "Pendente",
                    "payment_status": "Pendente",
                },
                {
                    "customer_invoice": "2003",
                    "transport_code": "TR3",
                    "nfse_number": "502",
                    "upload_status": "Pendente",
                    "payment_status": "Pago",
                },
            ]
        )

        rows = repository.filter_records(
            {"status": ["upload_pendente", "pagamento_pendente"]}
        )
        invoices = {row.customer_invoice for row in rows}

        self.assertEqual(invoices, {"2002"})

    def test_upload_pendente_excludes_upload_sim(self):
        repository = ServiceInvoiceRepository(MemoryDatabase())
        repository.upsert_many_values(
            [
                {
                    "customer_invoice": "3001",
                    "transport_code": "TR1",
                    "nfse_number": "600",
                    "upload_status": "Sim",
                    "payment_status": "Pendente",
                },
            ]
        )

        rows = repository.filter_records({"status": "upload_pendente"})
        self.assertEqual(rows, [])

    def test_filters_by_single_search_term_partial_match(self):
        repository = ServiceInvoiceRepository(MemoryDatabase())
        repository.upsert_many_values(
            [
                {
                    "customer_invoice": "2051949",
                    "transport_code": "6102555395",
                    "nfse_number": "38839",
                    "customer_name": "Arcelor Mittal",
                },
                {
                    "customer_invoice": "2053000",
                    "transport_code": "6102555396",
                    "nfse_number": "38999",
                    "customer_name": "Outra Empresa",
                },
            ]
        )

        rows = repository.filter_records({"search_terms": ["883"]})
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].nfse_number, "38839")

        rows = repository.filter_records({"search_terms": ["Arcelor"]})
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].customer_name, "Arcelor Mittal")

    def test_filters_by_multiple_numeric_search_terms(self):
        repository = ServiceInvoiceRepository(MemoryDatabase())
        repository.upsert_many_values(
            [
                {
                    "customer_invoice": "2051949",
                    "transport_code": "6102555395",
                    "nfse_number": "38839",
                },
                {
                    "customer_invoice": "2053000",
                    "transport_code": "6102555396",
                    "nfse_number": "38999",
                },
                {
                    "customer_invoice": "2054000",
                    "transport_code": "6102555397",
                    "nfse_number": "39001",
                },
            ]
        )

        rows = repository.filter_records(
            {"search_terms": ["38839", "39001"]}
        )
        numbers = {row.nfse_number for row in rows}
        self.assertEqual(numbers, {"38839", "39001"})

    def test_multiple_search_terms_use_exact_numeric_match(self):
        repository = ServiceInvoiceRepository(MemoryDatabase())
        repository.upsert_many_values(
            [
                {
                    "customer_invoice": "2051949",
                    "transport_code": "6102555395",
                    "nfse_number": "38839",
                },
                {
                    "customer_invoice": "2053000",
                    "transport_code": "6102555396",
                    "nfse_number": "138839",
                },
            ]
        )

        rows = repository.filter_records(
            {"search_terms": ["38839", "6102555395"]}
        )
        numbers = {row.nfse_number for row in rows}
        self.assertEqual(numbers, {"38839"})

    def test_search_terms_combine_with_status_filter(self):
        repository = ServiceInvoiceRepository(MemoryDatabase())
        repository.upsert_many_values(
            [
                {
                    "customer_invoice": "1001",
                    "transport_code": "TR1",
                    "nfse_number": "500",
                    "xml_path": "",
                    "pdf_path": "/tmp/a.pdf",
                },
                {
                    "customer_invoice": "1002",
                    "transport_code": "TR2",
                    "nfse_number": "501",
                    "xml_path": "/tmp/b.xml",
                    "pdf_path": "/tmp/b.pdf",
                },
            ]
        )

        rows = repository.filter_records(
            {
                "search_terms": ["500", "501"],
                "status": "sem_xml",
            }
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].customer_invoice, "1001")


if __name__ == "__main__":
    unittest.main()
