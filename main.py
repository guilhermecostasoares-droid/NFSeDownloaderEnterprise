import sys

from PySide6.QtWidgets import QApplication

from app.core.application import ApplicationManager


def main():

    app = QApplication(sys.argv)

    manager = ApplicationManager(app)

    exit_code = app.exec()

    # Mantém o gerenciador (e a janela principal) vivo durante todo o loop Qt.
    del manager

    sys.exit(exit_code)


if __name__ == "__main__":

    main()
