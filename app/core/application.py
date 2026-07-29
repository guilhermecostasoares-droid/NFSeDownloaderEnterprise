from PySide6.QtWidgets import QApplication

from app.core.service_container import container


class ApplicationManager:
    """
    Responsavel por inicializar toda a aplicacao.

    Nenhuma regra de inicializacao deve permanecer dentro do main.py.
    """

    def __init__(self, app: QApplication):
        self.app = app
        self.container = container
        self.window = None
        self.bridge = None
        self._warmup_worker = None
        self.initialize()

    def initialize(self):
        self._configure_font()
        self._load_theme()

        if not self._authenticate():
            self.app.quit()
            return

        self._initialize_bridge()
        self._initialize_sap_terminal_events()
        self._create_window()
        self._warmup_terminal()

    def _configure_font(self):
        from app.ui.appearance import apply_app_font

        apply_app_font(self.container.config)

    def _load_theme(self):
        theme = self.container.config.get("theme", "light")

        from app.ui.managers.theme_manager import ThemeManager

        ThemeManager.apply_named(theme)

    def _initialize_bridge(self):
        from app.ui.bridge.ui_event_bridge import UIEventBridge

        self.bridge = UIEventBridge()

    def _initialize_sap_terminal_events(self):
        self.container.sap_terminal_event_service.register()

    def _warmup_terminal(self):
        """Aquecimento pos-login sem bloquear a abertura da janela."""
        from app.ui.workers.appsheet_worker import AppSheetWorker

        if not self.container.terminal_controller.is_configured():
            return

        controller = self.container.terminal_controller

        def operation(progress):
            return controller.warmup_startup(progress)

        worker = AppSheetWorker(operation, parent=None, with_progress=True)
        self._warmup_worker = worker

        def on_progress(percent: int, message: str):
            if self.window is not None:
                self.window.status.showMessage(
                    f"Preparando sistema ({percent}%): {message}",
                    5000,
                )

        def on_failed(message: str):
            if self.window is not None:
                self.window.status.showMessage(
                    f"Continuando sem aquecimento completo: {message}",
                    8000,
                )

        def on_done(_result=None):
            if self.window is not None:
                self.window.status.showMessage("Sistema pronto.", 4000)

        worker.progress.connect(on_progress)
        worker.succeeded.connect(on_done)
        worker.failed.connect(on_failed)
        worker.finished_safe.connect(lambda: setattr(self, "_warmup_worker", None))
        worker.start()

    def _create_window(self):
        from app.ui.windows.main_window import MainWindow

        self.window = MainWindow(
            container=self.container,
            bridge=self.bridge,
        )

        window_config = self.container.config.get("window", {})
        self.window.resize(
            window_config.get("width", 1500),
            window_config.get("height", 900),
        )
        self.window.show()

    def _authenticate(self) -> bool:
        from app.ui.dialogs.login_dialog import LoginDialog

        def users_loader(*, force_remote=False):
            if force_remote:
                controller = self.container.terminal_controller
                controller.service.sync_table("Users", limit=500)
                rows = controller.fetch_rows("Users", limit=500)
                return rows

            from app.services.appsheet.terminal_backend import build_terminal_cache

            cache = build_terminal_cache(self.container.config.all())
            rows = cache.list_rows("Users", limit=500)
            return rows

        def access_loader():
            service = self.container.erp_foundation_service
            return [
                *service.list_records("employee_system_user", limit=500),
                *service.list_user_access(),
            ]

        users_loader.access_loader = access_loader
        users_loader.system_users_loader = lambda: self.container.erp_foundation_service.list_system_login_users()

        dialog = LoginDialog(self.container.config, users_loader=users_loader)
        if dialog.exec() != dialog.DialogCode.Accepted:
            return False
        self.container.config.config["current_user"] = dialog.user
        return True
