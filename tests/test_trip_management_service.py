import json

from app.repositories.erp_foundation_repository import ErpFoundationRepository
from app.services.trip_management_service import TripManagementService
from tests.helpers import MemoryDatabase


def _service():
    database = MemoryDatabase()
    repository = ErpFoundationRepository(database)
    service = TripManagementService(repository, {})
    return database, repository, service


def _cte(repository):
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
            "customer_id": None,
            "carrier_id": None,
            "vehicle_id": None,
            "driver_id": None,
            "source_type": "cte_batch",
            "source_id": "",
            "xml_path": "",
            "pdf_path": "",
            "issue_date": "2026-07-17T10:00:00-03:00",
            "total_amount": 1500,
            "access_key": "31260712345678000123570010000001231000001234",
            "protocol": "131000000000001",
            "rejection_code": "",
            "rejection_message": "",
            "payload_json": json.dumps(
                {
                    "transport_number": "TR-900",
                    "vehicle_plate": "ABC1D23",
                    "origin_address": "Usina A",
                    "origin_city": "Belo Horizonte",
                    "origin_state": "MG",
                    "destination_address": "Terminal B",
                    "destination_city": "Joao Monlevade",
                    "destination_state": "MG",
                    "freight_value": 1500,
                    "cargo_value": 10000,
                    "gross_weight": 20000,
                    "volumes": 2,
                }
            ),
            "validation_status": "Sincronizado",
            "validation_errors": "",
            "signed_xml_path": "",
            "notes": "",
        },
    )


def _party(repository, *, code, name, document, city, state, street, number, zip_code, party_type="Parceiro"):
    return repository.create(
        "erp_parties",
        {
            "code": code,
            "name": name,
            "document": document,
            "party_type": party_type,
            "city": city,
            "state": state,
            "address_street": street,
            "address_number": number,
            "address_zip": zip_code,
            "active": 1,
        },
    )


def test_calculate_distance_uses_coordinates_haversine():
    _database, _repository, service = _service()
    try:
        result = service.calculate_distance(
            {
                "origin_latitude": "-19.916681",
                "origin_longitude": "-43.934493",
                "destination_latitude": "-19.812222",
                "destination_longitude": "-43.173611",
            }
        )
        assert result["distance_source"] == "haversine"
        assert result["distance_km"] > 70
    finally:
        _database.close()


def test_create_route_calculates_distance_from_coordinates():
    database, repository, service = _service()
    try:
        route_id = service.create_route(
            {
                "route_code": "BH-JM",
                "name": "BH para Joao Monlevade",
                "origin_address": "Belo Horizonte",
                "origin_latitude": "-19.916681",
                "origin_longitude": "-43.934493",
                "destination_address": "Joao Monlevade",
                "destination_latitude": "-19.812222",
                "destination_longitude": "-43.173611",
            }
        )
        route = repository.find_by_id("erp_routes", route_id)
        assert route["distance_km"] > 70
        assert route["distance_source"] == "haversine"
    finally:
        database.close()


def test_create_trip_from_cte_prefills_and_links_document():
    database, repository, service = _service()
    try:
        cte_id = _cte(repository)
        suggestion = service.suggest_trip_from_cte(cte_id)
        assert suggestion["values"]["trip_number"] == "TR-900"
        assert suggestion["values"]["tractor_plate"] == "ABC1D23"

        trip_id = service.create_trip_from_cte(
            cte_id,
            {
                "operation_origin": "usina",
                "driver_name": "Motorista Teste",
                "driver_document": "12345678901",
            },
        )
        trip = repository.find_by_id("erp_trips", trip_id)
        links = repository.list_records("erp_trip_cte_links")

        assert trip["trip_number"] == "TR-900"
        assert trip["origin_city"] == "Belo Horizonte"
        assert trip["destination_city"] == "Joao Monlevade"
        assert trip["cte_document_ids"] == str(cte_id)
        assert links[0]["trip_id"] == trip_id
        assert links[0]["cte_document_id"] == cte_id
    finally:
        database.close()


