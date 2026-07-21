from PySide6.QtCore import QThread, Signal


class AppSheetWorker(QThread):
    """Executa operações do Terminal em background sem travar a UI."""

    succeeded = Signal(object)
    failed = Signal(str)
    finished_safe = Signal()

    def __init__(self, operation, parent=None):
        super().__init__(parent)
        self._operation = operation
        self.finished.connect(self.finished_safe.emit)

    def run(self):
        try:
            result = self._operation()
            self.succeeded.emit(result)
        except Exception as exc:  # noqa: BLE001 - surface to UI
            self.failed.emit(str(exc))
