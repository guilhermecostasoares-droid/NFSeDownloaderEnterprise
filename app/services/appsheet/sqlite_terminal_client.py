"""Cliente Terminal baseado no cache SQLite local."""

from __future__ import annotations

import re
from typing import Any

from app.repositories.appsheet_cache_repository import AppSheetCacheRepository
from app.services.appsheet.appsheet_client import AppSheetError


class SQLiteTerminalClient:
    """Implementa a interface usada por TerminalService sobre SQLite.

    O armazenamento fisico continua em appsheet_cache_rows, preservando os
    dados ja sincronizados/importados e evitando uma migracao destrutiva.
    """

    def __init__(self, cache: AppSheetCacheRepository):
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
        payload = [dict(row) for row in rows]
        self.cache.upsert_rows(table_name, payload)
        return payload

    def edit(self, table_name: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        payload = [dict(row) for row in rows]
        self.cache.upsert_rows(table_name, payload)
        return payload

    def delete(self, table_name: str, keys: list[dict[str, Any]]) -> list[dict[str, Any]]:
        payload = [dict(row) for row in keys]
        self.cache.delete_rows(table_name, payload)
        return payload

    def invoke_action(
        self,
        table_name: str,
        action_name: str,
        keys: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        raise AppSheetError(
            f"Acao '{action_name}' em '{table_name}' nao esta disponivel no backend SQLite."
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


def parse_limit_from_selector(selector: str | None, default: int = 5000) -> int:
    """Extrai Top(..., N) de seletores legados, se presentes."""
    if not selector:
        return default
    match = re.search(r",\s*(\d+)\s*\)\s*$", selector.strip())
    if match:
        return int(match.group(1))
    return default
