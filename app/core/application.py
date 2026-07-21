from PySide6.QtWidgets import QApplication

from app.core.service_container import container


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

        self._configure_font()
        self._load_theme()

        if not self._authenticate():
            self.app.quit()
            return

        self._initialize_bridge()
        self._initialize_sap_terminal_events()

        self._create_window()

    # =====================================================

    def _configure_font(self):
        from app.ui.appearance import apply_app_font

        apply_app_font(self.container.config)

    def _load_theme(self):

        theme = self.container.config.get(
            "theme",
            "light",
        )

        from app.ui.managers.theme_manager import ThemeManager

        ThemeManager.apply_named(theme)

    # =====================================================

    def _initialize_bridge(self):

        from app.ui.bridge.ui_event_bridge import UIEventBridge

        self.bridge = UIEventBridge()

    def _initialize_sap_terminal_events(self):
        self.container.sap_terminal_event_service.register()

    # =====================================================

    def _create_window(self):

        from app.ui.windows.main_window import MainWindow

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

    def _authenticate(self) -> bool:
        from app.ui.dialogs.login_dialog import LoginDialog

        def users_loader(*, force_remote=False):
            if force_remote:
                controller = self.container.terminal_controller
                controller.service.sync_table("Users", limit=500)
                return controller.fetch_rows("Users", limit=500)

            # O login usa diretamente a base local, sem inicializar clientes remotos.
            from app.repositories.appsheet_cache_repository import AppSheetCacheRepository

            cache = AppSheetCacheRepository(self.container.database)
            return cache.list_rows("Users", limit=500)

        dialog = LoginDialog(self.container.config, users_loader=users_loader)
        if dialog.exec() != dialog.DialogCode.Accepted:
            return False
        self.container.config.config["current_user"] = dialog.user
        return True
