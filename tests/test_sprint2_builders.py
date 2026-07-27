"""Testes do Sprint 2: inventario, reconciliacao SAP e indicadores."""

from __future__ import annotations

import unittest
from datetime import date, timedelta

from app.services.appsheet.appsheet_manifest import get_manifest
from app.services.appsheet.appsheet_views import get_view
from app.services.appsheet.equipamentos_indicadores import (
    build_alertas_preventiva_rows,
    build_equipamentos_indicadores_rows,
    build_pecas_criticas_alertas_rows,
)
from app.services.appsheet.inventario_rotativo import (
    STATUS_DIVERGENCIA,
    build_inventario_rotativo_rows,
    enforce_inventario_row,
)
from app.services.appsheet.reconciliacao_sap import (
    build_reconciliacao_sap_rows,
    build_sap_fiori_operacoes_rows,
)
from app.ui.windows.amb_module_menus import amb_module_pages


class Sprint2BuildersTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        get_manifest.cache_clear()

    def test_inventario_generates_cycle_and_blocks_divergence_without_plan(self):
        rows = build_inventario_rotativo_rows(
            lambda name: [
                {
                    "Lote": "O741905043",
                    "NF": "2069570",
                    "Nome Cliente": "BBA",
                    "Material": "268.903",
                    "Peso Atual": "2133",
                    "Localizacao Atual": "A1",
                }
            ]
            if name == "Estoque Atual"
            else []
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["Lote"], "O741905043")
        self.assertTrue(str(rows[0]["Ciclo"]))

        with self.assertRaises(ValueError):
            enforce_inventario_row(
                {
                    **rows[0],
                    "PesoContado": "2000",
                    "PlanoAcao": "",
                    "Status": "Encerrado",
                }
            )

        saved = enforce_inventario_row(
            {
                **rows[0],
                "PesoContado": "2000",
                "PlanoAcao": "Recontar e apontar NC",
            }
        )
        self.assertEqual(saved["Status"], STATUS_DIVERGENCIA)

    def test_reconciliacao_respects_disabled_flag(self):
        rows = build_reconciliacao_sap_rows(
            lambda _name: [],
            sap_settings={"enabled": False, "environment": "homologacao"},
        )
        cfg = next(row for row in rows if row["RegistroId"] == "SAP-CFG-001")
        self.assertEqual(cfg["IntegracaoHabilitada"], "Nao")
        ops = build_sap_fiori_operacoes_rows(
            sap_settings={"enabled": False, "environment": "homologacao"}
        )
        self.assertTrue(any("Desligado" in str(row.get("Status") or "") for row in ops))

    def test_equipment_indicators_mtbf_and_alerts(self):
        today = date(2026, 7, 22)
        data = {
            "Equipamentos": [
                {
                    "EquipamentoId": "EQ-1",
                    "Codigo": "EMP-001",
                    "Descricao": "Empilhadeira",
                    "Status": "Ativo",
                    "ProximaPreventiva": (today - timedelta(days=1)).isoformat(),
                }
            ],
            "Manutencoes": [
                {
                    "EquipamentoId": "EQ-1",
                    "DataAbertura": "2026-06-01",
                    "DataConclusao": "2026-06-02",
                },
                {
                    "EquipamentoId": "EQ-1",
                    "DataAbertura": "2026-07-01",
                    "DataConclusao": "2026-07-01",
                },
            ],
            "Pecas Criticas": [
                {
                    "PecaId": "P1",
                    "EquipamentoId": "EQ-1",
                    "CodigoPeca": "FILTRO",
                    "Descricao": "Filtro",
                    "EstoqueAtual": "1",
                    "EstoqueMinimo": "3",
                    "PontoReposicao": "2",
                    "Fornecedor": "Fornecedor X",
                }
            ],
        }
        provider = lambda name: data.get(name, [])
        indicators = build_equipamentos_indicadores_rows(provider, today=today)
        self.assertEqual(indicators[0]["AlertaPreventiva"], "Vencida")
        self.assertTrue(float(indicators[0]["MTBF_Dias"]) > 0)
        self.assertEqual(indicators[0]["PecasAbaixoMinimo"], "1")

        prev = build_alertas_preventiva_rows(provider, today=today)
        self.assertEqual(prev[0]["Severidade"], "VENCIDA")
        pecas = build_pecas_criticas_alertas_rows(provider)
        self.assertEqual(pecas[0]["CodigoPeca"], "FILTRO")

    def test_sprint2_views_and_menu_slots(self):
        for view_id in (
            "inventario_rotativo",
            "reconciliacao_sap",
            "sap_fiori_operacoes",
            "equipamentos_indicadores",
            "alertas_preventiva",
            "pecas_criticas_alertas",
        ):
            self.assertIsNotNone(get_view(view_id), view_id)

        pages = amb_module_pages()
        estoque_ids = {
            (opt.get("route_args") or {}).get("view_id")
            for opt in pages["module_estoque"][2]
        }
        metodologias_ids = {
            (opt.get("route_args") or {}).get("view_id")
            for opt in pages["module_metodologias"][2]
        }
        equipamentos_ids = {
            (opt.get("route_args") or {}).get("view_id")
            for opt in pages["module_equipamentos"][2]
        }
        self.assertIn("inventario_rotativo", estoque_ids)
        self.assertIn("reconciliacao_sap", metodologias_ids)
        self.assertIn("sap_fiori_operacoes", metodologias_ids)
        self.assertIn("equipamentos_indicadores", equipamentos_ids)
        self.assertIn("alertas_preventiva", equipamentos_ids)
        self.assertIn("pecas_criticas_alertas", equipamentos_ids)


if __name__ == "__main__":
    unittest.main()
