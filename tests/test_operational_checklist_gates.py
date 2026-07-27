"""Testes dos gates de checklist operacional (modelo Descarga/Carregamento TSG)."""

from __future__ import annotations

import unittest

from app.services.appsheet.checklists_operacionais import (
    CHECKLIST_ENTRADA_TABLE,
    CHECKLIST_SAIDA_TABLE,
    CHECKLIST_VEICULO_TABLE,
    assert_transport_checklists_allow_liberation,
    enforce_operational_checklist_row,
    evaluate_operational_checklist,
)


def _approved_row(table: str, **overrides):
    from app.services.appsheet.checklists_operacionais import OPERATIONAL_CHECKLIST_BY_TABLE

    spec = OPERATIONAL_CHECKLIST_BY_TABLE[table]
    row = {
        spec.key_column: "CHK-1",
        "TransporteId": "6102601397",
        "DataHora": "22/07/2026 14:41",
        "Responsavel": "Luiz Eduardo",
        "Motorista": "MOACIR DINIZ",
        "PlacaCavalo": "HBN0943",
        "PlacaCarreta": "LFM7257",
        "Transportadora": "TSG",
        "ResultadoGeral": "Aprovado",
        "Status": "Concluido",
        "FotosObrigatorias": "Sim" if spec.requires_photos else "Nao se aplica",
    }
    for index in range(1, len(spec.items) + 1):
        row[f"Item{index:02d}"] = "S"
    row.update(overrides)
    return row


class OperationalChecklistGatesTests(unittest.TestCase):
    def test_entrada_items_follow_discharge_report(self):
        evaluation = evaluate_operational_checklist(
            CHECKLIST_ENTRADA_TABLE,
            _approved_row(CHECKLIST_ENTRADA_TABLE),
        )
        self.assertTrue(evaluation["ok"])
        self.assertEqual(evaluation["resultado"], "Aprovado")

    def test_saida_blocks_when_critical_item_rejected(self):
        row = _approved_row(CHECKLIST_SAIDA_TABLE, Item01="N", Status="Concluido")
        with self.assertRaises(ValueError) as ctx:
            enforce_operational_checklist_row(CHECKLIST_SAIDA_TABLE, row)
        self.assertIn("bloqueado", str(ctx.exception).casefold())

    def test_saida_blocks_when_photos_missing(self):
        row = _approved_row(
            CHECKLIST_SAIDA_TABLE,
            FotosObrigatorias="Nao",
            Status="Concluido",
            ResultadoGeral="Aprovado",
        )
        with self.assertRaises(ValueError):
            enforce_operational_checklist_row(CHECKLIST_SAIDA_TABLE, row)

    def test_draft_with_gaps_is_saved_as_reprovado_without_raising(self):
        row = _approved_row(
            CHECKLIST_VEICULO_TABLE,
            Item01="N",
            Status="Aberto",
            ResultadoGeral="",
        )
        saved = enforce_operational_checklist_row(CHECKLIST_VEICULO_TABLE, row)
        self.assertEqual(saved["ResultadoGeral"], "Reprovado")
        self.assertEqual(saved["Status"], "Aberto")

    def test_transport_liberation_requires_checklists(self):
        with self.assertRaises(ValueError) as ctx:
            assert_transport_checklists_allow_liberation(
                operation="Carregamento",
                checklist_rows_by_table={},
            )
        message = str(ctx.exception).casefold()
        self.assertIn("liberacao bloqueada", message)
        self.assertIn("saida", message)

    def test_transport_liberation_passes_with_approved_set(self):
        assert_transport_checklists_allow_liberation(
            operation="Carregamento",
            checklist_rows_by_table={
                CHECKLIST_SAIDA_TABLE: [_approved_row(CHECKLIST_SAIDA_TABLE)],
                CHECKLIST_VEICULO_TABLE: [_approved_row(CHECKLIST_VEICULO_TABLE)],
            },
        )

    def test_discharge_liberation_requires_entrada_only(self):
        assert_transport_checklists_allow_liberation(
            operation="Descarga",
            checklist_rows_by_table={
                CHECKLIST_ENTRADA_TABLE: [_approved_row(CHECKLIST_ENTRADA_TABLE)],
            },
        )


if __name__ == "__main__":
    unittest.main()
