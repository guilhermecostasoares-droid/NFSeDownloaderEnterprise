from app.core.tenant_context import TenantContext
from app.repositories.erp_foundation_repository import ErpFoundationRepository
from app.repositories.service_recipient_repository import ServiceRecipientRepository
from app.services.erp_foundation_service import ErpFoundationService
from app.services.service_recipient_service import ServiceRecipientService
from tests.helpers import MemoryDatabase


def make_service(database, company_id="tsgjml", branch_id="tsgjml-matriz"):
    repository = ErpFoundationRepository(
        database,
        tenant_context=TenantContext(company_id=company_id, branch_id=branch_id),
    )
    return ErpFoundationService(repository)


def test_erp_foundation_tables_are_created_with_scope():
    database = MemoryDatabase()

    for table_name in (
        "erp_parties",
        "erp_drivers",
        "erp_vehicles",
        "erp_maintenance_orders",
        "erp_accounts_payable",
        "erp_financial_automation_items",
        "erp_trip_document_links",
        "erp_trip_readiness_items",
        "erp_trip_workflow_events",
        "erp_trip_productivity_snapshots",
        "erp_branch_parameters",
        "erp_release_checklist_items",
    ):
        columns = {row["name"] for row in database.query(f"PRAGMA table_info({table_name})")}
        assert "company_id" in columns
        assert "branch_id" in columns


def test_parties_are_scoped_by_branch():
    database = MemoryDatabase()
    default_service = make_service(database)
    other_service = make_service(database, branch_id="branch-2")

    default_service.create_record(
        "party",
        {
            "code": "FOR-001",
            "name": "Fornecedor Matriz",
            "party_type": "Fornecedor",
        },
    )
    other_service.create_record(
        "party",
        {
            "code": "FOR-001",
            "name": "Fornecedor Filial 2",
            "party_type": "Fornecedor",
        },
    )

    default_rows = default_service.list_records("party")
    other_rows = other_service.list_records("party")

    assert [row["name"] for row in default_rows] == ["Fornecedor Matriz"]
    assert [row["name"] for row in other_rows] == ["Fornecedor Filial 2"]


def test_service_auto_generates_registration_codes_by_kind():
    database = MemoryDatabase()
    service = make_service(database)

    first_driver_id = service.create_record(
        "driver",
        {"name": "Condutor Um", "document": "12345678901"},
    )
    second_driver_id = service.create_record(
        "driver",
        {"name": "Condutor Dois", "document": "98765432100"},
    )
    vehicle_id = service.create_record(
        "vehicle",
        {"plate": "abc-1d23", "vehicle_type": "Cavalo"},
    )

    assert service.find_record("driver", first_driver_id)["code"] == "CON-00001"
    assert service.find_record("driver", second_driver_id)["code"] == "CON-00002"
    assert service.find_record("vehicle", vehicle_id)["code"] == "VEIC-00001"


def test_preview_auto_values_fills_new_record_dialog_identifiers():
    database = MemoryDatabase()
    service = make_service(database)

    service.create_record(
        "trip",
        {"origin_address": "Origem", "destination_address": "Destino"},
    )
    service.create_record(
        "cte_batch_job",
        {"total_freight_value": "100"},
    )

    trip_preview = service.preview_auto_values(
        "trip",
        {"origin_address": "Origem", "destination_address": "Destino"},
    )
    batch_preview = service.preview_auto_values(
        "cte_batch_job",
        {"total_freight_value": "100"},
    )
    linked_invoice_preview = service.preview_auto_values("cte_linked_invoice", {})

    assert trip_preview["trip_number"] == "VIA-00002"
    assert batch_preview["batch_number"] == "LCTE-00002"
    assert linked_invoice_preview["invoice_number"] == "1"


def test_repository_auto_generates_non_terminal_operation_codes():
    database = MemoryDatabase()
    service = make_service(database)

    trip_id = service.repository.create(
        "erp_trips",
        {
            "status": "Planejada",
            "origin_address": "Origem",
            "destination_address": "Destino",
        },
    )
    route_id = service.create_record(
        "route",
        {"name": "Rota principal", "origin_address": "Origem", "destination_address": "Destino"},
    )

    assert service.find_record("trip", trip_id)["trip_number"] == "VIA-00001"
    assert service.find_record("route", route_id)["route_code"] == "ROT-00001"


def test_auto_codes_continue_from_existing_prefixed_values_only():
    database = MemoryDatabase()
    service = make_service(database)

    service.create_record("driver", {"code": "CON-00009", "name": "Condutor Existente"})
    service.create_record("driver", {"code": "MOT-999", "name": "Codigo legado"})
    driver_id = service.create_record("driver", {"name": "Novo Condutor"})

    assert service.find_record("driver", driver_id)["code"] == "CON-00010"


