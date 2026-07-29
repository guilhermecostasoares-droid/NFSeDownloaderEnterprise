from __future__ import annotations

from app.controllers.base_controller import BaseController
from app.services.postal_code_service import PostalCodeService


class ErpFoundationController(BaseController):
    """Controller for the first ERP foundation slice."""

    def list_companies(self):
        return self.container.erp_foundation_service.list_companies()

    def list_branches(self, company_id: str = ""):
        return self.container.erp_foundation_service.list_branches(company_id)

    def create_company(self, values: dict):
        return self.container.erp_foundation_service.create_company(values)

    def update_company(self, company_id: str, values: dict) -> None:
        self.container.erp_foundation_service.update_company(company_id, values)

    def delete_company(self, company_id: str) -> None:
        self.container.erp_foundation_service.delete_company(company_id)

    def create_branch(self, values: dict):
        return self.container.erp_foundation_service.create_branch(values)

    def update_branch(self, branch_id: str, values: dict) -> None:
        self.container.erp_foundation_service.update_branch(branch_id, values)

    def delete_branch(self, branch_id: str) -> None:
        self.container.erp_foundation_service.delete_branch(branch_id)

    def list_user_access(self, user_id: str = ""):
        return self.container.erp_foundation_service.list_user_access(user_id)

    def grant_user_branch_access(self, values: dict):
        return self.container.erp_foundation_service.grant_user_branch_access(values)

    def update_user_access(self, access_id: int, values: dict) -> None:
        self.container.erp_foundation_service.update_user_access(access_id, values)

    def delete_user_access(self, access_id: int) -> None:
        self.container.erp_foundation_service.delete_user_access(access_id)

    def list_records(self, kind: str, term: str = "", filters=None, limit: int = 500):
        return self.container.erp_foundation_service.list_records(
            kind,
            term=term,
            filters=filters or {},
            limit=limit,
        )

    def lookup_postal_code(self, postal_code: str):
        return PostalCodeService().lookup(postal_code)

    def find_record(self, kind: str, record_id: int):
        return self.container.erp_foundation_service.find_record(kind, record_id)

    def preview_auto_values(self, kind: str, values: dict | None = None):
        return self.container.erp_foundation_service.preview_auto_values(kind, values or {})

    def create_record(self, kind: str, values: dict) -> int:
        return self.container.erp_foundation_service.create_record(kind, values)

    def update_record(self, kind: str, record_id: int, values: dict) -> None:
        self.container.erp_foundation_service.update_record(kind, record_id, values)

    def delete_record(self, kind: str, record_id: int) -> None:
        self.container.erp_foundation_service.delete_record(kind, record_id)

    def switch_tenant(self, company_id: str, branch_id: str) -> None:
        self.container.switch_tenant(company_id, branch_id)

    def inspect_fiscal_certificate(self, certificate_path: str, password: str):
        return self.container.fiscal_emission_service.inspect_certificate(
            certificate_path,
            password,
        )

    def install_fiscal_certificate(
        self,
        *,
        label: str,
        certificate_path: str,
        password: str,
        password_env: str = "",
        environment: str = "homologacao",
    ):
        certificate_id = self.container.fiscal_emission_service.install_certificate(
            label=label,
            certificate_path=certificate_path,
            password=password,
            password_env=password_env,
            environment=environment,
        )
        self._persist_installed_certificate(
            certificate_path=certificate_path,
            password=password,
            password_env=password_env,
        )
        return certificate_id

    def _persist_installed_certificate(self, *, certificate_path: str, password: str, password_env: str) -> None:
        from pathlib import Path

        from app.services.secure_local_secret_store import set_config_secret

        resolved_path = str(Path(certificate_path).resolve())
        nfe_settings = dict(self.container.config.get("sefaz_nfe_distribution", {}) or {})
        cte_settings = dict(self.container.config.get("sefaz_cte_distribution", {}) or {})
        nfe_env = str(nfe_settings.get("certificate_password_env") or "EXPEDIRE_NFE_CERTIFICATE_PASSWORD").strip()
        cte_env = str(cte_settings.get("certificate_password_env") or "EXPEDIRE_CTE_CERTIFICATE_PASSWORD").strip()
        env_names = {nfe_env, cte_env}
        if password_env:
            env_names.add(str(password_env).strip())
        for env_name in env_names:
            if env_name:
                set_config_secret(self.container.config, env_name, password)
        nfe_settings["certificate_path"] = resolved_path
        cte_settings["certificate_path"] = resolved_path
        self.container.config.set("certificate_path", resolved_path)
        self.container.config.set("sefaz_nfe_distribution", nfe_settings)
        self.container.config.set("sefaz_cte_distribution", cte_settings)
        refreshed_config = self.container.config.all()
        for service_name in ("_fiscal_emission_service", "_cte_emission_service", "_cte_sync_service"):
            service = getattr(self.container, service_name, None)
            if service is not None:
                service.config = refreshed_config

    def prepare_fiscal_homologation_document(
        self,
        fiscal_document_id: int,
        payload: dict,
        *,
        certificate_password: str = "",
    ):
        return self.container.fiscal_emission_service.prepare_homologation_document(
            fiscal_document_id,
            payload,
            certificate_password=certificate_password,
        )

    def call_fiscal_webservice(
        self,
        fiscal_document_id: int,
        operation: str,
        *,
        uf: str,
        certificate_password: str,
        provider: str = "",
        xml_path: str = "",
        payload: dict | None = None,
    ):
        return self.container.fiscal_emission_service.call_official_webservice(
            fiscal_document_id,
            operation,
            uf=uf,
            certificate_password=certificate_password,
            provider=provider,
            xml_path=xml_path,
            payload=payload or {},
        )

    def build_fiscal_operation_xml(
        self,
        fiscal_document_id: int,
        operation: str,
        *,
        uf: str,
        payload: dict | None = None,
    ):
        return self.container.fiscal_emission_service.build_official_operation_xml(
            fiscal_document_id,
            operation,
            uf=uf,
            payload=payload or {},
        )

    def list_cte_profiles(self, term: str = ""):
        return self.container.cte_emission_service.list_profiles(term=term)

    def create_cte_profile(self, values: dict):
        return self.container.cte_emission_service.create_profile(values)

    def update_cte_profile(self, profile_id: int, values: dict) -> None:
        self.container.cte_emission_service.update_profile(profile_id, values)

    def suggest_cte_profile_from_certificate(self, certificate_id: int | None = None):
        return self.container.cte_emission_service.suggest_profile_from_certificate(certificate_id)

    def create_cte_manual_draft(self, values: dict):
        return self.container.cte_emission_service.create_manual_draft(values)

    def create_cte_batch_from_nfe_keys(
        self,
        access_keys: list[str] | str,
        options: dict,
        *,
        certificate_password: str = "",
    ):
        return self.container.cte_emission_service.create_batch_from_nfe_keys(
            access_keys,
            options,
            certificate_password=certificate_password or self._installed_certificate_password("nfe"),
        )

    def preview_cte_batch_from_nfe_keys(
        self,
        access_keys: list[str] | str,
        options: dict,
        *,
        certificate_password: str = "",
    ):
        return self.container.cte_emission_service.preview_batch_from_nfe_keys(
            access_keys,
            options,
            certificate_password=certificate_password or self._installed_certificate_password("nfe"),
        )

    def import_sender_invoice_by_nfe_key(
        self,
        access_key: str,
        options: dict | None = None,
        *,
        certificate_password: str = "",
    ):
        return self.container.cte_emission_service.import_sender_invoice_by_nfe_key(
            access_key,
            options or {},
            certificate_password=certificate_password or self._installed_certificate_password("nfe"),
        )

    def _installed_certificate_password(self, kind: str) -> str:
        from app.services.sefaz_cte_distribution_service import SefazCteDistributionService
        from app.services.sefaz_nfe_distribution_service import environment_certificate_password

        config = self.container.config.all()
        if kind == "cte":
            return SefazCteDistributionService(config)._environment_password()
        return environment_certificate_password(config)

    def validate_cte_homologation_profile(self, profile_id: int):
        return self.container.cte_homologation_service.validate_profile(profile_id)

    def prepare_cte_homologation_document(
        self,
        fiscal_document_id: int,
        *,
        profile_id: int | None = None,
        certificate_password: str = "",
    ):
        return self.container.cte_homologation_service.prepare_homologation_document(
            fiscal_document_id,
            profile_id=profile_id,
            certificate_password=certificate_password,
        )

    def register_cte_homologation_response(self, fiscal_document_id: int, response: dict):
        return self.container.cte_homologation_service.register_homologation_response(
            fiscal_document_id,
            response or {},
        )

    def reprocess_rejected_cte(
        self,
        fiscal_document_id: int,
        *,
        profile_id: int | None = None,
        certificate_password: str = "",
    ):
        return self.container.cte_homologation_service.reprocess_rejected_document(
            fiscal_document_id,
            profile_id=profile_id,
            certificate_password=certificate_password,
        )

    def sync_issued_ctes(self, options: dict, *, certificate_password: str = ""):
        return self.container.cte_sync_service.sync_issued_ctes(
            options,
            certificate_password=certificate_password or self._installed_certificate_password("cte"),
        )

    def calculate_route_distance(self, values: dict):
        return self.container.trip_management_service.calculate_distance(values)

    def create_route(self, values: dict):
        return self.container.trip_management_service.create_route(values)

    def update_route(self, route_id: int, values: dict) -> None:
        self.container.trip_management_service.update_route(route_id, values)

    def suggest_trip_from_cte(self, cte_document_id: int):
        return self.container.trip_management_service.suggest_trip_from_cte(cte_document_id)

    def create_trip_from_cte(self, cte_document_id: int, values: dict):
        return self.container.trip_management_service.create_trip_from_cte(cte_document_id, values)

    def link_cte_to_trip(self, trip_id: int, cte_document_id: int):
        return self.container.trip_management_service.link_cte_to_trip(trip_id, cte_document_id)

    def suggest_trip_from_fiscal_document(self, fiscal_document_id: int):
        return self.container.trip_management_service.suggest_trip_from_fiscal_document(fiscal_document_id)

    def create_trip_from_fiscal_document(self, fiscal_document_id: int, values: dict):
        return self.container.trip_management_service.create_trip_from_fiscal_document(fiscal_document_id, values)

    def link_fiscal_document_to_trip(self, trip_id: int, fiscal_document_id: int):
        return self.container.trip_management_service.link_fiscal_document_to_trip(trip_id, fiscal_document_id)

    def create_trip_from_loading_transport(self, transport_identity: str, values: dict | None = None):
        identity = str(transport_identity or "").strip()
        if not identity:
            raise ValueError("Informe o transporte de carregamento.")
        transport = self.container.terminal_controller.service.find_transport(
            {
                "TransporteId": identity,
                "NumeroTransporte": identity,
                "Transporte": identity,
            },
            enrich=True,
        )
        if not transport:
            raise ValueError("Transporte de carregamento nao encontrado no Terminal.")
        return self.container.trip_management_service.create_trip_from_loading_transport(
            transport,
            values or {},
        )

    def advance_trip_workflow(
        self,
        trip_id: int,
        to_status: str,
        *,
        event_at: str = "",
        actor: str = "",
        message: str = "",
    ):
        return self.container.trip_management_service.advance_trip_workflow(
            trip_id,
            to_status,
            event_at=event_at,
            actor=actor,
            message=message,
        )

    def next_trip_workflow_step(self, trip_id: int):
        return self.container.trip_management_service.next_trip_workflow_step(trip_id)

    def evaluate_trip_productivity(self, trip_id: int):
        return self.container.trip_management_service.evaluate_trip_productivity(trip_id)

    def trip_productivity_report(self, limit: int = 500):
        return self.container.trip_management_service.productivity_report(limit=limit)

    def evaluate_trip_readiness(self, trip_id: int):
        return self.container.operational_readiness_service.evaluate_and_persist_trip(trip_id)

    def prepare_trip_master_data(self, trip_id: int):
        return self.container.operational_readiness_service.prepare_trip_master_data(trip_id)

    def prepare_planned_operations(self, limit: int = 200):
        return self.container.operational_readiness_service.prepare_planned_operations(limit=limit)

    def run_automatic_financial_generation(self, limit: int = 300):
        return self.container.financial_automation_service.run_automatic_financial_generation(limit=limit)

    def settle_payable(self, title_id: int, paid_at: str = ""):
        return self.container.financial_automation_service.settle_payable(
            title_id,
            paid_at=paid_at or None,
        )

    def settle_receivable(self, title_id: int, received_at: str = ""):
        return self.container.financial_automation_service.settle_receivable(
            title_id,
            received_at=received_at or None,
        )

    def due_financial_titles_report(self, date_from: str = "", date_to: str = "", limit: int = 500):
        return self.container.financial_automation_service.due_titles_report(
            date_from=date_from,
            date_to=date_to,
            limit=limit,
        )

    def evaluate_permission(self, user_id: str, module: str, action: str):
        return self.container.enterprise_governance_service.evaluate_permission(
            user_id,
            module,
            action,
        )

    def search_audit_log(self, filters: dict | None = None, limit: int = 500):
        return self.container.enterprise_governance_service.search_audit(
            filters or {},
            limit=limit,
        )

    def upsert_branch_parameter(self, values: dict):
        return self.container.enterprise_governance_service.upsert_branch_parameter(values)

    def seed_release_checklist(self, release_code: str = ""):
        return self.container.enterprise_governance_service.seed_release_checklist(release_code)

    def resolve_release_item(self, item_id: int, evidence: str = "", notes: str = ""):
        return self.container.enterprise_governance_service.resolve_release_item(
            item_id,
            evidence=evidence,
            notes=notes,
        )

    def release_readiness(self, release_code: str = ""):
        return self.container.enterprise_governance_service.release_readiness(release_code)
