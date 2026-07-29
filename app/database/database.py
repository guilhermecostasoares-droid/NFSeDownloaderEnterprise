from __future__ import annotations

import os
import re
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import psycopg
from psycopg.rows import dict_row

from .migrations import Migrations


class CursorResult:
    def __init__(self, cursor, *, lastrowid: int | None = None):
        self._cursor = cursor
        self.lastrowid = lastrowid

    def __getattr__(self, name):
        return getattr(self._cursor, name)


class Database:
    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self.root = Path(__file__).resolve().parents[2]
        self.connection = None
        self._lock = threading.Lock()
        self.connect()
        Migrations.run(self)
        self._initialized = True

    def connect(self):
        if self.connection is None or getattr(self.connection, "closed", False):
            self.connection = psycopg.connect(
                self._postgres_dsn(),
                connect_timeout=20,
                row_factory=dict_row,
            )

    def close(self):
        if self.connection:
            self.connection.close()
            self.connection = None

    def execute(self, sql, parameters=()):
        with self._lock:
            self.connect()
            cursor = self.connection.cursor()
            query = self._prepare_sql(sql)
            fetch_last_id = self._should_return_id(query)
            if fetch_last_id:
                query = f"{query.rstrip().rstrip(';')} RETURNING id"
            cursor.execute(query, parameters)
            lastrowid = None
            if fetch_last_id:
                row = cursor.fetchone()
                lastrowid = int(row["id"] if isinstance(row, dict) else row[0])
            self.connection.commit()
            return CursorResult(cursor, lastrowid=lastrowid)

    def query(self, sql, parameters=()):
        with self._lock:
            self.connect()
            cursor = self.connection.cursor()
            cursor.execute(self._prepare_sql(sql), parameters)
            return cursor.fetchall()

    def cursor(self):
        self.connect()
        return self.connection.cursor()

    def commit(self):
        with self._lock:
            self.connect()
            self.connection.commit()

    def rollback(self):
        with self._lock:
            self.connect()
            self.connection.rollback()

    @contextmanager
    def transaction(self):
        with self._lock:
            self.connect()
            cursor = self.connection.cursor()
            try:
                yield TransactionCursor(cursor, self)
                self.connection.commit()
            except Exception:
                self.connection.rollback()
                raise

    @classmethod
    def _prepare_sql(cls, sql: str) -> str:
        query = str(sql)
        query = query.replace("?", "%s")
        query = query.replace("COLLATE NOCASE", "")
        query = re.sub(r"date\('now',\s*'localtime'\)", "CURRENT_DATE", query, flags=re.I)
        query = re.sub(r"DATE\(([^)]+)\)", r"DATE(\1)", query)
        return query

    @staticmethod
    def _should_return_id(query: str) -> bool:
        normalized = query.lstrip().casefold()
        return (
            normalized.startswith("insert into")
            and " returning " not in normalized
            and " values " in normalized
            and re.match(
                r"insert\s+into\s+("
                r"downloads|service_invoices|service_recipients|logs|municipios|"
                r"operational_audit_log|erp_[a-z_]+"
                r")\b",
                normalized,
            )
            is not None
        )

    def _postgres_dsn(self) -> str:
        env_path = self.root / ".env"
        if env_path.exists():
            for raw_line in env_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
        dsn = os.environ.get("EXPEDIRE_POSTGRES_DSN", "").strip()
        if not dsn:
            raise RuntimeError("EXPEDIRE_POSTGRES_DSN nao configurado.")
        return dsn


class TransactionCursor:
    def __init__(self, cursor, database: Database):
        self._cursor = cursor
        self._database = database

    def execute(self, sql, parameters=()):
        query = self._database._prepare_sql(sql)
        fetch_last_id = self._database._should_return_id(query)
        if fetch_last_id:
            query = f"{query.rstrip().rstrip(';')} RETURNING id"
        self._cursor.execute(query, parameters)
        self.lastrowid = None
        if fetch_last_id:
            row = self._cursor.fetchone()
            self.lastrowid = int(row["id"] if isinstance(row, dict) else row[0])
        return self

    def executemany(self, sql, seq_of_parameters):
        self._cursor.executemany(self._database._prepare_sql(sql), seq_of_parameters)
        return self

    def fetchone(self):
        return self._cursor.fetchone()

    def fetchall(self):
        return self._cursor.fetchall()

    def __getattr__(self, name):
        return getattr(self._cursor, name)
