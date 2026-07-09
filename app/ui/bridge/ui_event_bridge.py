from PySide6.QtCore import QObject, Signal

from app.core.event_bus import EventBus


class UIEventBridge(QObject):
    """
    Ponte entre o EventBus e a interface Qt.

    Todos os eventos publicados pelo backend chegam aqui
    e são convertidos em Signals do Qt.
    """

    # ======================================================
    # Signals
    # ======================================================

    log_received = Signal(object)

    notification_received = Signal(object)

    progress_received = Signal(object)

    status_received = Signal(str)

    dashboard_refresh = Signal()

    dashboard_changed = Signal(dict)

    # ======================================================

    _instance = None

    # ======================================================

    def __new__(cls):

        if cls._instance is None:

            cls._instance = super().__new__(cls)

        return cls._instance

    # ======================================================

    def __init__(self):

        if hasattr(self, "_initialized"):
            return

        super().__init__()

        self.bus = EventBus()

        self._subscribe_events()

        self._initialized = True

    # ======================================================
    # Inscrição dos eventos
    # ======================================================

    def _subscribe_events(self):

        self.bus.subscribe(
            "log",
            self._on_log,
        )

        self.bus.subscribe(
            "notification",
            self._on_notification,
        )

        self.bus.subscribe(
            "progress",
            self._on_progress,
        )

        self.bus.subscribe(
            "status",
            self._on_status,
        )

        self.bus.subscribe(
            "dashboard_refresh",
            self._on_dashboard_refresh,
        )

        self.bus.subscribe(
            "dashboard",
            self._on_dashboard,
        )

    # ======================================================
    # Eventos
    # ======================================================

    def _on_log(self, event):

        self.log_received.emit(event)

    # ======================================================

    def _on_notification(self, event):

        self.notification_received.emit(event)

    # ======================================================

    def _on_progress(self, event):

        self.progress_received.emit(event)

    # ======================================================

    def _on_status(self, event):

        self.status_received.emit(event.payload)

    # ======================================================

    def _on_dashboard_refresh(self, event):

        self.dashboard_refresh.emit()

    # ======================================================

    def _on_dashboard(self, data):

        self.dashboard_changed.emit(data)