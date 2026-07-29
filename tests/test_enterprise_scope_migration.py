from tests.helpers import MemoryDatabase


def test_enterprise_scope_defaults_are_created():
    database = MemoryDatabase()

    companies = database.query("SELECT * FROM expedire_companies")
    branches = database.query("SELECT * FROM expedire_branches")

    assert companies[0]["company_id"] == "tsgjml"
    assert companies[0]["name"] == "TSGJML"
    assert branches[0]["branch_id"] == "tsgjml-matriz"
    assert branches[0]["company_id"] == "tsgjml"


def test_company_branch_and_user_access_tables_have_extended_registration_fields():
    database = MemoryDatabase()

    company_columns = {
        row["name"]
        for row in database.query("PRAGMA table_info(expedire_companies)")
    }
    branch_columns = {
        row["name"]
        for row in database.query("PRAGMA table_info(expedire_branches)")
    }
    user_access_columns = {
        row["name"]
        for row in database.query("PRAGMA table_info(expedire_user_branch_access)")
    }

    for column in (
        "legal_name",
        "trade_name",
        "nickname",
        "state_registration",
        "municipal_registration",
        "address_street",
        "address_city",
        "address_state",
        "address_zip",
        "responsible_name",
    ):
        assert column in company_columns
        assert column in branch_columns

    assert "tax_regime" in company_columns
    assert "fiscal_environment" in branch_columns
    assert "function_name" in user_access_columns
    assert "department" in user_access_columns
    assert "access_profile" in user_access_columns
    assert "permissions_payload" in user_access_columns


def test_operational_tables_have_enterprise_scope_columns():
    database = MemoryDatabase()

    for table_name in (
        "downloads",
        "service_invoices",
        "service_recipients",
        "appsheet_cache_rows",
        "operational_audit_log",
        "erp_branch_parameters",
        "erp_release_checklist_items",
    ):
        columns = {
            row["name"]
            for row in database.query(f"PRAGMA table_info({table_name})")
        }
        assert "company_id" in columns
        assert "branch_id" in columns
