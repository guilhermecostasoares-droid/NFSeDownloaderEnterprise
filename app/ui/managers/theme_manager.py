from PySide6.QtWidgets import QApplication

from app.core.resource_manager import ResourceManager


class ThemeManager:

    DARK = "dark.qss"
    LIGHT = "light.qss"

    current = LIGHT

    @classmethod
    def load(cls):

        path = ResourceManager.theme(cls.current)

        if not path.exists():
            return

        with open(path, encoding="utf8") as f:
            QApplication.instance().setStyleSheet(f.read())
        cls._apply_configured_font()

    @classmethod
    def toggle(cls):

        if cls.current == cls.DARK:
            cls.current = cls.LIGHT
        else:
            cls.current = cls.DARK

        cls.load()
        cls._persist_theme()

    @classmethod
    def apply_named(cls, theme_name: str):
        name = str(theme_name or "light").lower()
        cls.current = cls.DARK if name.startswith("dark") else cls.LIGHT
        cls.load()

    @classmethod
    def _persist_theme(cls):
        try:
            from app.core.service_container import container

            theme = "dark" if cls.current == cls.DARK else "light"
            container.config.set("theme", theme)
        except Exception:
            pass

    @classmethod
    def _apply_configured_font(cls):
        try:
            from app.core.service_container import container
            from app.ui.appearance import apply_app_font

            apply_app_font(container.config)
        except Exception:
            pass
