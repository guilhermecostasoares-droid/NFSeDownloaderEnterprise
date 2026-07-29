from app.database.database import Database


def test_database_returns_ids_for_erp_tables_on_postgres():
    assert Database._should_return_id("INSERT INTO erp_parties(code) VALUES (%s)")
    assert Database._should_return_id("INSERT INTO erp_accounts_payable(title_number) VALUES (%s)")
    assert Database._should_return_id("INSERT INTO erp_transport_fiscal_documents(document_number) VALUES (%s)")


def test_database_does_not_add_returning_when_query_already_has_returning():
    assert not Database._should_return_id(
        "INSERT INTO erp_parties(code) VALUES (%s) RETURNING id"
    )


def test_database_does_not_add_returning_for_insert_select():
    assert not Database._should_return_id(
        "INSERT INTO erp_parties(code, name) SELECT code, name FROM service_recipients"
    )
