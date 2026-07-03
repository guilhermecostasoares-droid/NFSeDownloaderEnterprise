from app.core import EventBus
from app.database import Database


class DashboardService:

    _instance = None

    # ==========================================================

    def __new__(cls):

        if cls._instance is None:

            cls._instance = super().__new__(cls)

        return cls._instance

    # ==========================================================

    def __init__(self):

        if hasattr(self, "_initialized"):
            return

        self.db = Database()

        self.bus = EventBus()

        self._initialized = True

    # ==========================================================

    def refresh(self):

        total_xml = self.db.query("""

            SELECT COUNT(*)

            FROM downloads

            WHERE xml = 1

        """)[0][0]

        total_pdf = self.db.query("""

            SELECT COUNT(*)

            FROM downloads

            WHERE pdf = 1

        """)[0][0]

        total_downloads = self.db.query("""

            SELECT COUNT(*)

            FROM downloads

        """)[0][0]

        total_errors = self.db.query("""

            SELECT COUNT(*)

            FROM downloads

            WHERE status='Erro'

        """)[0][0]

        self.bus.publish(

            "dashboard",

            {

                "xml": total_xml,

                "pdf": total_pdf,

                "downloads": total_downloads,

                "errors": total_errors,

            },

        )