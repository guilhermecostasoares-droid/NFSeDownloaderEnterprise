from __future__ import annotations

from app.repositories.erp_foundation_repository import ErpFoundationRepository
from app.services.financial_automation_service import FinancialAutomationService
from tests.helpers import MemoryDatabase


def _repository() -> ErpFoundationRepository:
    return ErpFoundationRepository(MemoryDatabase())


def _party(repository: ErpFoundationRepository, *, code: str = "PAR-001", party_type: str = "Fornecedor") -> int:
    return repository.create(
        "erp_parties",
        {
            "code": code,
            "name": f"{party_type} Teste",
            "party_type": party_type,
            "is_supplier": 1 if party_type == "Fornecedor" else 0,
            "is_customer": 1 if party_type == "Cliente" else 0,
            "is_payer": 1 if party_type == "Cliente" else 0,
        },
    )


def test_generates_payable_from_maintenance_order_once():
    repository = _repository()
    supplier_id = _party(repository)
    order_id = repository.create(
        "erp_maintenance_orders",
        {
            "order_number": "100",
            "asset_kind": "vehicle",
            "vehicle_id": 1,
            "supplier_id": supplier_id,
            "total_amount": 980.75,
            "due_at": "2026-08-10",
            "description": "Revisao preventiva",
        },
    )

    service = FinancialAutomationService(repository)
    first = service.ensure_payable_from_maintenance_order(order_id)
    second = service.ensure_payable_from_maintenance_order(order_id)

    payables = repository.list_records("erp_accounts_payable", term="OS-100")
    items = repository.list_records("erp_financial_automation_items")

    assert first["item_type"] == "Gerado"
    assert second["item_type"] == "Mantido"
    assert len(payables) == 1
    assert payables[0]["supplier_id"] == supplier_id
    assert payables[0]["amount"] == 980.75
    assert repository.find_by_id("erp_maintenance_orders", order_id)["payable_id"] == payables[0]["id"]
    assert {item["item_type"] for item in items} == {"Gerado", "Mantido"}


def test_blocks_maintenance_payable_without_supplier_or_amount():
    repository = _repository()
    order_id = repository.create(
        "erp_maintenance_orders",
        {
            "order_number": "101",
            "asset_kind": "vehicle",
            "vehicle_id": 1,
            "total_amount": 0,
        },
    )

    result = FinancialAutomationService(repository).ensure_payable_from_maintenance_order(order_id)

    assert result["item_type"] == "Bloqueado"
    assert result["status"] == "Aberto"
    assert repository.list_records("erp_accounts_payable") == []


def test_contract_generates_payable_or_receivable_by_contract_type():
    repository = _repository()
    supplier_id = _party(repository, code="FOR-001", party_type="Fornecedor")
    customer_id = _party(repository, code="CLI-001", party_type="Cliente")
    payable_contract_id = repository.create(
        "erp_contracts",
        {
            "contract_number": "FOR-2026",
            "party_id": supplier_id,
            "contract_type": "Fornecedor",
            "status": "Ativo",
            "value": 1200,
            "ends_at": "2026-08-30",
        },
    )
    receivable_contract_id = repository.create(
        "erp_contracts",
        {
            "contract_number": "CLI-2026",
            "party_id": customer_id,
            "contract_type": "Cliente",
            "status": "Ativo",
            "value": 4300,
            "ends_at": "2026-08-30",
        },
    )

    service = FinancialAutomationService(repository)
    payable_item = service.ensure_title_from_contract(payable_contract_id)
    receivable_item = service.ensure_title_from_contract(receivable_contract_id)

    assert payable_item["title_kind"] == "payable"
    assert receivable_item["title_kind"] == "receivable"
    assert repository.list_records("erp_accounts_payable", term="CTR-FOR-2026")[0]["amount"] == 1200
    assert repository.list_records("erp_accounts_receivable", term="CTR-CLI-2026")[0]["amount"] == 4300


def test_trip_and_fiscal_document_generate_receivables():
    repository = _repository()
    customer_id = _party(repository, code="CLI-001", party_type="Cliente")
    trip_id = repository.create(
        "erp_trips",
        {
            "trip_number": "TR-200",
            "status": "Planejada",
            "origin_address": "Origem",
            "destination_address": "Destino",
            "planned_departure_at": "2026-08-01",
            "recipient_id": customer_id,
            "freight_value": 2500,
        },
    )
    document_id = repository.create(
        "erp_transport_fiscal_documents",
        {
            "document_number": "57",
            "document_type": "CT-e",
            "status": "Emitido",
            "environment": "homologacao",
            "customer_id": customer_id,
            "total_amount": 3100,
            "issue_date": "2026-08-02",
        },
    )

    service = FinancialAutomationService(repository)
    trip_item = service.ensure_receivable_from_trip(trip_id)
    document_item = service.ensure_receivable_from_transport_document(document_id)

    assert trip_item["item_type"] == "Gerado"
    assert document_item["item_type"] == "Gerado"
    assert repository.list_records("erp_accounts_receivable", term="VIA-TR-200")[0]["amount"] == 2500
    assert repository.list_records("erp_accounts_receivable", term="DOC-CT-E-57")[0]["amount"] == 3100


def test_settle_titles_and_due_report():
    repository = _repository()
    supplier_id = _party(repository)
    customer_id = _party(repository, code="CLI-001", party_type="Cliente")
    payable_id = repository.create(
        "erp_accounts_payable",
        {
            "title_number": "PAG-001",
            "supplier_id": supplier_id,
            "amount": 700,
            "due_date": "2026-08-05",
            "status": "Aberto",
        },
    )
    repository.create(
        "erp_accounts_receivable",
        {
            "title_number": "REC-001",
            "customer_id": customer_id,
            "amount": 1500,
            "due_date": "2026-08-06",
            "status": "Faturado",
        },
    )

    service = FinancialAutomationService(repository)
    report_before = service.due_titles_report(date_from="2026-08-01", date_to="2026-08-31")
    settled = service.settle_payable(payable_id, paid_at="2026-08-04")
    report_after = service.due_titles_report(date_from="2026-08-01", date_to="2026-08-31")

    assert report_before["total_payable"] == 700
    assert report_before["total_receivable"] == 1500
    assert settled["status"] == "Pago"
    assert settled["paid_at"] == "2026-08-04"
    assert report_after["total_payable"] == 0
    assert repository.list_records("erp_financial_automation_items", term="Baixa")[0]["status"] == "Resolvido"


def test_run_automatic_financial_generation_summarizes_actions():
    repository = _repository()
    supplier_id = _party(repository)
    repository.create(
        "erp_maintenance_orders",
        {
            "order_number": "102",
            "asset_kind": "vehicle",
            "vehicle_id": 1,
            "supplier_id": supplier_id,
            "total_amount": 450,
        },
    )
    repository.create(
        "erp_trips",
        {
            "trip_number": "TR-BLOCK",
            "status": "Planejada",
            "origin_address": "Origem",
            "destination_address": "Destino",
            "planned_departure_at": "2026-08-01",
        },
    )

    result = FinancialAutomationService(repository).run_automatic_financial_generation(limit=20)

    assert result["processed"] >= 2
    assert result["generated"] >= 1
    assert result["blocked"] >= 1