def test_create_trip_from_cte_uses_sender_and_recipient_party_addresses():
    database, repository, service = _service()
    try:
        _party(
            repository,
            code="REM-001",
            name="Remetente Siderurgia",
            document="11111111000191",
            city="Ouro Branco",
            state="MG",
            street="Rodovia dos Inconfidentes",
            number="1000",
            zip_code="36420000",
        )
        recipient_id = _party(
            repository,
            code="REC-001",
            name="Recebedor Industrial",
            document="22222222000192",
            city="Contagem",
            state="MG",
            street="Avenida Industrial",
            number="200",
            zip_code="32210000",
            party_type="Cliente",
        )
        cte_id = repository.create(
            "erp_transport_fiscal_documents",
            {
                "document_number": "456",
                "document_type": "CT-e",
                "status": "Emitido",
                "environment": "homologacao",
                "total_amount": 1800,
                "payload_json": json.dumps(
                    {
                        "transport_number": "TR-PARTES",
                        "sender_document": "11.111.111/0001-91",
                        "sender_name": "Remetente Siderurgia",
                        "recipient_document": "22.222.222/0001-92",
                        "recipient_name": "Recebedor Industrial",
                        "freight_value": 1800,
                    }
                ),
            },
        )

        trip_id = service.create_trip_from_cte(
            cte_id,
            {
                "driver_name": "Motorista Teste",
                "driver_document": "12345678901",
            },
        )

        trip = repository.find_by_id("erp_trips", trip_id)
        generic_links = repository.list_records("erp_trip_document_links")

        assert trip["origin_city"] == "Ouro Branco"
        assert trip["origin_address"] == "Rodovia dos Inconfidentes, 1000"
        assert trip["destination_city"] == "Contagem"
        assert trip["destination_address"] == "Avenida Industrial, 200"
        assert trip["recipient_id"] == recipient_id
        assert trip["fiscal_document_ids"] == str(cte_id)
        assert generic_links[0]["document_type"] == "CT-e"
    finally:
        database.close()


def test_nfse_can_create_trip_as_generic_fiscal_document():
    database, repository, service = _service()
    try:
        nfse_id = repository.create(
            "erp_transport_fiscal_documents",
            {
                "document_number": "NFS-77",
                "document_type": "NFS-e",
                "status": "Emitido",
                "environment": "homologacao",
                "total_amount": 950,
                "payload_json": json.dumps(
                    {
                        "transport_number": "TR-NFSE",
                        "provider_document": "33.333.333/0001-93",
                        "provider_name": "Prestador Operacional",
                        "provider_address": "Rua da Base",
                        "provider_address_number": "10",
                        "provider_city": "Belo Horizonte",
                        "provider_state": "MG",
                        "customer_document": "44.444.444/0001-94",
                        "customer_name": "Tomador do Servico",
                        "customer_address": "Rua do Cliente",
                        "customer_address_number": "20",
                        "customer_city": "Betim",
                        "customer_state": "MG",
                        "freight_value": 950,
                    }
                ),
            },
        )

        trip_id = service.create_trip_from_fiscal_document(
            nfse_id,
            {
                "driver_name": "Motorista Teste",
                "driver_document": "12345678901",
            },
        )

        trip = repository.find_by_id("erp_trips", trip_id)
        links = repository.list_records("erp_trip_document_links")

        assert trip["trip_number"] == "TR-NFSE"
        assert trip["source_type"] == "nfse"
        assert trip["cte_document_ids"] == ""
        assert trip["fiscal_document_ids"] == str(nfse_id)
        assert trip["origin_city"] == "Belo Horizonte"
        assert trip["destination_city"] == "Betim"
        assert links[0]["fiscal_document_id"] == nfse_id
        assert links[0]["document_type"] == "NFS-e"
    finally:
        database.close()


def test_create_trip_from_loading_transport_reuses_driver_vehicle_and_customer():
    database, repository, service = _service()
    try:
        driver_id = repository.create(
            "erp_drivers",
            {
                "code": "MOT-LOAD",
                "name": "Motorista Carga",
                "document": "12345678901",
                "status": "Ativo",
            },
        )
        vehicle_id = repository.create(
            "erp_vehicles",
            {
                "code": "ABC1D23",
                "plate": "ABC1D23",
                "vehicle_type": "Cavalo",
                "status": "Ativo",
            },
        )
        customer_id = _party(
            repository,
            code="CLI-CARGA",
            name="Cliente Carga",
            document="55555555000195",
            city="Betim",
            state="MG",
            street="Rua Cliente Carga",
            number="50",
            zip_code="32600000",
            party_type="Cliente",
        )

        trip_id = service.create_trip_from_loading_transport(
            {
                "TransporteId": "CAR-001",
                "Data Prevista": "2026-08-12T08:00:00",
                "Motorista": "Motorista Carga",
                "CPF Motorista": "123.456.789-01",
                "Cavalo": "ABC1D23",
                "Cliente": "Cliente Carga",
                "Destino": "Cliente Carga",
                "Peso": "12000,5",
                "Volumes": "4",
            }
        )

        trip = repository.find_by_id("erp_trips", trip_id)

        assert trip["trip_number"] == "CAR-001"
        assert trip["source_type"] == "terminal_loading_transport"
        assert trip["driver_id"] == driver_id
        assert trip["vehicle_id"] == vehicle_id
        assert trip["recipient_id"] == customer_id
        assert trip["destination_city"] == "Betim"
        assert trip["weight"] == 12000.5
        assert trip["volumes"] == 4
    finally:
        database.close()


