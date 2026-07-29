import sys

from app.core.application import ApplicationManager
from app.services.centralized_logging_service import centralized_logger
from app.ui.brand import icon_path
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication


def main():
    def handle_exception(exc_type, exc_value, exc_traceback):
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_traceback)
            return
        centralized_logger.capture_exception(
            exc_value,
            source="desktop.qt",
            context={"exception_type": exc_type.__name__},
        )
        sys.__excepthook__(exc_type, exc_value, exc_traceback)

    sys.excepthook = handle_exception

    app = QApplication(sys.argv)
    app.setWindowIcon(QIcon(icon_path()))

    manager = ApplicationManager(app)

    exit_code = app.exec()

    # Mantém o gerenciador (e a janela principal) vivo durante todo o loop Qt.
    del manager

    sys.exit(exit_code)


if __name__ == "__main__":

    main()
