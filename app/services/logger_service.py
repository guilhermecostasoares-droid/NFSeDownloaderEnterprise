import logging
from pathlib import Path

from app.core.event_bus import EventBus
from app.core.events import LogEvent
from app.services.centralized_logging_service import centralized_logger


class LoggerService:

    _instance = None

    # ---------------------------------------------------------

    def __new__(cls):

        if cls._instance is None:

            cls._instance = super().__new__(cls)

        return cls._instance

    # ---------------------------------------------------------

    def __init__(self):

        if hasattr(self, "_initialized"):
            return

        self.bus = EventBus()

        log_folder = Path("logs")

        log_folder.mkdir(exist_ok=True)

        logging.basicConfig(

            filename=log_folder / "application.log",

            level=logging.INFO,

            format="%(asctime)s | %(levelname)s | %(message)s",

            encoding="utf-8",

        )

        self._initialized = True

    # ---------------------------------------------------------

    def _publish(
        self,
        level,
        message,
    ):

        logging.log(level, message)

        event = LogEvent(

            name="LOG",

            payload=message,

            level=logging.getLevelName(level),

        )

        self.bus.publish(
            "log",
            event,
        )

    # ---------------------------------------------------------

    def info(self, message):

        self._publish(
            logging.INFO,
            message,
        )

    # ---------------------------------------------------------

    def success(self, message):

        self._publish(
            logging.INFO,
            "✔ " + message,
        )

    # ---------------------------------------------------------

    def warning(self, message):

        self._publish(
            logging.WARNING,
            message,
        )

    # ---------------------------------------------------------

    def error(self, message):

        centralized_logger.capture_message(
            str(message),
            level="ERROR",
            source="desktop.logger",
        )

        self._publish(
            logging.ERROR,
            message,
        )

    # ---------------------------------------------------------

    def critical(self, message):

        centralized_logger.capture_message(
            str(message),
            level="CRITICAL",
            source="desktop.logger",
        )

        self._publish(
            logging.CRITICAL,
            message,
        )
