from __future__ import annotations

from app.repositories.erp_foundation_repository import ErpFoundationRepository
from app.services.appsheet.checklists_operacionais import (
    CHECKLIST_SAIDA_TABLE,
    CHECKLIST_VEICULO_TABLE,
)
from app.services.operational_readiness_service import OperationalReadinessService
from tests.helpers import MemoryDatabase


def _approved_checklist(table_name: str) -> dict:
    from app.services.appsheet.checklists_operacionais import OPERATIONAL_CHECKLIST_BY_TABLE

    spec = OPERATIONAL_CHECKLIST_BY_TABLE[table_name]
    row = {
        spec.key_column: f"{table_name}-1",
        "TransporteId": "TR-001",
        "DataHora": "2026-07-28T08:00:00",
        "Responsavel": "Operador",
        "Motorista": "Motorista Teste",
        "PlacaCavalo": "ABC1D23",
        "ResultadoGeral": "Aprovado",
        "Status": "Concluido",
        "FotosObrigatorias": "Sim" if spec.requires_photos else "Nao se aplica",
    }
    for index in range(1, len(spec.items) + 1):
        row[f"Item{index:02d}"] = "S"
    return row


def _repository() -> tuple[MemoryDatabase, ErpFoundationRepository]:
    database = MemoryDatabase()
    return database, ErpFoundationRepository(database)


def _party(repository: ErpFoundationRepository) -> int:
    return repository.create(
        "erp_parties",
        {
            "code": "TER-001",
            "name": "Terceiro Teste",
            "party_type": "Terceiro",
        },
    )


def _driver(repository: ErpFoundationRepository, *, cnh_expires_at: str = "2099-12-31") -> int:
    return repository.create(
        "erp_drivers",
        {
            "code": "MOT-001",
            "name": "Motorista Teste",
            "document": "12345678901",
            "cnh_number": "123456789",
            "cnh_expires_at": cnh_expires_at,
            "status": "Ativo",
        },
    )


def _vehicle(repository: ErpFoundationRepository) -> int:
    return repository.create(
        "erp_vehicles",
        {
            "code": "VEI-001",
            "plate": "ABC1D23",
            "vehicle_type": "Cavalo",
            "status": "Ativo",
            "document_expires_at": "2099-12-31",
        },
    )


def _contract(repository: ErpFoundationRepository, party_id: int) -> int:
    return repository.create(
        "erp_contracts",
        {
            "contract_number": "CTR-001",
            "party_id": party_id,
            "contract_type": "Terceiro",
            "status": "Ativo",
            "ends_at": "2099-12-31",
        },
    )


def _cte(repository: ErpFoundationRepository) -> int:
    return repository.create(
        "erp_transport_fiscal_documents",
        {
            "document_number": "123",
            "document_type": "CT-e",
            "status": "Emitido",
            "environment": "homologacao",
            "model": "57",
            "series": "1",
            "issuer_cnpj": "12345678000123",
            "access_key": "31260712345678000123570010000001231000001234",
            "protocol": "131000000000001",
        },
    )


def _trip(repository: ErpFoundationRepository, **overrides) -> int:
    values = {
        "trip_number": "TR-001",
        "status": "Planejada",
        "trip_type": "Operacional",
        "operation_origin": "Carregamento",
        "origin_address": "Origem",
        "destination_address": "Destino",
        "planned_departure_at": "2026-07-28T08:00:00",
    }
    if "vehicle_id" not in overrides:
        values["vehicle_id"] = _vehicle(repository)
    if "driver_id" not in overrides:
        values["driver_id"] = _driver(repository)
    if "third_party_contract_id" not in overrides:
        values["third_party_contract_id"] = _contract(repository, _party(repository))
    if "cte_document_ids" not in overrides:
        values["cte_document_ids"] = str(_cte(repository))
    values.update(overrides)
    return repository.create("erp_trips", values)


def test_trip_readiness_passes_with_core_dependencies_and_checklists():
    database, repository = _repository()
    try:
        trip_id = _trip(repository)
        result = OperationalReadinessService(repository).evaluate_trip(
            trip_id,
            checklist_rows_by_table={
                CHECKLIST_SAIDA_TABLE: [_approved_checklist(CHECKLIST_SAIDA_TABLE)],
                CHECKLIST_VEICULO_TABLE: [_approved_checklist(CHECKLIST_VEICULO_TABLE)],
            },
        )

        assert result.blocked is False
        assert "Veiculo apto." in result.approved
        assert "Motorista apto." in result.approved
        assert "Checklists operacionais aprovados." in result.approved
    finally:
        database.close()


def test_trip_readiness_blocks_expired_driver_and_missing_checklists():
    database, repository = _repository()
    try:
        expired_driver_id = _driver(repository, cnh_expires_at="2020-01-01")
        trip_id = _trip(repository, driver_id=expired_driver_id)
        result = OperationalReadinessService(repository).evaluate_trip(trip_id)

        assert result.blocked is True
        assert any("CNH do motorista" in message for message in result.blocks)
        assert any("Liberacao bloqueada" in message for message in result.blocks)
    finally:
        database.close()