def test_fiscal_documents_auto_fill_last_number_plus_one():
    database = MemoryDatabase()
    service = make_service(database)

    service.create_record(
        "transport_fiscal_document",
        {"document_number": "9", "document_type": "CT-e", "status": "Emitido"},
    )
    service.create_record(
        "transport_fiscal_document",
        {"document_number": "ABC", "document_type": "NFS-e", "status": "Emitido"},
    )
    document_id = service.create_record(
        "transport_fiscal_document",
        {"document_type": "NFS-e", "status": "Rascunho"},
    )

    assert service.find_record("transport_fiscal_document", document_id)["document_number"] == "10"


def test_fiscal_emission_profiles_are_scoped_and_filtered_by_document_type():
    database = MemoryDatabase()
    default_service = make_service(database)
    other_service = make_service(database, branch_id="branch-2")

    cte_id = default_service.create_record(
        "fiscal_emission_profile",
        {
            "name": "Padrao filial",
            "document_type": "CT-e",
            "environment": "homologacao",
            "series": "1",
            "issuer_cnpj": "12.345.678/0001-99",
            "cfop": "5353",
            "cst": "00",
        },
    )
    nfse_id = default_service.create_record(
        "fiscal_emission_profile",
        {
            "name": "Padrao filial",
            "document_type": "NFS-e",
            "environment": "homologacao",
            "series": "A",
            "issuer_cnpj": "12.345.678/0001-99",
            "issuer_municipal_registration": "12345",
            "emission_provider": "Municipio",
            "municipal_service_code": "16.01",
        },
    )
    other_service.create_record(
        "fiscal_emission_profile",
        {
            "name": "Padrao filial",
            "document_type": "CT-e",
            "environment": "homologacao",
            "series": "2",
            "issuer_cnpj": "98.765.432/0001-99",
        },
    )

    cte_rows = default_service.list_records(
        "fiscal_emission_profile",
        filters={"document_type": "CT-e"},
    )
    nfse_rows = default_service.list_records(
        "fiscal_emission_profile",
        filters={"document_type": "NFS-e"},
    )
    other_rows = other_service.list_records("fiscal_emission_profile")

    assert [row["id"] for row in cte_rows] == [cte_id]
    assert [row["id"] for row in nfse_rows] == [nfse_id]
    assert len(other_rows) == 1
    assert other_rows[0]["branch_id"] == "branch-2"


def test_can_create_company_and_branch():
    database = MemoryDatabase()
    service = make_service(database)

    company_id = service.create_company(
        {
            "name": "Expedire Logistica",
            "legal_name": "Expedire Logistica Ltda",
            "nickname": "Expedire",
            "document": "12.345.678/0001-99",
            "state_registration": "ISENTO",
            "municipal_registration": "12345",
            "address_street": "Rua Principal",
            "address_number": "100",
            "address_city": "Salvador",
            "address_state": "ba",
            "address_zip": "40000-000",
        }
    )
    branch_id = service.create_branch(
        {
            "name": "Filial Bahia",
            "code": "BA",
            "nickname": "BA",
            "document": "12.345.678/0002-70",
            "state_registration": "98765",
            "municipal_registration": "54321",
            "municipality_code": "2927408",
            "fiscal_environment": "producao",
        }
    )

    company = next(row for row in service.list_companies() if row["company_id"] == company_id)
    branches = service.list_branches(company_id)

    assert company_id.startswith("cmp_")
    assert branch_id.startswith("br_")
    assert company["legal_name"] == "Expedire Logistica Ltda"
    assert company["nickname"] == "Expedire"
    assert company["address_state"] == "BA"
    assert company["address_zip"] == "40000000"
    assert branches[0]["branch_id"] == branch_id
    assert branches[0]["company_id"] == company_id
    assert branches[0]["nickname"] == "BA"
    assert branches[0]["state_registration"] == "98765"
    assert branches[0]["municipal_registration"] == "54321"
    assert branches[0]["document_root"] == "12345678"
    assert branches[0]["branch_order"] == "0002"
    assert branches[0]["fiscal_environment"] == "producao"


