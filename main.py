import sys

from PySide6.QtWidgets import QApplication

from app.ui.windows.main_window import MainWindow


def main():

    app = QApplication(sys.argv)

    app.setApplicationName("NFSe Downloader Enterprise")

    janela = MainWindow()

    janela.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()