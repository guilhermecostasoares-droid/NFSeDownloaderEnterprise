from pathlib import Path
import sqlite3
import threading

from .migrations import Migrations


class Database:

    _instance = None

    # ==========================================================
    # Singleton
    # ==========================================================

    def __new__(cls):

        if cls._instance is None:

            cls._instance = super(Database, cls).__new__(cls)

            cls._instance._initialized = False

        return cls._instance

    # ==========================================================

    def __init__(self):

        if self._initialized:
            return

        self.root = Path(__file__).resolve().parents[2]

        self.database_folder = self.root / "database"

        self.database_folder.mkdir(exist_ok=True)

        self.database_file = (
            self.database_folder /
            "nfse_enterprise.db"
        )

        self.connection = None
        self._lock = threading.Lock()

        self.connect()

        Migrations.run(self)

        self._initialized = True

    # ==========================================================

    def connect(self):

        if self.connection is None:

            self.connection = sqlite3.connect(
                self.database_file,
                check_same_thread=False,
            )

            self.connection.row_factory = sqlite3.Row

    # ==========================================================

    def close(self):

        if self.connection:

            self.connection.close()

            self.connection = None

    # ==========================================================

    def execute(
        self,
        sql,
        parameters=(),
    ):
        with self._lock:
            cursor = self.connection.cursor()
            cursor.execute(
                sql,
                parameters,
            )
            self.connection.commit()
            return cursor

    # ==========================================================

    def query(
        self,
        sql,
        parameters=(),
    ):
        with self._lock:
            cursor = self.connection.cursor()
            cursor.execute(
                sql,
                parameters,
            )
            return cursor.fetchall()

    # ==========================================================

    def cursor(self):
        return self.connection.cursor()

    # ==========================================================

    def commit(self):
        with self._lock:
            self.connection.commit()

    def rollback(self):
        with self._lock:
            self.connection.rollback()