def test_trip_readiness_persists_blocks_alerts_and_approved_items():
    database, repository = _repository()
    try:
        trip_id = _trip(repository)
        result = OperationalReadinessService(repository).evaluate_and_persist_trip(trip_id)
        rows = repository.list_records("erp_trip_readiness_items")

        assert result["blocked"] is True
        assert result["persisted_items"] == len(rows)
        assert any(row["item_type"] == "Bloqueio" for row in rows)
        assert any(row["item_type"] == "Aprovado" for row in rows)

        second = OperationalReadinessService(repository).evaluate_and_persist_trip(trip_id)
        rows_again = repository.list_records("erp_trip_readiness_items")

        assert second["persisted_items"] == len(rows_again)
        assert len(rows_again) == len(rows)
    finally:
        database.close()


def test_trip_readiness_warns_when_manual_vehicle_and_driver_are_not_master_linked():
    database, repository = _repository()
    try:
        trip_id = _trip(
            repository,
            vehicle_id=None,
            driver_id=None,
            tractor_plate="ABC1D23",
            driver_name="Motorista Manual",
            driver_document="12345678901",
        )
        result = OperationalReadinessService(repository).evaluate_trip(
            trip_id,
            checklist_rows_by_table={
                CHECKLIST_SAIDA_TABLE: [_approved_checklist(CHECKLIST_SAIDA_TABLE)],
                CHECKLIST_VEICULO_TABLE: [_approved_checklist(CHECKLIST_VEICULO_TABLE)],
            },
        )

        assert result.blocked is False
        assert any("sem vinculo ao cadastro de frota" in message for message in result.warnings)
        assert any("sem vinculo ao cadastro de condutores" in message for message in result.warnings)
    finally:
        database.close()


def test_prepare_trip_master_data_creates_driver_vehicle_and_links_trip():
    database, repository = _repository()
    try:
        trip_id = _trip(
            repository,
            vehicle_id=None,
            driver_id=None,
            tractor_plate="abc-1d23",
            driver_name="Motorista Automatico",
            driver_document="123.456.789-01",
        )

        result = OperationalReadinessService(repository).prepare_trip_master_data(trip_id)
        trip = repository.find_by_id("erp_trips", trip_id)
        vehicles = repository.list_records("erp_vehicles", term="ABC1D23")
        drivers = repository.list_records("erp_drivers", term="12345678901")

        assert result["updated_fields"]["vehicle_id"] == vehicles[0]["id"]
        assert result["updated_fields"]["driver_id"] == drivers[0]["id"]
        assert trip["vehicle_id"] == vehicles[0]["id"]
        assert trip["driver_id"] == drivers[0]["id"]
        assert any("criado automaticamente" in action for action in result["actions"])
    finally:
        database.close()


def test_prepare_trip_master_data_reuses_existing_driver_vehicle():
    database, repository = _repository()
    try:
        vehicle_id = _vehicle(repository)
        driver_id = _driver(repository)
        trip_id = _trip(
            repository,
            vehicle_id=None,
            driver_id=None,
            tractor_plate="ABC1D23",
            driver_name="Motorista Teste",
            driver_document="12345678901",
        )

        result = OperationalReadinessService(repository).prepare_trip_master_data(trip_id)
        trip = repository.find_by_id("erp_trips", trip_id)

        assert result["updated_fields"] == {"vehicle_id": vehicle_id, "driver_id": driver_id}
        assert trip["vehicle_id"] == vehicle_id
        assert trip["driver_id"] == driver_id
        assert any("cadastro existente" in action for action in result["actions"])
    finally:
        database.close()


def test_prepare_trip_master_data_creates_trip_receivable_once():
    database, repository = _repository()
    try:
        customer_id = repository.create(
            "erp_parties",
            {
                "code": "CLI-001",
                "name": "Cliente Teste",
                "party_type": "Cliente",
                "is_customer": 1,
                "is_payer": 1,
            },
        )
        trip_id = _trip(repository, recipient_id=customer_id, freight_value=2500)

        first = OperationalReadinessService(repository).prepare_trip_master_data(trip_id)
        second = OperationalReadinessService(repository).prepare_trip_master_data(trip_id)
        receivables = repository.list_records("erp_accounts_receivable", term="VIA-TR-001")

        assert len(receivables) == 1
        assert receivables[0]["customer_id"] == customer_id
        assert receivables[0]["source_type"] == "trip"
        assert receivables[0]["source_id"] == str(trip_id)
        assert receivables[0]["amount"] == 2500
        assert any("criada automaticamente" in action for action in first["actions"])
        assert any("ja existia" in action for action in second["actions"])
    finally:
        database.close()


def test_prepare_planned_operations_processes_planned_trips_only():
    database, repository = _repository()
    try:
        planned_id = _trip(
            repository,
            vehicle_id=None,
            driver_id=None,
            tractor_plate="ABC1D23",
            driver_name="Motorista Planejado",
            driver_document="12345678901",
        )
        _trip(
            repository,
            trip_number="TR-CANCELADA",
            status="Cancelada",
            third_party_contract_id=None,
            vehicle_id=None,
            driver_id=None,
            cte_document_ids="",
        )

        result = OperationalReadinessService(repository).prepare_planned_operations()
        planned = repository.find_by_id("erp_trips", planned_id)
        readiness_rows = repository.list_records("erp_trip_readiness_items")

        assert result["processed"] == 1
        assert planned["vehicle_id"]
        assert planned["driver_id"]
        assert readiness_rows
        assert {row["trip_number"] for row in readiness_rows} == {"TR-001"}
    finally:
        database.close()
