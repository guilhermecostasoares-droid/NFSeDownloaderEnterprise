import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from app.services.equipment_governance_service import (
    EQUIPMENT_TABLE_HEADERS,
    EquipmentGovernanceService,
)
from tests.helpers import MemoryDatabase


class EquipmentGovernanceServiceTests(unittest.TestCase):
    def test_normalize_defaults_to_forklift_active_medium(self):
        values = EquipmentGovernanceService.normalize_values(
            {"Codigo": "EMP-002", "Descricao": "Empilhadeira reserva"}
        )

        self.assertEqual(values["Tipo"], "Empilhadeira")
        self.assertEqual(values["Status"], "Ativo")
        self.assertEqual(values["Criticidade"], "Media")

    def test_validate_requires_code_and_description(self):
        values = EquipmentGovernanceService.normalize_values({})

        with self.assertRaises(ValueError) as context:
            EquipmentGovernanceService._validate(values)

        self.assertIn("Codigo", str(context.exception))
        self.assertIn("Descricao", str(context.exception))

    def test_is_configured_requires_sqlite_database(self):
        self.assertFalse(EquipmentGovernanceService({}).is_configured())
        db = MemoryDatabase()
        try:
            self.assertTrue(EquipmentGovernanceService({}, database=db).is_configured())
        finally:
            db.close()

    def test_related_records_remain_linked_to_equipment_through_crud(self):
        db = MemoryDatabase()
        self.addCleanup(db.close)
        service = EquipmentGovernanceService({}, database=db)

        created = service.add_related_row(
            "Manutencoes",
            "EQ-001",
            {"TipoManutencao": "Preventiva", "Status": "Aberta"},
        )
        self.assertEqual(created["EquipamentoId"], "EQ-001")
        self.assertTrue(created["ManutencaoId"])
        self.assertEqual(service.find_related_rows("Manutencoes", "EQ-001"), [created])

        created["Status"] = "Concluida"
        updated = service.edit_related_row("Manutencoes", created)
        self.assertEqual(updated["Status"], "Concluida")

        service.delete_related_row("Manutencoes", updated)
        self.assertEqual(service.find_related_rows("Manutencoes", "EQ-001"), [])

    def test_equipment_governance_tables_cover_amb2026_gaps(self):
        self.assertIn("Homologacoes", EQUIPMENT_TABLE_HEADERS)
        self.assertIn("Checklists Empilhadeiras", EQUIPMENT_TABLE_HEADERS)
        self.assertIn("Pecas Criticas", EQUIPMENT_TABLE_HEADERS)
        self.assertIn("PDFArquivo", EQUIPMENT_TABLE_HEADERS["Checklists Empilhadeiras"])

    def test_export_forklift_checklist_pdf_updates_row_path(self):
        db = MemoryDatabase()
        self.addCleanup(db.close)
        service = EquipmentGovernanceService({"checklist_pdf": {}}, database=db)
        service.add_rows(
            "Equipamentos",
            [{"EquipamentoId": "EQ-001", "Codigo": "EMP-001", "Descricao": "Empilhadeira"}],
        )
        checklist = service.add_related_row(
            "Checklists Empilhadeiras",
            "EQ-001",
            {"Operador": "Ana", "ResultadoGeral": "Aprovado", "Item01": "S"},
        )
        with TemporaryDirectory() as tmp:
            service.config["checklist_pdf"] = {"output_dir": tmp}
            path = service.export_forklift_checklist_pdf(checklist)
            pdf_path = Path(path)
            self.assertTrue(pdf_path.exists())
            self.assertEqual(pdf_path.read_bytes()[:4], b"%PDF")

        self.assertTrue(path.endswith(".pdf"))
        rows = service.find_rows("Checklists Empilhadeiras")
        self.assertTrue(rows[0]["PDFArquivo"])


if __name__ == "__main__":
    unittest.main()
