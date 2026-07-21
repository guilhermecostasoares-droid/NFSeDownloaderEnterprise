import sqlite3
import threading
from contextlib import contextmanager

from app.database.migrations import Migrations


class MemoryDatabase:
    def __init__(self):
        self.connection = sqlite3.connect(":memory:", check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self._lock = threading.Lock()
        Migrations.run(self)

    def execute(self, sql, parameters=()):
        with self._lock:
            cursor = self.connection.cursor()
            cursor.execute(sql, parameters)
            self.connection.commit()
            return cursor

    def query(self, sql, parameters=()):
        with self._lock:
            cursor = self.connection.cursor()
            cursor.execute(sql, parameters)
            return cursor.fetchall()

    def close(self):
        self.connection.close()

    @contextmanager
    def transaction(self):
        with self._lock:
            cursor = self.connection.cursor()
            try:
                yield cursor
                self.connection.commit()
            except Exception:
                self.connection.rollback()
                raise
