"""Smoke tests do workspace AMB e menu reorganizado."""

from __future__ import annotations

import unittest

from app.services.appsheet.amb_workspace import (
    AMB_SHELL_SPECS,
    MATERIAIS_EM_TRANSITO_TABLE,
    build_amb_shell_rows,
    build_materiais_em_transito_rows,
)
from app.services.appsheet.appsheet_manifest import get_manifest
from app.services.appsheet.appsheet_views import get_view
from app.services.appsheet.data_policy import is_active_terminal_table
from app.ui.components.advanced_filter_panel import ADVANCED_FILTER_TABLES
from app.ui.windows.amb_module_menus import amb_module_pages


class AmbWorkspaceMenuTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        get_manifest.cache_clear()

    def test_shell_tables_are_active_with_seed_rows(self):
        for spec in AMB_SHELL_SPECS:
            self.assertTrue(is_active_terminal_table(spec.table_name), spec.table_name)
            self.assertIsNotNone(get_view(spec.view_id), spec.view_id)
            rows = build_amb_shell_rows(spec.table_name)
            self.assertGreaterEqual(len(rows), 1, spec.table_name)
            self.assertIn(spec.table_name, ADVANCED_FILTER_TABLES)

    def test_materiais_em_transito_builder(self):
        self.assertTrue(is_active_terminal_table(MATERIAIS_EM_TRANSITO_TABLE))
        self.assertIsNotNone(get_view("materiais_em_transito"))
        rows = build_materiais_em_transito_rows(
            lambda name: [
                {
                    "TransporteId": "T1",
                    "NumeroTransporte": "6102601397",
                    "Status": "Em transito",
                    "Destino": "BBA",
                    "MotoristaId": "MOACIR",
                }
            ]
            if name == "Transportes"
            else []
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["NumeroTransporte"], "6102601397")

    def test_menu_categories_match_checklist_topics(self):
        pages = amb_module_pages()
        expected = {
            "module_sgq",
            "module_footprint",
            "module_equipamentos",
            "module_sst",
            "module_estoque",
            "module_checklists",
            "module_transito",
            "module_metodologias",
            "module_indicadores",
            "module_suporte",
        }
        self.assertEqual(set(pages), expected)
        dead = []
        for key, (_title, _subtitle, options) in pages.items():
            for option in options:
                view_id = (option.get("route_args") or {}).get("view_id")
                if view_id and get_view(view_id) is None:
                    dead.append((key, view_id))
        self.assertEqual(dead, [])


if __name__ == "__main__":
    unittest.main()
