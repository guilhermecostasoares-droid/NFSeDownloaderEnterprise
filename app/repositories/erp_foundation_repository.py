from __future__ import annotations

import re
from datetime import datetime
from typing import Any

from app.repositories.base_repository import BaseRepository


class ErpFoundationRepository(BaseRepository):
    """Repository for the first ERP foundation tables."""

    AUTO_CODE_FIELDS = {
        "erp_parties": ("code", "REL"),
        "erp_cost_centers": ("code", "CC"),
        "erp_chart_accounts": ("code", "CTA"),
        "erp_drivers": ("code", "CON"),
        "erp_vehicles": ("code", "VEIC"),
        "erp_employees": ("code", "COL"),
        "erp_contracts": ("contract_number", "CTR"),
        "erp_maintenance_orders": ("order_number", "OS"),
        "erp_accounts_payable": ("title_number", "PAG"),
        "erp_accounts_receivable": ("title_number", "REC"),
        "erp_opportunities": ("opportunity_number", "OPP"),
        "erp_cte_batch_jobs": ("batch_number", "LCTE"),
        "erp_routes": ("route_code", "ROT"),
        "erp_trips": ("trip_number", "VIA"),
    }
    AUTO_NUMBER_FIELDS = {
        "erp_transport_fiscal_documents": "document_number",
        "erp_cte_linked_invoices": "invoice_number",
        "erp_trip_cte_links": "document_number",
        "erp_trip_document_links": "document_number",
    }

    TABLE_FIELDS = {
        "operational_audit_log": (
            "occurred_at",
            "user_id",
            "user_name",
            "action",
            "entity_type",
            "entity_id",
            "source",
            "before_payload",
            "after_payload",
            "metadata",
        ),
        "erp_parties": (
            "code",
            "name",
            "document",
            "party_type",
            "is_customer",
            "is_supplier",
            "is_carrier",
            "is_third_party",
            "is_payer",
            "email",
            "phone",
            "city",
            "state",
            "municipal_registration",
            "address_street",
            "address_number",
            "address_district",
            "address_zip",
            "municipality_code",
            "payment_terms",
            "active",
            "notes",
        ),
        "erp_cost_centers": (
            "code",
            "name",
            "manager",
            "active",
            "notes",
        ),
        "erp_chart_accounts": (
            "code",
            "name",
            "account_type",
            "parent_code",
            "active",
            "notes",
        ),
        "erp_contracts": (
            "contract_number",
            "party_id",
            "contract_type",
            "status",
            "starts_at",
            "ends_at",
            "value",
            "billing_rule",
            "adjustment_rule",
            "cost_center",
            "notes",
        ),
        "erp_drivers": (
            "code",
            "name",
            "document",
            "cnh_number",
            "cnh_category",
            "cnh_expires_at",
            "phone",
            "status",
            "notes",
        ),
        "erp_vehicles": (
            "code",
            "plate",
            "vehicle_type",
            "ownership",
            "status",
            "driver_id",
            "third_party_id",
            "renavam",
            "document_expires_at",
            "odometer",
            "notes",
        ),
        "erp_maintenance_orders": (
            "order_number",
            "asset_kind",
            "vehicle_id",
            "equipment_id",
            "supplier_id",
            "cost_center",
            "maintenance_type",
            "status",
            "opened_at",
            "due_at",
            "closed_at",
            "description",
            "total_amount",
            "generate_payable",
            "payable_id",
        ),
        "erp_accounts_payable": (
            "title_number",
            "supplier_id",
            "source_type",
            "source_id",
            "cost_center",
            "description",
            "amount",
            "due_date",
            "paid_at",
            "status",
        ),
        "erp_financial_automation_items": (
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
        ),
        "erp_accounts_receivable": (
            "title_number",
            "customer_id",
            "source_type",
            "source_id",
            "cost_center",
            "description",
            "amount",
            "due_date",
            "received_at",
            "status",
        ),
        "erp_employees": (
            "code",
            "name",
            "document",
            "email",
            "phone",
            "role",
            "department",
            "cost_center",
            "employment_type",
            "admission_date",
            "termination_date",
            "status",
            "aso_expires_at",
            "training_status",
            "bank_name",
            "bank_agency",
            "bank_account",
            "pix_key",
            "salary_amount",
            "source_type",
            "source_id",
            "notes",
        ),
        "erp_employee_system_users": (
            "employee_id",
            "user_id",
            "username",
            "email",
            "document",
            "role",
            "access_profile",
            "auth_source",
            "source_id",
            "password_hash",
            "first_access",
            "active",
            "last_login_at",
            "notes",
        ),
        "erp_opportunities": (
            "opportunity_number",
            "customer_id",
            "title",
            "stage",
            "expected_value",
            "expected_close_at",
            "owner",
            "notes",
        ),
        "erp_transport_fiscal_documents": (
            "document_number",
            "document_type",
            "status",
            "environment",
            "model",
            "series",
            "issuer_cnpj",
            "customer_id",
            "carrier_id",
            "vehicle_id",
            "driver_id",
            "source_type",
            "source_id",
            "xml_path",
            "pdf_path",
            "issue_date",
            "total_amount",
            "access_key",
            "protocol",
            "rejection_code",
            "rejection_message",
            "payload_json",
            "validation_status",
            "validation_errors",
            "signed_xml_path",
            "notes",
        ),
        "erp_fiscal_certificates": (
            "label",
            "certificate_path",
            "password_env",
            "subject",
            "issuer",
            "serial_number",
            "holder_document",
            "valid_from",
            "valid_until",
            "environment",
            "active",
        ),
        "erp_fiscal_series": (
            "document_type",
            "model",
            "series",
            "next_number",
            "environment",
            "active",
        ),
        "erp_fiscal_emission_attempts": (
            "fiscal_document_id",
            "document_type",
            "environment",
            "status",
            "request_xml_path",
            "signed_xml_path",
            "response_payload",
            "protocol",
            "access_key",
            "rejection_code",
            "rejection_message",
        ),
        "erp_fiscal_emission_profiles": (
            "name",
            "document_type",
            "environment",
            "model",
            "series",
            "issuer_cnpj",
            "issuer_state_registration",
            "issuer_municipal_registration",
            "emission_provider",
            "certificate_id",
            "service_taker_id",
            "tax_regime",
            "cfop",
            "cst",
            "municipal_service_code",
            "operation_nature",
            "default_payload_json",
            "active",
            "notes",
        ),
        "erp_cte_profiles": (
            "name",
            "profile_scope",
            "user_id",
            "invoice_reuse_policy",
            "environment",
            "uf",
            "issuer_cnpj",
            "issuer_state_registration",
            "series",
            "cfop",
            "cst",
            "modal",
            "service_type",
            "cte_type",
            "globalized",
            "origin_municipality_code",
            "destination_municipality_code",
            "service_taker_id",
            "service_taker_role",
            "freight_components_json",
            "default_payload_json",
            "active",
        ),
        "erp_cte_linked_invoices": (
            "cte_document_id",
            "batch_id",
            "sender_document_source",
            "sender_document_id",
            "access_key",
            "invoice_number",
            "invoice_series",
            "invoice_model",
            "issuer_document",
            "issuer_name",
            "recipient_document",
            "recipient_name",
            "total_amount",
            "gross_weight",
            "net_weight",
            "volumes",
            "allocated_freight",
            "xml_path",
            "xml_hash",
            "payload_json",
            "fiscal_rule_code",
            "fiscal_rule_result",
        ),
        "erp_cte_batch_jobs": (
            "batch_number",
            "mode",
            "allocation_method",
            "total_freight_value",
            "service_taker_id",
            "profile_id",
            "status",
            "requested_keys",
            "created_documents",
            "errors",
        ),
        "erp_cte_sync_states": (
            "issuer_cnpj",
            "environment",
            "series",
            "last_nsu",
            "max_nsu",
            "last_sync_at",
            "status",
            "message",
        ),
        "erp_routes": (
            "route_code",
            "name",
            "origin_zip",
            "origin_address",
            "origin_city",
            "origin_state",
            "origin_latitude",
            "origin_longitude",
            "destination_zip",
            "destination_address",
            "destination_city",
            "destination_state",
            "destination_latitude",
            "destination_longitude",
            "distance_km",
            "distance_source",
            "estimated_duration_min",
            "toll_estimate",
            "active",
            "notes",
        ),
        "erp_trips": (
            "trip_number",
            "status",
            "trip_type",
            "operation_origin",
            "route_id",
            "origin_zip",
            "origin_address",
            "origin_city",
            "origin_state",
            "destination_zip",
            "destination_address",
            "destination_city",
            "destination_state",
            "distance_km",
            "planned_departure_at",
            "planned_arrival_at",
            "actual_departure_at",
            "actual_arrival_at",
            "carrier_id",
            "vehicle_id",
            "tractor_plate",
            "trailer_plates",
            "driver_id",
            "driver_name",
            "driver_document",
            "shipper_id",
            "recipient_id",
            "cte_document_ids",
            "fiscal_document_ids",
            "mdfe_document_id",
            "ciot_document_id",
            "third_party_contract_id",
            "cargo_value",
            "freight_value",
            "weight",
            "volumes",
            "source_type",
            "source_id",
            "notes",
        ),
        "erp_trip_cte_links": (
            "trip_id",
            "cte_document_id",
            "access_key",
            "document_number",
            "series",
            "total_amount",
        ),
        "erp_trip_document_links": (
            "trip_id",
            "fiscal_document_id",
            "document_type",
            "access_key",
            "document_number",
            "series",
            "total_amount",
        ),
        "erp_trip_readiness_items": (
            "trip_id",
            "trip_number",
            "item_type",
            "severity",
            "category",
            "message",
            "status",
            "source",
            "resolved_at",
        ),
        "erp_trip_workflow_events": (
            "trip_id",
            "trip_number",
            "from_status",
            "to_status",
            "event_at",
            "actor",
            "source",
            "message",
        ),
        "erp_trip_productivity_snapshots": (
            "trip_id",
            "trip_number",
            "status",
            "planned_departure_at",
            "planned_arrival_at",
            "actual_departure_at",
            "actual_arrival_at",
            "planned_duration_min",
            "actual_duration_min",
            "delay_departure_min",
            "delay_arrival_min",
            "cycle_efficiency",
            "freight_value",
            "distance_km",
            "weight",
            "productivity_status",
            "message",
        ),
        "erp_branch_parameters": (
            "parameter_key",
            "parameter_group",
            "parameter_value",
            "value_type",
            "description",
            "active",
        ),
        "erp_release_checklist_items": (
            "release_code",
            "item_key",
            "category",
            "requirement",
            "status",
            "severity",
            "owner",
            "due_at",
            "evidence",
            "resolved_at",
            "notes",
        ),
    }

    SEARCH_FIELDS = {
        "operational_audit_log": (
            "user_id",
            "user_name",
            "action",
            "entity_type",
            "entity_id",
            "source",
            "before_payload",
            "after_payload",
            "metadata",
        ),
        "erp_parties": ("code", "name", "document", "party_type", "city", "state"),
        "erp_cost_centers": ("code", "name", "manager"),
        "erp_chart_accounts": ("code", "name", "account_type", "parent_code"),
        "erp_contracts": ("contract_number", "contract_type", "status", "billing_rule", "cost_center"),
        "erp_drivers": ("code", "name", "document", "cnh_number", "status"),
        "erp_vehicles": ("code", "plate", "vehicle_type", "ownership", "status"),
        "erp_maintenance_orders": (
            "order_number",
            "asset_kind",
            "equipment_id",
            "cost_center",
            "maintenance_type",
            "status",
            "description",
        ),
        "erp_accounts_payable": (
            "title_number",
            "source_type",
            "source_id",
            "cost_center",
            "description",
            "status",
        ),
        "erp_financial_automation_items": (
            "item_type",
            "status",
            "source_type",
            "source_id",
            "title_kind",
            "title_number",
            "message",
        ),
        "erp_accounts_receivable": (
            "title_number",
            "source_type",
            "source_id",
            "cost_center",
            "description",
            "status",
        ),
        "erp_employees": (
            "code",
            "name",
            "document",
            "email",
            "phone",
            "role",
            "department",
            "cost_center",
            "status",
            "source_id",
        ),
        "erp_employee_system_users": (
            "user_id",
            "username",
            "email",
            "document",
            "role",
            "access_profile",
            "auth_source",
        ),
        "erp_opportunities": ("opportunity_number", "title", "stage", "owner", "notes"),
        "erp_transport_fiscal_documents": (
            "document_number",
            "document_type",
            "status",
            "environment",
            "issuer_cnpj",
            "access_key",
            "protocol",
            "source_type",
            "source_id",
            "notes",
        ),
        "erp_fiscal_certificates": (
            "label",
            "certificate_path",
            "holder_document",
            "subject",
            "environment",
        ),
        "erp_fiscal_series": ("document_type", "model", "series", "environment"),
        "erp_fiscal_emission_attempts": (
            "document_type",
            "environment",
            "status",
            "protocol",
            "access_key",
            "rejection_message",
        ),
        "erp_fiscal_emission_profiles": (
            "name",
            "document_type",
            "environment",
            "model",
            "series",
            "issuer_cnpj",
            "emission_provider",
            "tax_regime",
            "cfop",
            "cst",
            "municipal_service_code",
            "operation_nature",
            "notes",
        ),
        "erp_cte_profiles": (
            "name",
            "profile_scope",
            "user_id",
            "invoice_reuse_policy",
            "uf",
            "issuer_cnpj",
            "cfop",
            "cst",
            "modal",
            "service_type",
        ),
        "erp_cte_linked_invoices": (
            "access_key",
            "sender_document_id",
            "invoice_number",
            "issuer_document",
            "issuer_name",
            "recipient_document",
            "recipient_name",
        ),
        "erp_cte_batch_jobs": ("batch_number", "mode", "allocation_method", "status"),
        "erp_cte_sync_states": ("issuer_cnpj", "environment", "series", "status", "message"),
        "erp_routes": (
            "route_code",
            "name",
            "origin_zip",
            "origin_address",
            "origin_city",
            "destination_zip",
            "destination_address",
            "destination_city",
        ),
        "erp_trips": (
            "trip_number",
            "status",
            "trip_type",
            "operation_origin",
            "tractor_plate",
            "driver_name",
            "driver_document",
            "cte_document_ids",
            "fiscal_document_ids",
        ),
        "erp_trip_cte_links": ("access_key", "document_number", "series"),
        "erp_trip_document_links": ("document_type", "access_key", "document_number", "series"),
        "erp_trip_readiness_items": (
            "trip_number",
            "item_type",
            "severity",
            "category",
            "message",
            "status",
        ),
        "erp_trip_workflow_events": (
            "trip_number",
            "from_status",
            "to_status",
            "actor",
            "source",
            "message",
        ),
        "erp_trip_productivity_snapshots": (
            "trip_number",
            "status",
            "productivity_status",
            "message",
        ),
        "erp_branch_parameters": (
            "parameter_key",
            "parameter_group",
            "parameter_value",
            "description",
        ),
        "erp_release_checklist_items": (
            "release_code",
            "item_key",
            "category",
            "requirement",
            "status",
            "severity",
            "owner",
            "notes",
        ),
    }

    def __init__(self, db, audit_service=None, tenant_context=None):
        super().__init__(db, tenant_context=tenant_context)
        self.audit_service = audit_service

    def list_records(
        self,
        table_name: str,
        *,
        term: str = "",
        filters: dict[str, Any] | None = None,
        limit: int = 500,
    ) -> list[dict[str, Any]]:
        self._validate_table(table_name)
        where = [self.scope_where()]
        parameters: list[Any] = [*self.scope_values()]

        cleaned_term = str(term or "").strip()
        if cleaned_term:
            like_term = f"%{cleaned_term}%"
            fields = self.SEARCH_FIELDS[table_name]
            where.append("(" + " OR ".join(f"{field} LIKE ?" for field in fields) + ")")
            parameters.extend([like_term] * len(fields))

        for field, value in (filters or {}).items():
            if field not in self.TABLE_FIELDS[table_name]:
                continue
            text = str(value or "").strip()
            if text:
                where.append(f"{field} = ?")
                parameters.append(text)

        sql = f"""
            SELECT *
            FROM {table_name}
            WHERE {" AND ".join(where)}
            ORDER BY id DESC
            LIMIT ?
        """
        parameters.append(int(limit))
        return [dict(row) for row in self.query(sql, tuple(parameters))]

    def find_by_id(self, table_name: str, record_id: int) -> dict[str, Any] | None:
        self._validate_table(table_name)
        rows = self.query(
            f"""
            SELECT *
            FROM {table_name}
            WHERE id = ?
              AND company_id = ?
              AND branch_id = ?
            """,
            (record_id, *self.scope_values()),
        )
        return dict(rows[0]) if rows else None

    def find_by_field(
        self,
        table_name: str,
        field: str,
        value: Any,
    ) -> dict[str, Any] | None:
        self._validate_table(table_name)
        if field not in self.TABLE_FIELDS[table_name]:
            raise ValueError(f"Campo invalido para {table_name}: {field}")
        rows = self.query(
            f"""
            SELECT *
            FROM {table_name}
            WHERE {field} = ?
              AND company_id = ?
              AND branch_id = ?
            LIMIT 1
            """,
            (value, *self.scope_values()),
        )
        return dict(rows[0]) if rows else None

    def create(self, table_name: str, values: dict[str, Any]) -> int:
        self._validate_table(table_name)
        values = self.with_auto_identifiers(table_name, values)
        now = datetime.now().isoformat(timespec="seconds")
        fields = self.TABLE_FIELDS[table_name]
        columns = (*fields, "company_id", "branch_id", "created_at", "updated_at")
        placeholders = ", ".join("?" for _ in columns)
        cursor = self.execute(
            f"""
            INSERT INTO {table_name} ({", ".join(columns)})
            VALUES ({placeholders})
            """,
            tuple(values.get(field) for field in fields)
            + (*self.scope_values(), now, now),
        )
        record_id = int(cursor.lastrowid)
        self._audit("create", table_name, record_id, after=self.find_by_id(table_name, record_id))
        return record_id

    def with_auto_identifiers(
        self,
        table_name: str,
        values: dict[str, Any] | None,
    ) -> dict[str, Any]:
        self._validate_table(table_name)
        filled = dict(values or {})
        number_field = self.AUTO_NUMBER_FIELDS.get(table_name)
        if number_field is not None:
            if not str(filled.get(number_field) or "").strip():
                filled[number_field] = str(self._next_document_number(table_name, number_field))
            return filled

        config = self.AUTO_CODE_FIELDS.get(table_name)
        if config is None:
            return filled
        field, prefix = config
        if not str(filled.get(field) or "").strip():
            filled[field] = self._next_prefixed_code(table_name, field, prefix)
        return filled

    def update(self, table_name: str, record_id: int, values: dict[str, Any]) -> None:
        self._validate_table(table_name)
        before = self.find_by_id(table_name, record_id)
        if before is None:
            raise ValueError("Registro nao encontrado.")
        now = datetime.now().isoformat(timespec="seconds")
        fields = self.TABLE_FIELDS[table_name]
        assignments = ", ".join(f"{field} = ?" for field in fields)
        self.execute(
            f"""
            UPDATE {table_name}
            SET {assignments},
                updated_at = ?
            WHERE id = ?
              AND company_id = ?
              AND branch_id = ?
            """,
            tuple(values.get(field) for field in fields)
            + (now, record_id, *self.scope_values()),
        )
        self._audit(
            "update",
            table_name,
            record_id,
            before=before,
            after=self.find_by_id(table_name, record_id),
        )

    def delete(self, table_name: str, record_id: int) -> None:
        self._validate_table(table_name)
        before = self.find_by_id(table_name, record_id)
        self.execute(
            f"""
            DELETE FROM {table_name}
            WHERE id = ?
              AND company_id = ?
              AND branch_id = ?
            """,
            (record_id, *self.scope_values()),
        )
        self._audit("delete", table_name, record_id, before=before)

    def update_field(
        self,
        table_name: str,
        record_id: int,
        field: str,
        value: Any,
    ) -> None:
        self._validate_table(table_name)
        if field not in self.TABLE_FIELDS[table_name]:
            raise ValueError(f"Campo invalido para {table_name}: {field}")
        now = datetime.now().isoformat(timespec="seconds")
        self.execute(
            f"""
            UPDATE {table_name}
            SET {field} = ?,
                updated_at = ?
            WHERE id = ?
              AND company_id = ?
              AND branch_id = ?
            """,
            (value, now, record_id, *self.scope_values()),
        )

    def _validate_table(self, table_name: str) -> None:
        if table_name not in self.TABLE_FIELDS:
            raise ValueError(f"Tabela ERP nao permitida: {table_name}")

    def _next_prefixed_code(self, table_name: str, field: str, prefix: str) -> str:
        rows = self.query(
            f"""
            SELECT {field}
            FROM {table_name}
            WHERE company_id = ?
              AND branch_id = ?
              AND {field} LIKE ?
            """,
            (*self.scope_values(), f"{prefix}-%"),
        )
        pattern = re.compile(rf"^{re.escape(prefix)}-(\d+)$", re.IGNORECASE)
        maximum = 0
        for row in rows:
            match = pattern.match(str(row[field] or "").strip())
            if match:
                maximum = max(maximum, int(match.group(1)))
        return f"{prefix}-{maximum + 1:05d}"

    def _next_document_number(self, table_name: str, field: str) -> int:
        where = [self.scope_where()]
        parameters: list[Any] = [*self.scope_values()]
        rows = self.query(
            f"""
            SELECT {field}
            FROM {table_name}
            WHERE {" AND ".join(where)}
            """,
            tuple(parameters),
        )
        maximum = 0
        for row in rows:
            text = str(row[field] or "").strip()
            if text.isdigit():
                maximum = max(maximum, int(text))
        return maximum + 1

    def _audit(self, action, table_name, record_id, before=None, after=None):
        if self.audit_service is None:
            return
        self.audit_service.log(
            action=action,
            entity_type=table_name,
            entity_id=str(record_id or ""),
            before=before,
            after=after,
            source="erp_foundation_repository",
        )
