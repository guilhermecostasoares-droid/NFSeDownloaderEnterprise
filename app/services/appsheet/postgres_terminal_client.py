"""Cliente Terminal baseado no cache PostgreSQL compartilhado."""

from __future__ import annotations

from typing import Any

from app.repositories.postgres_appsheet_cache_repository import PostgresAppSheetCacheRepository
from app.services.appsheet.appsheet_client import AppSheetError
from app.services.appsheet.sqlite_terminal_client import parse_limit_from_selector


class PostgresTerminalClient:
    def __init__(self, cache: PostgresAppSheetCacheRepository):
        self.cache = cache

    def find(
        self,
        table_name: str,
        *,
        selector: str | None = None,
        keys: list[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        limit = parse_limit_from_selector(selector, default=0) if selector else 0
        if keys:
            rows = self.cache.find_rows_by_keys(table_name, keys)
        elif limit:
            rows = self.cache.list_rows(table_name, limit=limit)
            return self._select_newest(rows, limit)
        else:
            # Sem chave/selector: nao materializa a tabela inteira.
            rows = self.cache.list_rows(table_name, limit=500)
        if limit:
            rows = self._select_newest(rows, limit)
        return rows

    def find_many(
        self,
        table_names: list[str],
        *,
        limits: dict[str, int] | None = None,
    ) -> dict[str, list[dict[str, Any]]]:
        limits = limits or {}
        return {
            table_name: self.find(
                table_name,
                selector=f"Top(OrderBy(Filter(\"{table_name}\", TRUE), [_RowNumber], FALSE), {limits[table_name]})"
                if table_name in limits
                else None,
            )
            for table_name in table_names
        }

    def add(self, table_name: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        del table_name
        return [dict(row) for row in rows]

    def edit(self, table_name: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        del table_name
        return [dict(row) for row in rows]

    def delete(self, table_name: str, keys: list[dict[str, Any]]) -> list[dict[str, Any]]:
        del table_name
        return [dict(row) for row in keys]

    def invoke_action(
        self,
        table_name: str,
        action_name: str,
        keys: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        raise AppSheetError(
            f"Acao '{action_name}' em '{table_name}' nao esta disponivel no backend PostgreSQL."
        )

    @classmethod
    def _select_newest(cls, rows: list[dict[str, Any]], limit: int) -> list[dict[str, Any]]:
        if limit <= 0 or len(rows) <= limit:
            return rows
        newest = sorted(rows, key=lambda row: cls._row_number(row), reverse=True)[:limit]
        return sorted(newest, key=lambda row: cls._row_number(row))

    @staticmethod
    def _row_number(row: dict[str, Any]) -> int:
        try:
            return int(row.get("_RowNumber") or 0)
        except (TypeError, ValueError):
            return 0
