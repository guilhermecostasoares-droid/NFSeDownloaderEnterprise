from datetime import datetime
from pathlib import Path
import logging

from app.core import EventBus
from app.core import LogEvent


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

        self._publish(
            logging.ERROR,
            message,
        )

    # ---------------------------------------------------------

    def critical(self, message):

        self._publish(
            logging.CRITICAL,
            message,
        )