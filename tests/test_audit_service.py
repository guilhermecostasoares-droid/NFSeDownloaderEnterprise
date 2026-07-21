import json
import unittest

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
        self.assertEqual("Equipamentos", rows[0]["entity_type"])
        self.assertEqual("EQ-001", rows[0]["entity_id"])
        self.assertEqual({"Status": "Manutencao"}, json.loads(rows[0]["after_payload"]))


if __name__ == "__main__":
    unittest.main()
