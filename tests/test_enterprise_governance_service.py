from __future__ import annotations

import json

from app.core.tenant_context import TenantContext
from app.repositories.erp_foundation_repository import ErpFoundationRepository
from app.services.audit_service import AuditService
from app.services.enterprise_governance_service import EnterpriseGovernanceService
from app.services.erp_foundation_service import ErpFoundationService
from tests.helpers import MemoryDatabase


def _services():
    database = MemoryDatabase()
    tenant = TenantContext(company_id="tsgjml", branch_id="tsgjml-matriz")
    repository = ErpFoundationRepository(database, tenant_context=tenant)
    erp = ErpFoundationService(repository)
    audit = AuditService(database, tenant_context=tenant)
    governance = EnterpriseGovernanceService(repository, audit_service=audit)
    return database, repository, erp, audit, governance


def test_evaluate_permission_uses_granular_permissions_payload():
    database, _repository, erp, _audit, governance = _services()
    try:
        erp.grant_user_branch_access(
            {
                "user_id": "operador",
                "user_name": "Operador",
                "company_id": "tsgjml",
                "branch_id": "tsgjml-matriz",
                "role": "Operador",
                "access_profile": "Operacao",
                "permissions_payload": json.dumps(
                    {"financeiro": {"visualizar": True, "aprovar": False}, "operacional": ["visualizar", "editar"]}
                ),
            }
        )

        assert governance.evaluate_permission("operador", "financeiro", "visualizar")["allowed"] is True
        assert governance.evaluate_permission("operador", "financeiro", "aprovar")["allowed"] is False
        assert governance.evaluate_permission("operador", "operacional", "editar")["allowed"] is True
    finally:
        database.close()


def test_administrator_profile_allows_all_governance_actions():
    database, _repository, erp, _audit, governance = _services()
    try:
        erp.grant_user_branch_access(
            {
                "user_id": "admin",
                "user_name": "Admin",
                "company_id": "tsgjml",
                "branch_id": "tsgjml-matriz",
                "role": "Administrador",
                "access_profile": "Administrador",
            }
        )

        result = governance.evaluate_permission("admin", "fiscal", "cancelar")

        assert result["allowed"] is True
        assert result["reason"] == "Perfil administrativo."
    finally:
        database.close()


def test_branch_parameters_are_upserted_by_scope_and_key():
    database, repository, _erp, _audit, governance = _services()
    try:
        first_id = governance.upsert_branch_parameter(
            {
                "parameter_key": "Fiscal.Timeout",
                "parameter_group": "fiscal",
                "parameter_value": "60",
                "value_type": "number",
            }
        )
        second_id = governance.upsert_branch_parameter(
            {
                "parameter_key": "fiscal.timeout",
                "parameter_group": "fiscal",
                "parameter_value": "90",
                "value_type": "number",
            }
        )
        rows = repository.list_records("erp_branch_parameters")

        assert first_id == second_id
        assert len(rows) == 1
        assert rows[0]["parameter_value"] == "90"
    finally:
        database.close()


def test_audit_search_filters_by_scope_action_entity_and_term():
    database, _repository, _erp, audit, governance = _services()
    try:
        audit.log(
            action="update",
            entity_type="erp_trips",
            entity_id="10",
            after={"status": "Concluida", "observacao": "release sprint 5"},
            source="test",
            user={"id": "u-1", "name": "Auditor"},
        )
        audit.log(
            action="create",
            entity_type="erp_parties",
            entity_id="20",
            after={"name": "Cliente"},
            source="test",
            user={"id": "u-2", "name": "Operador"},
        )

        rows = governance.search_audit(
            {"action": "update", "entity_type": "erp_trips", "term": "sprint 5"}
        )

        assert len(rows) == 1
        assert rows[0]["user_name"] == "Auditor"
        assert rows[0]["entity_id"] == "10"
    finally:
        database.close()


def test_release_checklist_seed_resolve_and_readiness():
    database, repository, _erp, _audit, governance = _services()
    try:
        seeded = governance.seed_release_checklist("REL-S5")
        assert seeded["created"] == len(EnterpriseGovernanceService.DEFAULT_RELEASE_ITEMS)

        readiness = governance.release_readiness("REL-S5")
        assert readiness["ready"] is False
        assert readiness["blocked"] > 0

        for row in repository.list_records("erp_release_checklist_items", filters={"release_code": "REL-S5"}):
            governance.resolve_release_item(int(row["id"]), evidence="pytest")

        readiness = governance.release_readiness("REL-S5")
        assert readiness["ready"] is True
        assert readiness["completed"] == len(EnterpriseGovernanceService.DEFAULT_RELEASE_ITEMS)
    finally:
        database.close()
