import json
import unittest

from app.core.tenant_context import TenantContext
from app.services.audit_service import AuditService
from tests.helpers import MemoryDatabase


class AuditServiceTests(unittest.TestCase):
    def test_logs_user_action_and_payload(self):
        database = MemoryDatabase()
        service = AuditService(
            database,
            {"current_user": {"id": "u-1", "name": "Operador Teste"}},
        )

        service.log(
            action="update",
            entity_type="Equipamentos",
            entity_id="EQ-001",
            before={"Status": "Ativo"},
            after={"Status": "Manutencao"},
            source="test",
        )

        rows = database.query("SELECT * FROM operational_audit_log")

        self.assertEqual(1, len(rows))
        self.assertEqual("u-1", rows[0]["user_id"])
        self.assertEqual("Operador Teste", rows[0]["user_name"])
        self.assertEqual("update", rows[0]["action"])
        self.assertEqual("tsgjml", rows[0]["company_id"])
        self.assertEqual("tsgjml-matriz", rows[0]["branch_id"])
        self.assertEqual("Equipamentos", rows[0]["entity_type"])
        self.assertEqual("EQ-001", rows[0]["entity_id"])
        self.assertEqual({"Status": "Manutencao"}, json.loads(rows[0]["after_payload"]))

    def test_logs_company_and_branch_scope(self):
        database = MemoryDatabase()
        service = AuditService(
            database,
            {"current_user": {"id": "u-2", "name": "Gestor"}},
            tenant_context=TenantContext(company_id="empresa-a", branch_id="filial-01"),
        )

        service.log(action="create", entity_type="Transportes", entity_id="TR-1")

        rows = database.query("SELECT * FROM operational_audit_log")

        self.assertEqual("empresa-a", rows[0]["company_id"])
        self.assertEqual("filial-01", rows[0]["branch_id"])


if __name__ == "__main__":
    unittest.main()
