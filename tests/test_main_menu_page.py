import unittest

from app.ui.pages.main_menu_page import ModuleMenuPage
from PySide6.QtWidgets import QApplication


class ModuleMenuPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_filters_auxiliary_options_from_visible_menu(self):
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

        self.assertEqual(visible_titles, ["Agenda Home"])


if __name__ == "__main__":
    unittest.main()