def test_advance_trip_workflow_records_event_and_sets_actual_departure():
    database, repository, service = _service()
    try:
        trip_id = repository.create(
            "erp_trips",
            {
                "trip_number": "VIA-WF-001",
                "status": "Liberada",
                "origin_address": "Terminal",
                "destination_address": "Cliente",
                "planned_departure_at": "2026-08-01T10:00:00",
                "planned_arrival_at": "2026-08-01T12:00:00",
                "freight_value": 2000,
                "distance_km": 120,
                "weight": 25000,
            },
        )

        result = service.advance_trip_workflow(
            trip_id,
            "Em transito",
            event_at="2026-08-01T10:40:00",
            actor="operador.teste",
        )
        trip = repository.find_by_id("erp_trips", trip_id)
        events = repository.list_records("erp_trip_workflow_events")
        snapshots = repository.list_records("erp_trip_productivity_snapshots")

        assert result["from_status"] == "Liberada"
        assert result["to_status"] == "Em transito"
        assert trip["status"] == "Em transito"
        assert trip["actual_departure_at"] == "2026-08-01T10:40:00"
        assert events[0]["actor"] == "operador.teste"
        assert snapshots[0]["delay_departure_min"] == 40
        assert snapshots[0]["productivity_status"] == "Atrasada"
    finally:
        database.close()


def test_trip_workflow_blocks_skipping_steps():
    database, repository, service = _service()
    try:
        trip_id = repository.create(
            "erp_trips",
            {
                "trip_number": "VIA-WF-002",
                "status": "Planejada",
                "origin_address": "Terminal",
                "destination_address": "Cliente",
            },
        )

        try:
            service.advance_trip_workflow(trip_id, "Em transito")
        except Exception as error:
            assert "Transicao invalida" in str(error)
        else:
            raise AssertionError("Expected invalid transition")
    finally:
        database.close()


def test_evaluate_trip_productivity_calculates_planned_vs_real_cycle():
    database, repository, service = _service()
    try:
        trip_id = repository.create(
            "erp_trips",
            {
                "trip_number": "VIA-PRD-001",
                "status": "Concluida",
                "origin_address": "Terminal",
                "destination_address": "Cliente",
                "planned_departure_at": "2026-08-01T08:00:00",
                "planned_arrival_at": "2026-08-01T10:00:00",
                "actual_departure_at": "2026-08-01T08:10:00",
                "actual_arrival_at": "2026-08-01T10:45:00",
                "freight_value": 1800,
                "distance_km": 90,
                "weight": 12000,
            },
        )

        result = service.evaluate_trip_productivity(trip_id)

        assert result["planned_duration_min"] == 120
        assert result["actual_duration_min"] == 155
        assert result["delay_departure_min"] == 10
        assert result["delay_arrival_min"] == 45
        assert result["cycle_efficiency"] == round(120 / 155, 4)
        assert result["productivity_status"] == "Atrasada"
    finally:
        database.close()


def test_productivity_report_persists_snapshots_for_all_trips():
    database, repository, service = _service()
    try:
        for index in range(2):
            repository.create(
                "erp_trips",
                {
                    "trip_number": f"VIA-REP-{index}",
                    "status": "Planejada",
                    "origin_address": "Terminal",
                    "destination_address": "Cliente",
                    "freight_value": 100 + index,
                },
            )

        result = service.productivity_report()
        snapshots = repository.list_records("erp_trip_productivity_snapshots")

        assert result["processed"] == 2
        assert result["pending_plan"] == 2
        assert len(snapshots) == 2
    finally:
        database.close()
