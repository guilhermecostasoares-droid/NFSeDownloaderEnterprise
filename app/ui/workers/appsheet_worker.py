from PySide6.QtCore import QThread, Signal


class AppSheetWorker(QThread):
    """Executa operações do Terminal em background sem travar a UI."""

    succeeded = Signal(object)
    failed = Signal(str)
    finished_safe = Signal()
    progress = Signal(int, str)

    def __init__(self, operation, parent=None, *, with_progress: bool = False):
        super().__init__(parent)
        self._operation = operation
        self._with_progress = bool(with_progress)
        self.finished.connect(self.finished_safe.emit)

    def run(self):
        try:
            if self._with_progress:
                result = self._operation(self._emit_progress)
            else:
                result = self._operation()
            self.succeeded.emit(result)
        except Exception as exc:  # noqa: BLE001 - surface to UI
            self.failed.emit(str(exc))

    def _emit_progress(self, percent: int, message: str = ""):
        self.progress.emit(int(percent), str(message or ""))
