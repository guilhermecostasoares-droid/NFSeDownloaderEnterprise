import unittest

from app.services.appsheet.appsheet_views import (
    APPSHEET_VIEWS,
    get_view,
    sync_tables_for_view,
    visible_appsheet_views,
)
from app.services.sigot_arcelormittal_standards import missing_sigot_views


class AppSheetViewsCatalogTests(unittest.TestCase):
    def test_home_is_first(self):
        self.assertEqual(APPSHEET_VIEWS[0].id, "home")
        self.assertEqual(APPSHEET_VIEWS[0].kind, "home")

    def test_visible_views_are_only_primary_workflows(self):
        visible = [view.id for view in visible_appsheet_views()]
        self.assertEqual(visible[0], "home")
        self.assertIn("transportes_unificados", visible)
        self.assertIn("estoque_atual", visible)
        self.assertNotIn("janelas_carregamento", visible)
        self.assertNotIn("equipamentos_documentos", visible)
        self.assertIsNotNone(get_view("janelas_carregamento"))

    def test_priority_views_exist(self):
        for view_id in (
            "home",
            "programacoes",
            "cargas_programadas",
            "estoque_atual",
            "transportes_sigot",
            "coleta_saida_enxuta",
            "eventos_lote",
            "cadastros",
            "usuarios",
            "transportes_carregamentos",
            "transportes_descarga",
            "fila_operacional",
            "gestao_janelas",
            "janelas_carregamento",
            "janelas_descarga",
            "movimentacoes_internas",
            "inventarios_rotativos",
            "controle_inventarios",
            "prioridades_materiais",
            "produtos",
            "motoristas",
            "cavalos",
            "carretas",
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
            "checklist_operacional_saida",
            "checklist_operacional_veiculo",
            "devolucoes_sigot",
            "homologacao_sigot",
            "requisitos_amb2026_sigot",
        ):
            self.assertIsNotNone(get_view(view_id))

    def test_sigot_arcelormittal_required_views_are_available(self):
        available = {view.id for view in APPSHEET_VIEWS}
        self.assertEqual(missing_sigot_views(available), set())

    def test_programacoes_is_calendar_after_home(self):
        self.assertEqual(APPSHEET_VIEWS[1].id, "programacoes")
        self.assertEqual(APPSHEET_VIEWS[1].kind, "calendar")
        self.assertEqual(APPSHEET_VIEWS[1].table, "Programações")
        self.assertEqual(sync_tables_for_view(APPSHEET_VIEWS[1]), ["Programações"])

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
        self.assertEqual(sync_tables_for_view(view)[0], "Base de Lotes")
        self.assertEqual(sync_tables_for_view(view)[-1], "Estoque Atual")

    def test_eventos_lote_syncs_source_tables_before_virtual_table(self):
        view = get_view("eventos_lote")
        self.assertEqual(view.table, "Eventos do Lote")
        self.assertIn("Rastro Localizações", sync_tables_for_view(view))
        self.assertEqual(sync_tables_for_view(view)[-1], "Eventos do Lote")

    def test_transportes_sigot_syncs_sources_before_virtual_table(self):
        view = get_view("transportes_sigot")
        self.assertEqual(view.table, "Transportes SIGOT")
        self.assertIn("Fila", sync_tables_for_view(view))
        self.assertEqual(sync_tables_for_view(view)[-1], "Transportes SIGOT")

    def test_coleta_saida_enxuta_syncs_sources_before_virtual_table(self):
        view = get_view("coleta_saida_enxuta")
        self.assertEqual(view.table, "Coleta Saída Enxuta")
        self.assertIn("Coleta Saída", sync_tables_for_view(view))
        self.assertEqual(sync_tables_for_view(view)[-1], "Coleta Saída Enxuta")

    def test_homologacao_syncs_amb2026_requirements_before_check(self):
        view = get_view("homologacao_sigot")
        self.assertIn("Requisitos AMB2026 SIGOT", sync_tables_for_view(view))
        self.assertEqual(sync_tables_for_view(view)[-1], "Homologacao SIGOT")


if __name__ == "__main__":
    unittest.main()
