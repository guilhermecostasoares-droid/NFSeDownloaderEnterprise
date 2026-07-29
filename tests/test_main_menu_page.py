import re
import unittest
from pathlib import Path

from app.services.appsheet.appsheet_views import get_view
from app.ui.components.sidebar import Sidebar
from app.ui.pages.cadastros_page import FISCAL_REGISTRATIONS, CadastrosPage
from app.ui.pages.main_menu_page import MainMenuPage, ModuleMenuPage
from app.ui.windows.amb_module_menus import amb_module_pages
from PySide6.QtWidgets import QApplication


class ModuleMenuPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_lists_all_defined_child_operations(self):
        page = ModuleMenuPage(
            title="Gestao de agendamento",
            subtitle="",
            options=(
                {
                    "icon": "HOME",
                    "title": "Agenda Home",
                    "description": "",
                    "route": "terminal_view",
                    "route_args": {"view_id": "home"},
                },
                {
                    "icon": "JCAR",
                    "title": "Janelas de carregamento",
                    "description": "",
                    "route": "terminal_view",
                    "route_args": {"view_id": "janelas_carregamento"},
                },
            ),
        )

        grouped = page._grouped_options()
        visible_titles = [item["title"] for _topic, options in grouped for item in options]

        self.assertEqual(visible_titles, ["Agenda Home", "Janelas de carregamento"])

    def test_main_menu_tree_exposes_modules_and_leaf_routes(self):
        page = MainMenuPage()
        captured = []
        page.routeRequested.connect(lambda route, args: captured.append((route, args)))

        root = page.tree.topLevelItem(0)
        self.assertEqual(root.text(0), "Modulos")
        self.assertGreater(root.childCount(), 0)

        module = root.child(0)
        topic = module.child(0)
        leaf = topic.child(0)
        page._activate_item(leaf)

        self.assertEqual(captured, [("terminal_view", {"view_id": "home"})])

    def test_sidebar_expanded_tree_exposes_nested_routes(self):
        sidebar = Sidebar()
        captured = []
        sidebar.routeRequested.connect(lambda route, args: captured.append((route, args)))

        modules = sidebar.tree.topLevelItem(1)
        module = modules.child(0)
        topic = module.child(0)
        leaf = topic.child(0)
        sidebar._activate_tree_item(leaf)

        self.assertEqual(captured, [("terminal_view", {"view_id": "home"})])

    def test_cadastros_fiscais_page_routes_to_relationships_and_profiles(self):
        page = CadastrosPage()
        routes = [route for _icon, _title, _description, route in FISCAL_REGISTRATIONS]

        self.assertIn("erp_parties", routes)
        self.assertIn("erp_cte_profiles", routes)
        self.assertIn("erp_fiscal_profiles_nfe", routes)
        self.assertIn("erp_fiscal_profiles_nfse", routes)

    def test_frota_and_condutores_click_from_main_tree_open_erp_pages(self):
        page = MainMenuPage()
        captured = []
        page.routeRequested.connect(lambda route, args: captured.append((route, args)))

        drivers = self._find_item(page.tree.topLevelItem(0), "MOT  Condutores")
        vehicles = self._find_item(page.tree.topLevelItem(0), "VEI  Frota")

        self.assertIsNotNone(drivers)
        self.assertIsNotNone(vehicles)

        page._on_tree_item_clicked(drivers, 0)
        page._on_tree_item_clicked(vehicles, 0)

        self.assertIn(("erp_drivers", {}), captured)
        self.assertIn(("erp_vehicles", {}), captured)

    def test_employee_execution_routes_live_in_operational_menu(self):
        pages = amb_module_pages()
        operational_routes = {
            option.get("route")
            for option in pages["module_operacional"][2]
            if option.get("route") != "terminal_view"
        }
        commercial_routes = {
            option.get("route")
            for option in pages["module_comercial"][2]
            if option.get("route") != "terminal_view"
        }

        for route in {
            "erp_trips",
            "erp_trip_from_cte",
            "erp_trip_cte_links",
            "erp_trip_document_links",
            "erp_trip_readiness",
            "erp_trip_workflow_events",
            "erp_trip_productivity",
            "erp_routes",
            "erp_drivers",
            "erp_vehicles",
        }:
            self.assertIn(route, operational_routes)

        for route in {
            "erp_trips",
            "erp_trip_from_cte",
            "erp_trip_cte_links",
            "erp_trip_document_links",
            "erp_trip_readiness",
            "erp_trip_workflow_events",
            "erp_trip_productivity",
            "erp_routes",
            "erp_drivers",
            "erp_vehicles",
        }:
            self.assertNotIn(route, commercial_routes)

        for module_key in ("module_rh", "module_cadastros"):
            module_routes = {
                option.get("route")
                for option in pages[module_key][2]
                if option.get("route") != "terminal_view"
            }
            self.assertFalse({"erp_routes", "erp_drivers", "erp_vehicles"} & module_routes)

    def test_remaining_topics_are_assertively_grouped(self):
        pages = amb_module_pages()
        topics = {
            module: {str(option.get("topic")) for option in options}
            for module, (_title, _subtitle, options) in pages.items()
        }

        self.assertEqual(
            topics["module_financeiro"],
            {"Faturamento", "Contas e caixa", "Emissao fiscal"},
        )
        self.assertEqual(
            topics["module_rh"],
            {"Pessoas e acessos", "Saude e seguranca", "Treinamentos"},
        )
        self.assertEqual(
            topics["module_cadastros"],
            {"Partes e relacionamento", "Materiais", "Importacao"},
        )
        self.assertEqual(
            topics["module_configuracoes"],
            {"Empresa e acesso", "Parametros fiscais"},
        )
        controladoria_routes = {
            option.get("route")
            for option in pages["module_controladoria"][2]
            if option.get("route") != "terminal_view"
        }
        configuracao_routes = {
            option.get("route")
            for option in pages["module_configuracoes"][2]
            if option.get("route") != "terminal_view"
        }
        self.assertIn("erp_audit_logs", controladoria_routes)
        self.assertIn("erp_release_checklist", controladoria_routes)
        self.assertIn("erp_branch_parameters", configuracao_routes)

    def test_all_menu_routes_have_a_registered_destination(self):
        source = Path("app/ui/windows/main_window.py").read_text(encoding="utf-8")
        factories = set(re.findall(r'"([^"]+)"\s*:\s*self\._create_', source))
        module_routes = set(amb_module_pages())
        allowed = factories | module_routes | {"terminal"}
        missing = []

        for module_route, (_title, _subtitle, options) in amb_module_pages().items():
            self.assertIn(module_route, module_routes)
            for option in options:
                route = option.get("route")
                if route == "terminal_view":
                    view_id = (option.get("route_args") or {}).get("view_id")
                    if get_view(view_id) is None:
                        missing.append(f"{option.get('title')} -> terminal_view:{view_id}")
                elif route not in allowed:
                    missing.append(f"{option.get('title')} -> {route}")

        self.assertEqual(missing, [])

    def test_erp_menu_routes_have_page_configs_or_custom_factories(self):
        from app.ui.pages.erp_foundation_page import MODULES

        custom_erp_routes = {
            "erp_admin",
            "erp_cte_manual",
            "erp_cte_batch",
            "erp_cte_sync",
            "erp_trip_from_cte",
        }
        missing = []
        for _module_route, (_title, _subtitle, options) in amb_module_pages().items():
            for option in options:
                route = str(option.get("route") or "")
                if not route.startswith("erp_") or route in custom_erp_routes:
                    continue
                key = route.removeprefix("erp_")
                if key not in MODULES:
                    missing.append(f"{option.get('title')} -> MODULES[{key}]")

        self.assertEqual(missing, [])

    def _find_item(self, item, text):
        if item.text(0) == text:
            return item
        for index in range(item.childCount()):
            found = self._find_item(item.child(index), text)
            if found is not None:
                return found
        return None


if __name__ == "__main__":
    unittest.main()