def test_can_update_and_delete_company_branch_and_user_access():
    database = MemoryDatabase()
    service = make_service(database)
    company_id = service.create_company(
        {
            "name": "Empresa antiga",
            "document": "12.345.678/0001-99",
            "address_state": "ba",
        }
    )
    branch_id = service.create_branch(
        {
            "company_id": company_id,
            "name": "Filial antiga",
            "code": "OLD",
            "document": "12.345.678/0002-70",
        }
    )
    access_id = service.grant_user_branch_access(
        {
            "user_id": "ana",
            "user_name": "Ana",
            "company_id": company_id,
            "branch_id": branch_id,
            "role": "Operador",
        }
    )

    service.update_company(
        company_id,
        {
            "name": "Empresa atualizada",
            "document": "12.345.678/0001-99",
            "address_state": "mg",
        },
    )
    service.update_branch(
        branch_id,
        {
            "company_id": company_id,
            "name": "Filial atualizada",
            "code": "NEW",
            "document": "12.345.678/0002-70",
            "fiscal_environment": "producao",
        },
    )
    service.update_user_access(
        access_id,
        {
            "user_id": "ana",
            "user_name": "Ana Maria",
            "company_id": company_id,
            "branch_id": branch_id,
            "role": "Administrador",
        },
    )

    company = next(row for row in service.list_companies() if row["company_id"] == company_id)
    branch = service.list_branches(company_id)[0]
    access = service.list_user_access("ana")[0]

    assert company["name"] == "Empresa atualizada"
    assert company["address_state"] == "MG"
    assert branch["name"] == "Filial atualizada"
    assert branch["code"] == "NEW"
    assert branch["fiscal_environment"] == "producao"
    assert access["user_name"] == "Ana Maria"
    assert access["role"] == "Administrador"

    service.delete_user_access(access_id)
    service.delete_branch(branch_id)
    service.delete_company(company_id)

    assert service.list_user_access("ana") == []
    assert service.list_branches(company_id) == []
    assert all(row["company_id"] != company_id for row in service.list_companies())


def test_can_grant_user_access_by_company_branch_and_function():
    database = MemoryDatabase()
    service = make_service(database)
    company_id = service.create_company(
        {"name": "JML", "document": "12.345.678/0001-99"}
    )
    branch_id = service.create_branch(
        {
            "company_id": company_id,
            "name": "Terminal BA",
            "document": "12.345.678/0002-70",
        }
    )

    service.grant_user_branch_access(
        {
            "user_id": "guilherme",
            "user_name": "Guilherme Costa Soares",
            "company_id": company_id,
            "branch_id": branch_id,
            "role": "Administrador",
            "function_name": "Coordenador de Logistica",
            "department": "Operacoes",
            "access_profile": "ERP completo",
            "permissions_payload": '{"financeiro": true}',
        }
    )

    rows = service.list_user_access("guilherme")

    assert len(rows) == 1
    assert rows[0]["company_id"] == company_id
    assert rows[0]["branch_id"] == branch_id
    assert rows[0]["company_name"] == "JML"
    assert rows[0]["branch_name"] == "Terminal BA"
    assert rows[0]["function_name"] == "Coordenador de Logistica"


def test_branch_parent_is_resolved_by_cnpj_prefix_before_selected_company():
    database = MemoryDatabase()
    service = make_service(database)

    parent_id = service.create_company(
        {
            "name": "Matriz correta",
            "document": "12.345.678/0001-99",
        }
    )
    other_id = service.create_company(
        {
            "name": "Outra empresa",
            "document": "98.765.432/0001-99",
        }
    )
    branch_id = service.create_branch(
        {
            "company_id": other_id,
            "name": "Filial resolvida pelo CNPJ",
            "document": "12.345.678/0003-50",
        }
    )

    assert service.list_branches(other_id) == []
    branches = service.list_branches(parent_id)
    assert branches[0]["branch_id"] == branch_id
    assert branches[0]["company_id"] == parent_id


def test_maintenance_order_can_generate_accounts_payable():
    database = MemoryDatabase()
    service = make_service(database)
    supplier_id = service.create_record(
        "party",
        {
            "code": "MANUT",
            "name": "Oficina Central",
            "party_type": "Fornecedor",
        },
    )
    vehicle_id = service.create_record(
        "vehicle",
        {
            "code": "TRK-01",
            "plate": "ABC1D23",
            "vehicle_type": "Cavalo",
        },
    )

    order_id = service.create_record(
        "maintenance_order",
        {
            "order_number": "OS-100",
            "vehicle_id": vehicle_id,
            "supplier_id": supplier_id,
            "maintenance_type": "Corretiva",
            "description": "Troca de pneu",
            "total_amount": "1250.50",
            "due_at": "2026-08-10",
            "generate_payable": True,
        },
    )

    order = service.find_record("maintenance_order", order_id)
    payables = service.list_records("account_payable")

    assert order["payable_id"]
    assert len(payables) == 1
    assert payables[0]["title_number"] == "OS-100"
    assert payables[0]["supplier_id"] == supplier_id
    assert payables[0]["amount"] == 1250.50
    assert payables[0]["source_type"] == "maintenance_order"
    assert payables[0]["source_id"] == str(order_id)


