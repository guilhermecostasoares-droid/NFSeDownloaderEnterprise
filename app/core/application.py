from pathlib import Path

from PySide6.QtWidgets import QApplication

from app.core.service_container import container
from app.ui.bridge.ui_event_bridge import UIEventBridge
from app.ui.windows.main_window import MainWindow


class ApplicationManager:
    """
    Responsável por inicializar toda a aplicação.

    Nenhuma regra de inicialização deve permanecer
    dentro do main.py.
    """

    # =====================================================

    def __init__(self, app: QApplication):

        self.app = app

        self.container = container

        self.window = None

        self.bridge = None

        self.initialize()

    # =====================================================

    def initialize(self):

        self._load_theme()

        self._initialize_bridge()

        self._create_window()

    # =====================================================

    def _load_theme(self):

        theme = self.container.config.get(
            "theme",
            "light",
        )

        theme_file = (
            Path("app")
            / "resources"
            / "themes"
            / f"{theme}.qss"
        )

        if theme_file.exists():

            self.app.setStyleSheet(
                theme_file.read_text(
                    encoding="utf-8"
                )
            )

        else:
            self.container.logger.warning(
                f"Tema '{theme}' não encontrado."
            )

    # =====================================================

    def _initialize_bridge(self):

        self.bridge = UIEventBridge()

    # =====================================================

    def _create_window(self):

        self.window = MainWindow(
            container=self.container,
            bridge=self.bridge,
        )

        window_config = self.container.config.get(
            "window",
            {},
        )

        width = window_config.get(
            "width",
            1500,
        )

        height = window_config.get(
            "height",
            900,
        )

        self.window.resize(
            width,
            height,
        )

        self.window.show()
