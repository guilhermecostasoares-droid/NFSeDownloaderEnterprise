from tests.helpers import MemoryDatabase


def _index_names(database, table_name):
    return {row["name"] for row in database.query(f"PRAGMA index_list('{table_name}')")}


def test_fiscal_and_trip_performance_indexes_exist():
    database = MemoryDatabase()
    try:
        assert {
            "idx_erp_transport_docs_access_key_scope",
            "idx_erp_transport_docs_type_env_series_scope",
            "idx_erp_transport_docs_source_scope",
            "idx_erp_transport_docs_scope_id",
        }.issubset(_index_names(database, "erp_transport_fiscal_documents"))
        assert {
            "idx_erp_cte_linked_invoices_access_key_scope",
            "idx_erp_cte_batch_jobs_status_scope",
            "idx_erp_cte_sync_states_scope_id",
        }.issubset(_index_names(database, "erp_cte_linked_invoices") | _index_names(database, "erp_cte_batch_jobs") | _index_names(database, "erp_cte_sync_states"))
        assert {
            "idx_erp_routes_zip_scope",
            "idx_erp_routes_city_scope",
        }.issubset(_index_names(database, "erp_routes"))
        assert {
            "idx_erp_trips_status_scope",
            "idx_erp_trips_vehicle_scope",
            "idx_erp_trips_route_scope",
        }.issubset(_index_names(database, "erp_trips"))
        assert "idx_erp_trip_cte_links_cte_scope" in _index_names(database, "erp_trip_cte_links")
        assert {
            "idx_erp_trip_document_links_document_scope",
            "idx_erp_trip_document_links_type_scope",
        }.issubset(_index_names(database, "erp_trip_document_links"))
        assert {
            "idx_erp_trip_readiness_trip_scope",
            "idx_erp_trip_readiness_status_scope",
            "idx_erp_trip_readiness_type_scope",
        }.issubset(_index_names(database, "erp_trip_readiness_items"))
        assert {
            "idx_erp_trip_workflow_trip_scope",
            "idx_erp_trip_workflow_status_scope",
        }.issubset(_index_names(database, "erp_trip_workflow_events"))
        assert {
            "idx_erp_trip_productivity_trip_scope",
            "idx_erp_trip_productivity_status_scope",
        }.issubset(_index_names(database, "erp_trip_productivity_snapshots"))
        assert {
            "idx_erp_branch_parameters_key_scope",
            "idx_erp_branch_parameters_group_scope",
        }.issubset(_index_names(database, "erp_branch_parameters"))
        assert {
            "idx_erp_release_checklist_key_scope",
            "idx_erp_release_checklist_status_scope",
        }.issubset(_index_names(database, "erp_release_checklist_items"))
        assert {
            "idx_erp_financial_auto_status_scope",
            "idx_erp_financial_auto_source_scope",
            "idx_erp_financial_auto_due_scope",
        }.issubset(_index_names(database, "erp_financial_automation_items"))
    finally:
        database.close()
