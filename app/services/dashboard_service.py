from app.core.event_bus import EventBus


class DashboardService:

    _instance = None

    # ==========================================================

    def __new__(cls, *_args, **_kwargs):

        if cls._instance is None:

            cls._instance = super().__new__(cls)

        return cls._instance

    # ==========================================================

    def __init__(self, service_invoice_repository):

        if hasattr(self, "_initialized"):
            return

        self.service_invoice_repository = service_invoice_repository
        self.bus = EventBus()

        self._initialized = True

    # ==========================================================

    def refresh(self):

        statistics = self.statistics()

        self.bus.publish(

            "dashboard",

            statistics,

        )

        return statistics

    # ==========================================================

    def statistics(self):

        return self.service_invoice_repository.dashboard_statistics()

    # ==========================================================

    def recent_records(self, limit=15):

        return self.service_invoice_repository.last(limit)
