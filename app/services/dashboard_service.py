from app.core.event_bus import EventBus


class DashboardService:

    _instance = None

    # ==========================================================

    def __new__(cls, *_args, **_kwargs):

        if cls._instance is None:

            cls._instance = super().__new__(cls)

        return cls._instance

    # ==========================================================

    def __init__(self, repository):

        if hasattr(self, "_initialized"):
            return

        self.repository = repository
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

        return self.repository.dashboard_statistics()

    # ==========================================================

    def recent_downloads(self, limit=20):

        return self.repository.last(limit)