def test_service_recipient_syncs_to_unified_party_base():
    database = MemoryDatabase()
    recipient_repository = ServiceRecipientRepository(database)
    values = ServiceRecipientService.normalize_values(
        {
            "code": "CLI-001",
            "document": "12.345.678/0001-90",
            "name": "Cliente Fiscal",
            "address_city": "Salvador",
            "address_state": "BA",
            "municipality_code": "2927408",
        }
    )

    recipient_repository.create(values)
    service = make_service(database)
    parties = service.list_records("party", term="CLI-001")

    assert len(parties) == 1
    assert parties[0]["name"] == "Cliente Fiscal"
    assert parties[0]["party_type"] == "Cliente"
    assert parties[0]["is_customer"] == 1
    assert parties[0]["is_payer"] == 1


def test_can_create_core_management_records():
    database = MemoryDatabase()
    service = make_service(database)
    party_id = service.create_record(
        "party",
        {
            "code": "PAR-001",
            "name": "Cliente e Fornecedor",
            "party_type": "Cliente",
            "is_customer": True,
            "is_supplier": True,
            "is_payer": True,
        },
    )

    cost_center_id = service.create_record(
        "cost_center",
        {"code": "ADM", "name": "Administrativo"},
    )
    chart_account_id = service.create_record(
        "chart_account",
        {"code": "3.01", "name": "Receita operacional", "account_type": "Receita"},
    )
    contract_id = service.create_record(
        "contract",
        {
            "contract_number": "CTR-001",
            "party_id": party_id,
            "contract_type": "Cliente",
            "value": "10000",
        },
    )
    receivable_id = service.create_record(
        "account_receivable",
        {
            "title_number": "REC-001",
            "customer_id": party_id,
            "amount": "1500",
        },
    )
    employee_id = service.create_record(
        "employee",
        {"code": "COL-001", "name": "Operador Teste", "role": "Operador"},
    )
    opportunity_id = service.create_record(
        "opportunity",
        {"opportunity_number": "OPP-001", "title": "Nova operacao", "customer_id": party_id},
    )
    fiscal_doc_id = service.create_record(
        "transport_fiscal_document",
        {
            "document_number": "CTE-001",
            "document_type": "CT-e",
            "customer_id": party_id,
            "total_amount": "1500",
        },
    )

    assert cost_center_id
    assert chart_account_id
    assert contract_id
    assert receivable_id
    assert employee_id
    assert opportunity_id
    assert fiscal_doc_id
    assert service.find_record("contract", contract_id)["party_id"] == party_id


def test_users_sync_to_employee_master_and_system_user_child():
    database = MemoryDatabase()
    service = make_service(database)

    result = service.sync_employees_from_users(
        [
            {
                "CPF": "123.456.789-00",
                "Nome": "Guilherme Costa Soares",
                "Usuário": "guilherme",
                "Email": "gui@example.com",
                "Função": "Coordenador de Logistica",
                "Departamento": "Operacoes",
                "Perfil de Acesso": "Administrador",
                "Senha": "expedire123",
            }
        ]
    )

    employees = service.list_records("employee", term="Guilherme")
    system_users = service.list_records("employee_system_user", term="guilherme")

    assert result["created_employees"] == 1
    assert len(employees) == 1
    assert employees[0]["document"] == "12345678900"
    assert employees[0]["email"] == "gui@example.com"
    assert employees[0]["source_type"] == "Users"
    assert len(system_users) == 1
    assert system_users[0]["employee_id"] == employees[0]["id"]
    assert system_users[0]["user_id"] == "guilherme"
    assert system_users[0]["password_hash"]

    login_users = service.list_system_login_users()
    assert login_users[0]["username"] == "guilherme"
    assert login_users[0]["name"] == "Guilherme Costa Soares"
    assert login_users[0]["password_hash"] == system_users[0]["password_hash"]


def test_users_sync_is_idempotent_and_updates_employee():
    database = MemoryDatabase()
    service = make_service(database)

    service.sync_employees_from_users(
        [{"CPF": "12345678900", "Nome": "Gui", "Usuário": "gui", "Função": "Operador"}]
    )
    result = service.sync_employees_from_users(
        [{"CPF": "12345678900", "Nome": "Guilherme", "Usuário": "gui", "Função": "Supervisor"}]
    )

    employees = service.list_records("employee", term="12345678900")
    system_users = service.list_records("employee_system_user", term="gui")

    assert result["created_employees"] == 0
    assert result["updated_employees"] == 1
    assert len(employees) == 1
    assert employees[0]["name"] == "Guilherme"
    assert employees[0]["role"] == "Supervisor"
    assert len(system_users) == 1
