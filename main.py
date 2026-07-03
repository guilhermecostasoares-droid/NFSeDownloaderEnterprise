import sys

from PySide6.QtWidgets import QApplication

from app.core import ApplicationManager


def main():

    app = QApplication(sys.argv)

    ApplicationManager(app)

    sys.exit(app.exec())


if __name__ == "__main__":

    main()