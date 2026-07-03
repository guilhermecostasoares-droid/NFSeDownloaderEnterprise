from PySide6.QtWidgets import QStatusBar


class AppStatusBar(QStatusBar):

    def __init__(self):

        super().__init__()

        self.showMessage("Sistema iniciado")