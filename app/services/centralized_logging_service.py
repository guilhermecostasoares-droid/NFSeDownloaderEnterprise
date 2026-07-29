from __future__ import annotations

import json
import logging
import os
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any

from app.core.environment import current_environment, database_dsn
from app.version import version_payload


class CentralizedLoggingService:
    def __init__(self, *, log_dir: str | Path = "logs/centralized"):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.environment = current_environment()

    def capture_exception(
        self,
        error: BaseException,
        *,
        source: str,
        context: dict[str, Any] | None = None,
    ) -> None:
        record = self._record(
            level="ERROR",
            message=str(error),
            source=source,
            context=context or {},
            traceback_text="".join(
                traceback.format_exception(type(error), error, error.__traceback__)
            ),
        )
        self._write_jsonl(record)
        self._write_postgres(record)

    def capture_message(
        self,
        message: str,
        *,
        level: str = "INFO",
        source: str = "app",
        context: dict[str, Any] | None = None,
    ) -> None:
        record = self._record(
            level=level,
            message=message,
            source=source,
            context=context or {},
            traceback_text="",
        )
        self._write_jsonl(record)

    def _record(
        self,
        *,
        level: str,
        message: str,
        source: str,
        context: dict[str, Any],
        traceback_text: str,
    ) -> dict[str, Any]:
        return {
            "occurred_at": datetime.now().astimezone().isoformat(timespec="seconds"),
            "environment": self.environment,
            "level": level,
            "source": source,
            "message": message,
            "traceback": traceback_text,
            "context": context,
            "version": version_payload(self.environment),
        }

    def _write_jsonl(self, record: dict[str, Any]) -> None:
        path = self.log_dir / f"errors-{self.environment}.jsonl"
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")

    def _write_postgres(self, record: dict[str, Any]) -> None:
        if os.environ.get("EXPEDIRE_CENTRAL_LOG_POSTGRES", "1").strip() in {"0", "false", "False"}:
            return
        try:
            import psycopg

            with psycopg.connect(database_dsn()) as conn:
                with conn.cursor() as cursor:
                    cursor.execute(
                        """
                        CREATE TABLE IF NOT EXISTS expedire_error_log(
                            id BIGSERIAL PRIMARY KEY,
                            occurred_at TEXT NOT NULL,
                            environment TEXT NOT NULL,
                            level TEXT NOT NULL,
                            source TEXT NOT NULL,
                            message TEXT NOT NULL,
                            traceback TEXT DEFAULT '',
                            context JSONB DEFAULT '{}'::jsonb,
                            version JSONB DEFAULT '{}'::jsonb
                        )
                        """
                    )
                    cursor.execute(
                        """
                        INSERT INTO expedire_error_log(
                            occurred_at, environment, level, source, message,
                            traceback, context, version
                        )
                        VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb, %s::jsonb)
                        """,
                        (
                            record["occurred_at"],
                            record["environment"],
                            record["level"],
                            record["source"],
                            record["message"],
                            record["traceback"],
                            json.dumps(record["context"], ensure_ascii=False, default=str),
                            json.dumps(record["version"], ensure_ascii=False, default=str),
                        ),
                    )
        except Exception as log_error:  # noqa: BLE001
            logging.getLogger(__name__).warning(
                "Falha ao enviar log centralizado: %s",
                log_error,
            )


centralized_logger = CentralizedLoggingService()
