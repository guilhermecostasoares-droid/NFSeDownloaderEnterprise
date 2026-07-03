import sys

from PySide6.QtWidgets import QApplication

from app.ui.managers.theme_manager import ThemeManager
from app.ui.windows.main_window import MainWindow


def main():

    app = QApplication(sys.argv)

    ThemeManager.load()

    window = MainWindow()

    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()