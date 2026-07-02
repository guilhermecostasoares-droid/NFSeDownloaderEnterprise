import sys

from PySide6.QtWidgets import QApplication

from NFSeDownloaderEnterprise.app.ui.uii.main_window import MainWindow


def main():
    app = QApplication(sys.argv)

    app.setApplicationName("NFSe Downloader Enterprise")
    app.setOrganizationName("TSG")

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()