from app.core.resource_manager import ResourceManager
from PySide6.QtWidgets import QApplication


class ThemeManager:

    DARK = "dark.qss"
    LIGHT = "light.qss"

    current = DARK

    @classmethod
    def load(cls):

        path = ResourceManager.theme(cls.current)

        if not path.exists():
            return

        with open(path, encoding="utf8") as f:
            QApplication.instance().setStyleSheet(f.read())

    @classmethod
    def toggle(cls):

        if cls.current == cls.DARK:
            cls.current = cls.LIGHT
        else:
            cls.current = cls.DARK

        cls.load()