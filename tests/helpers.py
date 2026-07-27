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
            cursor.execute(self._prepare_sql(sql), parameters)
            self.connection.commit()
            return cursor

    def query(self, sql, parameters=()):
        with self._lock:
            cursor = self.connection.cursor()
            cursor.execute(self._prepare_sql(sql), parameters)
            return cursor.fetchall()

    def close(self):
        self.connection.close()

    @contextmanager
    def transaction(self):
        with self._lock:
            cursor = self.connection.cursor()
            try:
                yield MemoryCursor(cursor, self)
                self.connection.commit()
            except Exception:
                self.connection.rollback()
                raise

    @staticmethod
    def _prepare_sql(sql):
        return str(sql).replace("BIGSERIAL PRIMARY KEY", "INTEGER PRIMARY KEY AUTOINCREMENT")


class MemoryCursor:
    def __init__(self, cursor, database):
        self._cursor = cursor
        self._database = database

    def execute(self, sql, parameters=()):
        return self._cursor.execute(self._database._prepare_sql(sql), parameters)

    def executemany(self, sql, seq_of_parameters):
        return self._cursor.executemany(self._database._prepare_sql(sql), seq_of_parameters)

    def __getattr__(self, name):
        return getattr(self._cursor, name)
