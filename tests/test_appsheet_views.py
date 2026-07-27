import unittest

from app.services.appsheet.appsheet_views import (
    APPSHEET_VIEWS,
    get_view,
    sync_tables_for_view,
    visible_appsheet_views,
)
from app.services.expedire_terminal_standards import missing_terminal_views


class AppSheetViewsCatalogTests(unittest.TestCase):
    def test_home_is_first(self):
        self.assertEqual(APPSHEET_VIEWS[0].id, "home")
        self.assertEqual(APPSHEET_VIEWS[0].kind, "home")

    def test_visible_views_are_only_primary_workflows(self):
        # Rail lateral vazia: navegacao pelos menus AMB; views seguem no catalogo.
        visible = [view.id for view in visible_appsheet_views()]
        self.assertEqual(visible, [])
        self.assertIsNotNone(get_view("home"))
        self.assertIsNotNone(get_view("transportes_unificados"))
        self.assertIsNotNone(get_view("estoque_atual"))
        self.assertNotIn("equipamentos_documentos", visible)
        self.assertIsNone(get_view("janelas_carregamento"))

    def test_priority_views_exist(self):
        for view_id in (
            "home",
            "programacoes",
            "cargas_programadas",
            "estoque_atual",
            "transportes_terminal",
            "eventos_lote",
            "usuarios",
            "transportes_carregamentos",
            "prioridades_materiais",
            "motoristas",
            "transportadores",
            "clientes",
            "equipamentos",
            "equipamentos_manutencoes",
            "equipamentos_homologacoes",
            "equipamentos_inspecoes",
            "equipamentos_checklists_empilhadeiras",
            "equipamentos_pecas_criticas",
            "equipamentos_operadores",
            "equipamentos_documentos",
            "equipamentos_movimentacoes",
            "checklist_normalizado",
            "checklist_operacional_entrada",
            "checklist_operacional_veiculo",
            "homologacao_terminal",
            "requisitos_amb2026_terminal",
        ):
            self.assertIsNotNone(get_view(view_id))

    def test_expedire_arcelormittal_required_views_are_available(self):
        available = {view.id for view in APPSHEET_VIEWS}
        self.assertEqual(missing_terminal_views(available), set())

    def test_programacoes_is_calendar_after_home(self):
        self.assertEqual(APPSHEET_VIEWS[1].id, "programacoes")
        self.assertEqual(APPSHEET_VIEWS[1].kind, "calendar")
        self.assertEqual(APPSHEET_VIEWS[1].table, "Programações")
        self.assertEqual(
            sync_tables_for_view(APPSHEET_VIEWS[1]),
            [
                "Programações",
                "Prioridades Materiais",
                "Produtos",
                "Estoque Atual",
            ],
        )

    def test_cadastros_gallery_targets(self):
        view = get_view("cadastros")
        self.assertEqual(view.kind, "gallery")
        labels = [item[0] for item in view.gallery_targets]
        self.assertIn("Carretas", labels)
        self.assertIn("Motoristas", labels)

    def test_usuarios_view_uses_general_users_table(self):
        view = get_view("usuarios")
        self.assertEqual(view.kind, "table")
        self.assertEqual(view.table, "Users")
        self.assertEqual(sync_tables_for_view(view), ["Users"])
        self.assertIn("Nome", view.display_columns)
        self.assertIn("Email", view.display_columns)

    def test_sync_tables_home(self):
        view = get_view("home")
        self.assertEqual(
            sync_tables_for_view(view),
            ["Transportes", "Motoristas"],
        )

    def test_estoque_atual_syncs_source_tables_before_virtual_table(self):
        view = get_view("estoque_atual")
        self.assertEqual(view.table, "Estoque Atual")
        self.assertEqual(sync_tables_for_view(view)[0], "Lotes Operacionais")
        self.assertEqual(sync_tables_for_view(view)[-1], "Estoque Atual")

    def test_eventos_lote_syncs_source_tables_before_virtual_table(self):
        view = get_view("eventos_lote")
        self.assertEqual(view.table, "Eventos do Lote")
        self.assertEqual(sync_tables_for_view(view), ["Eventos do Lote"])

    def test_transportes_terminal_syncs_sources_before_virtual_table(self):
        view = get_view("transportes_terminal")
        self.assertEqual(view.table, "Transportes Terminal")
        self.assertNotIn("Fila", sync_tables_for_view(view))
        self.assertIn("Lotes Operacionais", sync_tables_for_view(view))
        self.assertEqual(sync_tables_for_view(view)[-1], "Transportes Terminal")

    def test_inventory_views_use_canonical_tables(self):
        self.assertEqual(get_view("estoque_atual").table, "Estoque Atual")
        self.assertEqual(get_view("eventos_lote").table, "Eventos do Lote")

    def test_homologacao_syncs_amb2026_requirements_before_check(self):
        view = get_view("homologacao_terminal")
        self.assertIn("Requisitos AMB2026 Expedire", sync_tables_for_view(view))
        self.assertEqual(sync_tables_for_view(view)[-1], "Homologacao Expedire")


if __name__ == "__main__":
    unittest.main()
