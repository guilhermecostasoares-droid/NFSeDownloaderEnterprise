"""Verifica se as tabelas fundacionais ERP existem no PostgreSQL/Neon."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.database import Database  # noqa: E402

REQUIRED_TABLES = {
    "erp_parties": {
        "company_id",
        "branch_id",
        "code",
        "name",
        "is_customer",
        "is_supplier",
        "is_payer",
    },
    "erp_cost_centers": {"company_id", "branch_id", "code", "name"},
    "erp_chart_accounts": {"company_id", "branch_id", "code", "name", "account_type"},
    "erp_contracts": {"company_id", "branch_id", "contract_number", "party_id"},
    "erp_drivers": {"company_id", "branch_id", "code", "name"},
    "erp_vehicles": {"company_id", "branch_id", "code", "plate"},
    "erp_maintenance_orders": {
        "company_id",
        "branch_id",
        "order_number",
        "supplier_id",
        "payable_id",
    },
    "erp_accounts_payable": {"company_id", "branch_id", "title_number", "supplier_id"},
    "erp_financial_automation_items": {
        "company_id",
        "branch_id",
        "item_type",
        "status",
        "source_type",
        "source_id",
        "title_kind",
        "title_id",
        "title_number",
        "party_id",
        "amount",
        "due_date",
        "message",
        "resolved_at",
    },
    "erp_accounts_receivable": {"company_id", "branch_id", "title_number", "customer_id"},
    "erp_employees": {"company_id", "branch_id", "code", "name"},
    "erp_opportunities": {"company_id", "branch_id", "opportunity_number", "title"},
    "erp_transport_fiscal_documents": {
        "company_id",
        "branch_id",
        "document_number",
        "document_type",
        "status",
        "environment",
        "payload_json",
        "validation_status",
        "signed_xml_path",
    },
    "erp_fiscal_certificates": {
        "company_id",
        "branch_id",
        "label",
        "certificate_path",
        "holder_document",
        "valid_until",
        "environment",
    },
    "erp_fiscal_series": {
        "company_id",
        "branch_id",
        "document_type",
        "series",
        "next_number",
        "environment",
    },
    "erp_fiscal_emission_attempts": {
        "company_id",
        "branch_id",
        "fiscal_document_id",
        "status",
        "request_xml_path",
        "signed_xml_path",
    },
    "erp_cte_profiles": {
        "company_id",
        "branch_id",
        "name",
        "profile_scope",
        "user_id",
        "uf",
        "issuer_cnpj",
        "issuer_state_registration",
        "cfop",
        "cst",
        "service_taker_id",
        "default_payload_json",
    },
    "erp_cte_linked_invoices": {
        "company_id",
        "branch_id",
        "cte_document_id",
        "batch_id",
        "sender_document_source",
        "sender_document_id",
        "access_key",
        "issuer_document",
        "recipient_document",
        "allocated_freight",
        "fiscal_rule_code",
        "fiscal_rule_result",
    },
    "erp_cte_batch_jobs": {
        "company_id",
        "branch_id",
        "batch_number",
        "mode",
        "allocation_method",
        "total_freight_value",
        "created_documents",
    },
    "erp_cte_sync_states": {
        "company_id",
        "branch_id",
        "issuer_cnpj",
        "environment",
        "series",
        "last_nsu",
        "max_nsu",
        "last_sync_at",
    },
    "erp_routes": {
        "company_id",
        "branch_id",
        "route_code",
        "origin_zip",
        "origin_address",
        "destination_zip",
        "destination_address",
        "distance_km",
    },
    "erp_trips": {
        "company_id",
        "branch_id",
        "trip_number",
        "status",
        "route_id",
        "tractor_plate",
        "driver_id",
        "cte_document_ids",
        "fiscal_document_ids",
        "mdfe_document_id",
        "ciot_document_id",
        "third_party_contract_id",
    },
    "erp_trip_cte_links": {
        "company_id",
        "branch_id",
        "trip_id",
        "cte_document_id",
        "access_key",
        "document_number",
    },
    "erp_trip_document_links": {
        "company_id",
        "branch_id",
        "trip_id",
        "fiscal_document_id",
        "document_type",
        "access_key",
        "document_number",
        "series",
        "total_amount",
    },
    "erp_trip_readiness_items": {
        "company_id",
        "branch_id",
        "trip_id",
        "trip_number",
        "item_type",
        "severity",
        "category",
        "message",
        "status",
        "source",
        "resolved_at",
    },
    "erp_trip_workflow_events": {
        "company_id",
        "branch_id",
        "trip_id",
        "trip_number",
        "from_status",
        "to_status",
        "event_at",
        "actor",
        "source",
    },
    "erp_trip_productivity_snapshots": {
        "company_id",
        "branch_id",
        "trip_id",
        "trip_number",
        "status",
        "planned_duration_min",
        "actual_duration_min",
        "delay_departure_min",
        "delay_arrival_min",
        "cycle_efficiency",
        "productivity_status",
    },
    "erp_branch_parameters": {
        "company_id",
        "branch_id",
        "parameter_key",
        "parameter_group",
        "parameter_value",
        "value_type",
        "active",
    },
    "erp_release_checklist_items": {
        "company_id",
        "branch_id",
        "release_code",
        "item_key",
        "category",
        "requirement",
        "status",
        "severity",
        "evidence",
    },
}

REQUIRED_INDEXES = {
    "erp_transport_fiscal_documents": {
        "idx_erp_transport_docs_access_key_scope",
        "idx_erp_transport_docs_type_env_series_scope",
        "idx_erp_transport_docs_source_scope",
        "idx_erp_transport_docs_scope_id",
    },
    "erp_cte_profiles": {
        "idx_erp_cte_profiles_scope_id",
        "idx_erp_cte_profiles_user_scope",
    },
    "erp_cte_linked_invoices": {
        "idx_erp_cte_linked_invoices_access_key_scope",
        "idx_erp_cte_linked_invoices_sender_doc_scope",
    },
    "erp_cte_batch_jobs": {
        "idx_erp_cte_batch_jobs_status_scope",
    },
    "erp_cte_sync_states": {
        "idx_erp_cte_sync_states_scope_id",
    },
    "erp_routes": {
        "idx_erp_routes_scope_id",
        "idx_erp_routes_zip_scope",
        "idx_erp_routes_city_scope",
    },
    "erp_trips": {
        "idx_erp_trips_scope_id",
        "idx_erp_trips_status_scope",
        "idx_erp_trips_vehicle_scope",
        "idx_erp_trips_route_scope",
    },
    "erp_trip_cte_links": {
        "idx_erp_trip_cte_links_cte_scope",
        "idx_erp_trip_cte_links_scope_id",
    },
    "erp_trip_document_links": {
        "idx_erp_trip_document_links_document_scope",
        "idx_erp_trip_document_links_type_scope",
    },
    "erp_financial_automation_items": {
        "idx_erp_financial_auto_status_scope",
        "idx_erp_financial_auto_source_scope",
        "idx_erp_financial_auto_due_scope",
    },
    "erp_trip_readiness_items": {
        "idx_erp_trip_readiness_trip_scope",
        "idx_erp_trip_readiness_status_scope",
        "idx_erp_trip_readiness_type_scope",
    },
    "erp_trip_workflow_events": {
        "idx_erp_trip_workflow_trip_scope",
        "idx_erp_trip_workflow_status_scope",
    },
    "erp_trip_productivity_snapshots": {
        "idx_erp_trip_productivity_trip_scope",
        "idx_erp_trip_productivity_status_scope",
    },
    "erp_branch_parameters": {
        "idx_erp_branch_parameters_key_scope",
        "idx_erp_branch_parameters_group_scope",
    },
    "erp_release_checklist_items": {
        "idx_erp_release_checklist_key_scope",
        "idx_erp_release_checklist_status_scope",
    },
}


def main() -> int:
    database = Database()
    rows = database.query(
        """
        SELECT table_name, column_name
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = ANY(%s)
        ORDER BY table_name, ordinal_position
        """,
        (list(REQUIRED_TABLES),),
    )
    columns_by_table: dict[str, set[str]] = {}
    for row in rows:
        columns_by_table.setdefault(row["table_name"], set()).add(row["column_name"])

    failures = []
    for table_name, required_columns in REQUIRED_TABLES.items():
        actual_columns = columns_by_table.get(table_name, set())
        missing = sorted(required_columns - actual_columns)
        if missing:
            failures.append(f"{table_name}: faltando {', '.join(missing)}")

    index_rows = database.query(
        """
        SELECT tablename, indexname
        FROM pg_indexes
        WHERE schemaname = 'public'
          AND tablename = ANY(%s)
        """,
        (list(REQUIRED_INDEXES),),
    )
    indexes_by_table: dict[str, set[str]] = {}
    for row in index_rows:
        indexes_by_table.setdefault(row["tablename"], set()).add(row["indexname"])

    for table_name, required_indexes in REQUIRED_INDEXES.items():
        actual_indexes = indexes_by_table.get(table_name, set())
        missing = sorted(required_indexes - actual_indexes)
        if missing:
            failures.append(f"{table_name}: indices faltando {', '.join(missing)}")

    if failures:
        print("Schema ERP incompleto no Neon:")
        for failure in failures:
            print(f"- {failure}")
        return 1

    index_count = sum(len(indexes) for indexes in REQUIRED_INDEXES.values())
    print(f"Schema ERP OK no Neon: {len(REQUIRED_TABLES)} tabelas e {index_count} indices verificados.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
