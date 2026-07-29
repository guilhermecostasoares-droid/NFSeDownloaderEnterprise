"""Cache compartilhado PostgreSQL das tabelas do Terminal Expedire."""

from __future__ import annotations

import os
import re
import threading
import unicodedata
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from app.core.environment import database_dsn
from app.core.tenant_context import DEFAULT_BRANCH_ID, DEFAULT_COMPANY_ID
from app.repositories.appsheet_cache_repository import AppSheetCacheRepository

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class PostgresAppSheetCacheRepository:
    def __init__(
        self,
        dsn: str | None = None,
        *,
        company_id: str = DEFAULT_COMPANY_ID,
        branch_id: str = DEFAULT_BRANCH_ID,
    ):
        self.dsn = dsn or self._postgres_dsn()
        self.company_id = str(company_id or DEFAULT_COMPANY_ID)
        self.branch_id = str(branch_id or DEFAULT_BRANCH_ID)
        self._table_catalog: dict[str, str] = {}
        self._column_catalog: dict[str, dict[str, str]] = {}
        self._physical_column_cache: dict[str, set[str]] = {}
        self._query_connection = None
        self._query_lock = threading.Lock()

    def has_table(self, table_name: str) -> bool:
        if target_table := self._target_table(table_name):
            rows = self._query(
                "SELECT to_regclass(%s) AS exists",
                (target_table,),
            )
            if rows and rows[0]["exists"]:
                return True
        return self._cache_has_table(table_name)

    def get_meta(self, table_name: str) -> dict[str, Any] | None:
        if target_table := self._target_table(table_name):
            rows = self._query(
                sql.SQL(
                    """
                    SELECT
                        %s AS table_name,
                        COALESCE(MAX(materialized_at)::text, '') AS synced_at,
                        COUNT(*) AS row_count,
                        'ok' AS status,
                        '' AS message
                    FROM {}
                    {}
                    """
                ).format(
                    sql.Identifier(target_table),
                    self._scope_where_sql(target_table, prefix="WHERE"),
                ),
                (table_name,),
            )
            if rows:
                row = rows[0]
                return {
                    "table_name": row["table_name"],
                    "synced_at": row["synced_at"],
                    "row_count": int(row["row_count"] or 0),
                    "status": row["status"] or "",
                    "message": row["message"] or "",
                }
        rows = self._query(
            """
            SELECT table_name, synced_at, row_count, status, message
            FROM appsheet_cache_meta
            WHERE table_name = %s
              AND company_id = %s
              AND branch_id = %s
            """,
            (table_name, self.company_id, self.branch_id),
        )
        if not rows:
            return None
        row = rows[0]
        return {
            "table_name": row["table_name"],
            "synced_at": row["synced_at"],
            "row_count": int(row["row_count"] or 0),
            "status": row["status"] or "",
            "message": row["message"] or "",
        }

    def list_rows(
        self,
        table_name: str,
        *,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        skip = max(0, int(offset or 0))
        if target_table := self._target_table(table_name):
            query = sql.SQL("SELECT raw_payload AS payload FROM {} ORDER BY source_row_key").format(
                sql.Identifier(target_table)
            )
            params: list[Any] = []
            scope_clause, scope_params = self._scope_clause(target_table)
            if scope_clause is not None:
                query = sql.SQL("SELECT raw_payload AS payload FROM {} WHERE {} ORDER BY source_row_key").format(
                    sql.Identifier(target_table),
                    scope_clause,
                )
                params.extend(scope_params)
            if limit is not None:
                query += sql.SQL(" LIMIT %s")
                params.append(int(limit))
            if skip:
                query += sql.SQL(" OFFSET %s")
                params.append(skip)
            return self._payload_rows(self._query(query, tuple(params)))
        return self._cache_list_rows(table_name, limit=limit, offset=skip)

    def distinct_values(
        self,
        table_name: str,
        columns: tuple[str, ...],
        *,
        limit: int = 5000,
    ) -> list[str]:
        """Valores distintos de colunas materializadas (catalogo de filtros)."""
        target_table = self._target_table(table_name)
        if not target_table:
            return self._distinct_from_rows(
                self._cache_list_rows(table_name, limit=None),
                columns,
                limit=limit,
            )
        column_map = self._columns_for(table_name)
        mapped = [
            column_map[source]
            for source in columns
            if source in column_map
        ]
        if not mapped:
            return self._distinct_from_rows(
                self.list_rows(table_name, limit=None),
                columns,
                limit=limit,
            )
        coalesce = sql.SQL("NULLIF(TRIM(COALESCE({})), '')").format(
            sql.SQL(", ").join(sql.Identifier(col) for col in mapped)
        )
        query = sql.SQL(
            "SELECT DISTINCT {} AS value FROM {} "
            "WHERE {} IS NOT NULL ORDER BY value LIMIT %s"
        ).format(coalesce, sql.Identifier(target_table), coalesce)
        rows = self._query(query, (int(limit),))
        values = [
            str(row.get("value") or "").strip()
            for row in rows
            if str(row.get("value") or "").strip()
        ]
        values.sort(key=str.casefold)
        return values

    @staticmethod
    def _distinct_from_rows(
        rows: list[dict[str, Any]],
        columns: tuple[str, ...],
        *,
        limit: int,
    ) -> list[str]:
        values: list[str] = []
        seen: set[str] = set()
        for row in rows or []:
            for column in columns:
                text = str(row.get(column) or "").strip()
                if not text:
                    continue
                key = text.casefold()
                if key in seen:
                    break
                seen.add(key)
                values.append(text)
                break
            if len(values) >= int(limit):
                break
        values.sort(key=str.casefold)
        return values

    def list_rows_filtered(
        self,
        table_name: str,
        *,
        predicates: list[dict[str, Any]] | None = None,
        search_text: str = "",
        limit: int | None = None,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """Lista linhas com predicados tipados (eq/contains/date_range) no Neon."""
        skip = max(0, int(offset or 0))
        target_table = self._target_table(table_name)
        if not target_table:
            rows = self._cache_list_rows(table_name, limit=None)
            return self._filter_payloads_in_memory(
                rows,
                predicates=predicates,
                search_text=search_text,
                limit=limit,
                offset=skip,
            )

        column_map = self._columns_for(table_name)
        where_parts: list[Any] = []
        params: list[Any] = []

        for pred in predicates or []:
            clause, clause_params = self._predicate_sql(pred, column_map)
            if clause is None:
                continue
            where_parts.append(clause)
            params.extend(clause_params)

        needle = str(search_text or "").strip()
        if needle:
            # Busca textual ampla no payload (seguro e indexavel via gin futuro).
            where_parts.append(sql.SQL("raw_payload::text ILIKE %s"))
            params.append(f"%{needle}%")

        query = sql.SQL("SELECT raw_payload AS payload FROM {}").format(
            sql.Identifier(target_table)
        )
        scope_clause, scope_params = self._scope_clause(target_table)
        if scope_clause is not None:
            where_parts.insert(0, scope_clause)
            params = [*scope_params, *params]
        if where_parts:
            query += sql.SQL(" WHERE ") + sql.SQL(" AND ").join(where_parts)
        query += sql.SQL(" ORDER BY materialized_at DESC NULLS LAST, source_row_key")
        if limit is not None:
            query += sql.SQL(" LIMIT %s")
            params.append(int(limit))
        if skip:
            query += sql.SQL(" OFFSET %s")
            params.append(skip)
        return self._payload_rows(self._query(query, tuple(params)))

    def _predicate_sql(
        self,
        pred: dict[str, Any],
        column_map: dict[str, str],
    ) -> tuple[Any | None, list[Any]]:
        op = str(pred.get("op") or "").strip()
        columns = [
            column_map[source]
            for source in (pred.get("columns") or ())
            if source in column_map
        ]
        if not columns:
            return None, []

        if op == "eq":
            value = str(pred.get("value") or "").strip()
            if not value:
                return None, []
            parts = [
                sql.SQL("LOWER(COALESCE({}, '')) = LOWER(%s)").format(sql.Identifier(col))
                for col in columns
            ]
            return sql.SQL("({})").format(sql.SQL(" OR ").join(parts)), [value] * len(columns)

        if op == "in":
            values = [
                str(item or "").strip()
                for item in (pred.get("values") or [])
                if str(item or "").strip()
            ]
            if not values:
                return None, []
            parts = [
                sql.SQL("LOWER(COALESCE({}, '')) IN ({})").format(
                    sql.Identifier(col),
                    sql.SQL(", ").join(sql.SQL("LOWER(%s)") for _ in values),
                )
                for col in columns
            ]
            return (
                sql.SQL("({})").format(sql.SQL(" OR ").join(parts)),
                values * len(columns),
            )

        if op in {"contains", "any_contains"}:
            value = str(pred.get("value") or "").strip()
            if not value:
                return None, []
            pattern = f"%{value}%"
            parts = [
                sql.SQL("COALESCE({}, '') ILIKE %s").format(sql.Identifier(col))
                for col in columns
            ]
            return sql.SQL("({})").format(sql.SQL(" OR ").join(parts)), [pattern] * len(
                columns
            )

        if op == "date_range":
            start = pred.get("start")
            end = pred.get("end")
            if start is None and end is None:
                return None, []
            # Aceita DD/MM/YYYY (lotes) e YYYY-MM-DD[ HH:MM:SS] (transportes).
            br_re = r"^[0-9]{2}/[0-9]{2}/[0-9]{4}"
            iso_re = r"^[0-9]{4}-[0-9]{2}-[0-9]{2}"
            range_parts: list[Any] = []
            range_params: list[Any] = []
            for col in columns:
                col_id = sql.Identifier(col)
                expr = sql.SQL(
                    "CASE "
                    "WHEN COALESCE({}, '') ~ %s "
                    "THEN to_date(substring({} from 1 for 10), 'DD/MM/YYYY') "
                    "WHEN COALESCE({}, '') ~ %s "
                    "THEN to_date(substring({} from 1 for 10), 'YYYY-MM-DD') "
                    "END"
                ).format(col_id, col_id, col_id, col_id)
                if start is not None and end is not None:
                    range_parts.append(sql.SQL("({} BETWEEN %s AND %s)").format(expr))
                    range_params.extend([br_re, iso_re, start, end])
                elif start is not None:
                    range_parts.append(sql.SQL("({} >= %s)").format(expr))
                    range_params.extend([br_re, iso_re, start])
                else:
                    range_parts.append(sql.SQL("({} <= %s)").format(expr))
                    range_params.extend([br_re, iso_re, end])
            return (
                sql.SQL("({})").format(sql.SQL(" OR ").join(range_parts)),
                range_params,
            )

        return None, []

    @staticmethod
    def _filter_payloads_in_memory(
        rows: list[dict[str, Any]],
        *,
        predicates: list[dict[str, Any]] | None,
        search_text: str,
        limit: int | None,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        needle = str(search_text or "").strip().casefold()
        skip = max(0, int(offset or 0))
        result: list[dict[str, Any]] = []
        matched = 0
        for row in rows:
            if needle:
                blob = " ".join(str(v).casefold() for v in row.values() if v not in (None, ""))
                if needle not in blob:
                    continue
            if predicates and not PostgresAppSheetCacheRepository._row_matches_predicates(
                row, predicates
            ):
                continue
            if matched < skip:
                matched += 1
                continue
            matched += 1
            result.append(row)
            if limit is not None and len(result) >= int(limit):
                break
        return result

    @staticmethod
    def _row_matches_predicates(row: dict[str, Any], predicates: list[dict[str, Any]]) -> bool:
        for pred in predicates:
            op = str(pred.get("op") or "")
            columns = tuple(pred.get("columns") or ())
            values = [str(row.get(col) or "").strip() for col in columns]
            values = [v for v in values if v]
            if op == "eq":
                expected = str(pred.get("value") or "").strip().casefold()
                if expected and not any(v.casefold() == expected for v in values):
                    return False
            elif op == "in":
                wanted = {
                    str(item or "").strip().casefold()
                    for item in (pred.get("values") or [])
                    if str(item or "").strip()
                }
                if wanted and not any(v.casefold() in wanted for v in values):
                    return False
            elif op in {"contains", "any_contains"}:
                needle = str(pred.get("value") or "").strip().casefold()
                if needle and not any(needle in v.casefold() for v in values):
                    return False
            elif op == "date_range":
                start = pred.get("start")
                end = pred.get("end")
                parsed: date | None = None
                for raw in values:
                    text = raw[:10]
                    for fmt in ("%d/%m/%Y", "%Y-%m-%d"):
                        try:
                            parsed = datetime.strptime(text, fmt).date()
                            break
                        except ValueError:
                            continue
                    if parsed is not None:
                        break
                if parsed is None:
                    return False
                if start is not None and parsed < start:
                    return False
                if end is not None and parsed > end:
                    return False
        return True

    def search_rows(
        self,
        table_name: str,
        search_text: str,
        *,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        needle = str(search_text or "").strip()
        if not needle:
            return self.list_rows(table_name, limit=limit)
        if target_table := self._target_table(table_name):
            fast_rows = self._search_target_rows(table_name, target_table, needle, limit=limit)
            if fast_rows is not None:
                return fast_rows
            return []
        return self._cache_search_rows(table_name, needle, limit=limit)

    def _search_target_rows(
        self,
        table_name: str,
        target_table: str,
        needle: str,
        *,
        limit: int | None,
    ) -> list[dict[str, Any]] | None:
        if table_name == "Janelas" and re.fullmatch(r"\d{2}/\d{2}/\d{4}", needle):
            query = sql.SQL("SELECT raw_payload AS payload FROM {} WHERE dia = %s ORDER BY datahora").format(
                sql.Identifier(target_table)
            )
            params: list[Any] = [needle]
        elif table_name == "Transportes":
            query = sql.SQL(
                "SELECT raw_payload AS payload FROM {} "
                "WHERE transporteid = %s OR numerotransporte = %s OR source_row_key = %s "
                "ORDER BY materialized_at DESC"
            ).format(sql.Identifier(target_table))
            params = [needle, needle, f"TransporteId:{needle}"]
        elif table_name == "Agendamentos" and re.fullmatch(r"\d{2}/\d{2}/\d{4}", needle):
            query = sql.SQL(
                "SELECT raw_payload AS payload FROM {} "
                "WHERE inicioprevisto LIKE %s OR dataagendada LIKE %s ORDER BY inicioprevisto"
            ).format(sql.Identifier(target_table))
            params = [f"{needle}%", f"{needle}%"]
        elif table_name == "Agendamentos" and re.fullmatch(r"/\d{2}/\d{4}", needle):
            query = sql.SQL(
                "SELECT raw_payload AS payload FROM {} "
                "WHERE inicioprevisto LIKE %s OR dataagendada LIKE %s ORDER BY inicioprevisto"
            ).format(sql.Identifier(target_table))
            params = [f"%{needle}%", f"%{needle}%"]
        elif table_name == "Notas Fiscais Transporte":
            column_map = self._columns_for(table_name)
            columns = [
                column_map.get(source)
                for source in ("TransporteId", "Numero", "ChaveAcesso", "NotaFiscalId")
                if column_map.get(source)
            ]
            if not columns:
                return None
            query = sql.SQL("SELECT raw_payload AS payload FROM {} WHERE {} ORDER BY materialized_at DESC").format(
                sql.Identifier(target_table),
                sql.SQL(" OR ").join(
                    sql.SQL("{} = %s").format(sql.Identifier(column))
                    for column in columns
                ),
            )
            params = [needle for _column in columns]
        elif table_name == "AgendamentoEventos":
            column_map = self._columns_for(table_name)
            columns = [
                column_map.get(source)
                for source in ("AgendamentoId", "TransporteId", "AgendamentoEventoId")
                if column_map.get(source)
            ]
            if not columns:
                return None
            query = sql.SQL("SELECT raw_payload AS payload FROM {} WHERE {} ORDER BY datahora DESC, materialized_at DESC").format(
                sql.Identifier(target_table),
                sql.SQL(" OR ").join(
                    sql.SQL("{} = %s").format(sql.Identifier(column))
                    for column in columns
                ),
            )
            params = [needle for _column in columns]
        elif table_name in {
            "Agendamentos",
            "TransporteMotoristas",
            "TransporteVeiculos",
            "Fotos Transporte",
        }:
            column_map = self._columns_for(table_name)
            target_column = column_map.get("TransporteId")
            if not target_column:
                return None
            query = sql.SQL(
                "SELECT raw_payload AS payload FROM {} WHERE {} = %s ORDER BY materialized_at DESC"
            ).format(sql.Identifier(target_table), sql.Identifier(target_column))
            params = [needle]
        elif table_name in {
            "Notas Fiscais",
            "Lotes Operacionais",
            "Notas Fiscais do Lote",
            "Imagens",
        }:
            column_map = self._columns_for(table_name)
            columns = [
                column_map.get(source)
                for source in (
                    "LoteId",
                    "Lote",
                    "LoteOriginal",
                    "LoteNovo",
                    "LoteNotaFiscalId",
                    "NotaFiscalId",
                    "AnomaliaId",
                    "ImagemAnomaliaId",
                    "ReclassificacaoId",
                    "NF",
                    "NFAtual",
                    "ChaveAcesso",
                )
                if column_map.get(source)
            ]
            if not columns:
                return None
            query = sql.SQL("SELECT raw_payload AS payload FROM {} WHERE {} ORDER BY materialized_at DESC").format(
                sql.Identifier(target_table),
                sql.SQL(" OR ").join(
                    sql.SQL("LOWER({}) = LOWER(%s)").format(sql.Identifier(column))
                    for column in columns
                ),
            )
            params = [needle for _column in columns]
        else:
            return self._generic_column_search(table_name, target_table, needle, limit=limit)
        if limit is not None:
            query += sql.SQL(" LIMIT %s")
            params.append(int(limit))
        return self._payload_rows(self._query(query, tuple(params)))

    def _generic_column_search(
        self,
        table_name: str,
        target_table: str,
        needle: str,
        *,
        limit: int | None,
    ) -> list[dict[str, Any]] | None:
        column_map = self._columns_for(table_name)
        searchable = [
            target
            for source, target in column_map.items()
            if source
            and not source.startswith("_")
            and any(
                token in source.casefold()
                for token in (
                    "id",
                    "numero",
                    "número",
                    "nf",
                    "nota",
                    "lote",
                    "transporte",
                    "cliente",
                    "nome",
                    "cnpj",
                    "cpf",
                    "status",
                    "data",
                    "chave",
                    "placa",
                    "programa",
                )
            )
        ]
        if not searchable:
            return None
        query = sql.SQL("SELECT raw_payload AS payload FROM {} WHERE {} ORDER BY materialized_at DESC").format(
            sql.Identifier(target_table),
            sql.SQL(" OR ").join(
                sql.SQL("{} ILIKE %s").format(sql.Identifier(column))
                for column in searchable
            ),
        )
        params: list[Any] = [f"%{needle}%" for _column in searchable]
        if limit is not None:
            query += sql.SQL(" LIMIT %s")
            params.append(int(limit))
        return self._payload_rows(self._query(query, tuple(params)))

    def find_rows_by_keys(
        self,
        table_name: str,
        keys: list[dict[str, Any]],
        *,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        row_keys = [
            self._row_key(key, index, table_name)
            for index, key in enumerate(keys)
            if isinstance(key, dict) and key
        ]
        if not row_keys:
            return []

        if target_table := self._target_table(table_name):
            where_parts: list[Any] = [sql.SQL("source_row_key = ANY(%s)")]
            params: list[Any] = [row_keys]
            scope_clause, scope_params = self._scope_clause(target_table)
            if scope_clause is not None:
                where_parts.insert(0, scope_clause)
                params = [*scope_params, *params]
            query = sql.SQL(
                "SELECT raw_payload AS payload FROM {} "
                "WHERE {} ORDER BY source_row_key"
            ).format(sql.Identifier(target_table), sql.SQL(" AND ").join(where_parts))
            if limit is not None:
                query += sql.SQL(" LIMIT %s")
                params.append(int(limit))

            found = self._payload_rows(self._query(query, tuple(params)))
        else:
            found = self._cache_find_rows_by_row_keys(table_name, row_keys, limit=limit)
        if found:
            return found

        candidates = self.list_rows(table_name, limit=None)
        filtered = AppSheetCacheRepository._filter_payloads_by_keys(candidates, keys)
        return filtered[: int(limit)] if limit is not None else filtered

    def find_rows_by_values(
        self,
        table_name: str,
        columns: tuple[str, ...] | list[str],
        values: Any,
        *,
        limit: int | None = None,
        match: str = "exact",
    ) -> list[dict[str, Any]]:
        """Busca por valores de coluna sem carregar a tabela inteira.

        match='exact'    → igualdade case-insensitive
        match='contains' → substring (listas multi-valor)
        """
        source_columns = [str(column).strip() for column in (columns or ()) if str(column).strip()]
        needles = list(
            dict.fromkeys(
                str(value or "").strip()
                for value in (values or [])
                if str(value or "").strip()
            )
        )
        if not source_columns or not needles:
            return []

        mode = str(match or "exact").strip().casefold()
        if target_table := self._target_table(table_name):
            return self._target_find_rows_by_values(
                table_name,
                target_table,
                source_columns,
                needles,
                limit=limit,
                match=mode,
            )
        return self._cache_find_rows_by_values(
            table_name,
            source_columns,
            needles,
            limit=limit,
            match=mode,
        )

    def _target_find_rows_by_values(
        self,
        table_name: str,
        target_table: str,
        source_columns: list[str],
        needles: list[str],
        *,
        limit: int | None,
        match: str,
    ) -> list[dict[str, Any]]:
        column_map = self._columns_for(table_name)
        where_parts: list[Any] = []
        params: list[Any] = []
        lower_needles = [needle.casefold() for needle in needles]

        for source in source_columns:
            mapped = column_map.get(source)
            if match == "contains":
                for needle in needles:
                    pattern = f"%{needle}%"
                    if mapped:
                        where_parts.append(
                            sql.SQL("{} ILIKE %s").format(sql.Identifier(mapped))
                        )
                        params.append(pattern)
                    where_parts.append(sql.SQL("(raw_payload->>%s) ILIKE %s"))
                    params.extend([source, pattern])
            else:
                if mapped:
                    where_parts.append(
                        sql.SQL("LOWER(COALESCE({}, '')) = ANY(%s)").format(
                            sql.Identifier(mapped)
                        )
                    )
                    params.append(lower_needles)
                where_parts.append(
                    sql.SQL("LOWER(COALESCE(raw_payload->>%s, '')) = ANY(%s)")
                )
                params.extend([source, lower_needles])

        if not where_parts:
            return []

        scope_clause, scope_params = self._scope_clause(target_table)
        if scope_clause is not None:
            where_sql = sql.SQL("{} AND ({})").format(
                scope_clause,
                sql.SQL(" OR ").join(where_parts),
            )
            params = [*scope_params, *params]
        else:
            where_sql = sql.SQL(" OR ").join(where_parts)
        query = sql.SQL(
            "SELECT raw_payload AS payload FROM {} WHERE {} "
            "ORDER BY materialized_at DESC NULLS LAST, source_row_key"
        ).format(
            sql.Identifier(target_table),
            where_sql,
        )
        if limit is not None:
            query += sql.SQL(" LIMIT %s")
            params.append(int(limit))
        return self._payload_rows(self._query(query, tuple(params)))

    def _cache_find_rows_by_values(
        self,
        table_name: str,
        source_columns: list[str],
        needles: list[str],
        *,
        limit: int | None,
        match: str,
    ) -> list[dict[str, Any]]:
        where_parts: list[str] = []
        params: list[Any] = [table_name, self.company_id, self.branch_id]
        lower_needles = [needle.casefold() for needle in needles]
        for source in source_columns:
            if match == "contains":
                for needle in needles:
                    where_parts.append("(payload->>%s) ILIKE %s")
                    params.extend([source, f"%{needle}%"])
            else:
                where_parts.append("LOWER(COALESCE(payload->>%s, '')) = ANY(%s)")
                params.extend([source, lower_needles])
        query = (
            "SELECT payload FROM appsheet_cache_rows "
            f"WHERE table_name = %s AND company_id = %s AND branch_id = %s AND ({' OR '.join(where_parts)}) "
            "ORDER BY row_key"
        )
        if limit is not None:
            query += " LIMIT %s"
            params.append(int(limit))
        return self._payload_rows(self._query(query, tuple(params)))

    def replace_table(self, table_name: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
        synced_at = self._now()
        with self._connect() as conn:
            with conn.cursor() as cursor:
                target_table = self._target_table(table_name, cursor=cursor)
                if target_table:
                    physical_columns = self._physical_columns(cursor, target_table)
                    if {"company_id", "branch_id"}.issubset(physical_columns):
                        cursor.execute(
                            sql.SQL(
                                "DELETE FROM {} WHERE company_id = %s AND branch_id = %s"
                            ).format(sql.Identifier(target_table)),
                            (self.company_id, self.branch_id),
                        )
                    else:
                        cursor.execute(
                            sql.SQL("TRUNCATE {}").format(sql.Identifier(target_table))
                        )
                else:
                    physical_columns = set()
                cursor.execute(
                    """
                    DELETE FROM appsheet_cache_rows
                    WHERE table_name = %s AND company_id = %s AND branch_id = %s
                    """,
                    (table_name, self.company_id, self.branch_id),
                )
                seen_keys: dict[str, int] = {}
                for index, row in enumerate(rows):
                    row_key = self._row_key(row, index, table_name)
                    repeat = seen_keys.get(row_key, 0)
                    seen_keys[row_key] = repeat + 1
                    if repeat:
                        row_key = f"{row_key}#{repeat + 1}"
                    self._upsert_cache_row(cursor, table_name, row_key, row)
                    if target_table:
                        self._upsert_terminal_row(
                            cursor,
                            table_name,
                            target_table,
                            row_key,
                            row,
                            physical_columns=physical_columns,
                        )
                cursor.execute(
                    """
                    INSERT INTO appsheet_cache_meta(
                        table_name, synced_at, row_count, status, message, company_id, branch_id
                    )
                    VALUES (%s, %s, %s, 'ok', '', %s, %s)
                    ON CONFLICT(company_id, branch_id, table_name) DO UPDATE SET
                        synced_at = excluded.synced_at,
                        row_count = excluded.row_count,
                        status = excluded.status,
                        message = excluded.message
                    """,
                    (table_name, synced_at, len(rows), self.company_id, self.branch_id),
                )
                if target_table:
                    self._update_table_catalog_count(
                        cursor,
                        table_name,
                        target_table,
                        len(rows),
                    )
        return {
            "table_name": table_name,
            "synced_at": synced_at,
            "row_count": len(rows),
            "status": "ok",
            "message": "",
        }

    def upsert_rows(self, table_name: str, rows: list[dict[str, Any]]) -> None:
        if not rows:
            return
        synced_at = self._now()
        with self._connect() as conn:
            with conn.cursor() as cursor:
                target_table = self._target_table(table_name, cursor=cursor)
                physical_columns = (
                    self._physical_columns(cursor, target_table) if target_table else set()
                )
                for index, row in enumerate(rows):
                    row_key = self._row_key(row, index, table_name)
                    self._upsert_cache_row(cursor, table_name, row_key, row)
                    if target_table:
                        self._upsert_terminal_row(
                            cursor,
                            table_name,
                            target_table,
                            row_key,
                            row,
                            physical_columns=physical_columns,
                        )
                cursor.execute(
                    """
                    SELECT COUNT(*) AS total
                    FROM appsheet_cache_rows
                    WHERE table_name = %s AND company_id = %s AND branch_id = %s
                    """,
                    (table_name, self.company_id, self.branch_id),
                )
                total = int(cursor.fetchone()["total"])
                cursor.execute(
                    """
                    INSERT INTO appsheet_cache_meta(
                        table_name, synced_at, row_count, status, message, company_id, branch_id
                    )
                    VALUES (%s, %s, %s, 'ok', '', %s, %s)
                    ON CONFLICT(company_id, branch_id, table_name) DO UPDATE SET
                        synced_at = excluded.synced_at,
                        row_count = excluded.row_count,
                        status = 'ok'
                    """,
                    (table_name, synced_at, total, self.company_id, self.branch_id),
                )
                if target_table:
                    self._update_table_catalog_count(cursor, table_name, target_table, total)

    def delete_rows(self, table_name: str, keys: list[dict[str, Any]]) -> None:
        if not keys:
            return
        with self._connect() as conn:
            with conn.cursor() as cursor:
                target_table = self._target_table(table_name, cursor=cursor)
                for index, key_row in enumerate(keys):
                    row_key = self._row_key(key_row, index, table_name)
                    cursor.execute(
                        """
                        DELETE FROM appsheet_cache_rows
                        WHERE table_name = %s
                          AND row_key = %s
                          AND company_id = %s
                          AND branch_id = %s
                        """,
                        (table_name, row_key, self.company_id, self.branch_id),
                    )
                    cache_deleted = cursor.rowcount
                    if target_table:
                        physical_columns = self._physical_columns(cursor, target_table)
                        if {"company_id", "branch_id"}.issubset(physical_columns):
                            cursor.execute(
                                sql.SQL(
                                    """
                                    DELETE FROM {}
                                    WHERE source_row_key = %s
                                      AND company_id = %s
                                      AND branch_id = %s
                                    """
                                ).format(sql.Identifier(target_table)),
                                (row_key, self.company_id, self.branch_id),
                            )
                        else:
                            cursor.execute(
                                sql.SQL("DELETE FROM {} WHERE source_row_key = %s").format(
                                    sql.Identifier(target_table)
                                ),
                                (row_key,),
                            )
                        target_deleted = cursor.rowcount
                    else:
                        target_deleted = 0
                    if not cache_deleted:
                        self._delete_cache_rows_by_payload(cursor, table_name, key_row)
                    if target_table and not target_deleted:
                        self._delete_terminal_rows_by_payload(
                            cursor,
                            table_name,
                            target_table,
                            key_row,
                        )
                cursor.execute(
                    """
                    SELECT COUNT(*) AS total
                    FROM appsheet_cache_rows
                    WHERE table_name = %s AND company_id = %s AND branch_id = %s
                    """,
                    (table_name, self.company_id, self.branch_id),
                )
                total = int(cursor.fetchone()["total"])
                cursor.execute(
                    """
                    UPDATE appsheet_cache_meta
                    SET row_count = %s, synced_at = %s
                    WHERE table_name = %s AND company_id = %s AND branch_id = %s
                    """,
                    (total, self._now(), table_name, self.company_id, self.branch_id),
                )
                if target_table:
                    self._update_table_catalog_count(cursor, table_name, target_table, total)

    def _delete_cache_rows_by_payload(self, cursor, table_name: str, key_row: dict[str, Any]) -> None:
        filters = self._key_filters(key_row)
        for column, value in filters:
            cursor.execute(
                """
                DELETE FROM appsheet_cache_rows
                WHERE table_name = %s
                  AND company_id = %s
                  AND branch_id = %s
                  AND payload->>%s = %s
                """,
                (table_name, self.company_id, self.branch_id, column, value),
            )
            if cursor.rowcount:
                return

    def _delete_terminal_rows_by_payload(
        self,
        cursor,
        table_name: str,
        target_table: str,
        key_row: dict[str, Any],
    ) -> None:
        column_map = self._columns_for(table_name, cursor=cursor)
        for source_column, value in self._key_filters(key_row):
            target_column = column_map.get(source_column)
            if target_column:
                cursor.execute(
                    sql.SQL("DELETE FROM {} WHERE {} = %s").format(
                        sql.Identifier(target_table),
                        sql.Identifier(target_column),
                    ),
                    (value,),
                )
            else:
                cursor.execute(
                    sql.SQL("DELETE FROM {} WHERE raw_payload->>%s = %s").format(
                        sql.Identifier(target_table)
                    ),
                    (source_column, value),
                )
            if cursor.rowcount:
                return

    @staticmethod
    def _key_filters(key_row: dict[str, Any]) -> list[tuple[str, str]]:
        priority = (
            "TransporteId",
            "AgendamentoId",
            "AgendamentoEventoId",
            "EventoId",
            "NotaFiscalId",
            "TransporteMotoristaId",
            "TransporteVeiculoId",
            "FotoId",
            "ColetaId",
            "LoteTransporteId",
            "LoteNotaFiscalId",
            "LoteId",
            "Lote",
            "AnomaliaId",
            "ImagemAnomaliaId",
            "ReclassificacaoId",
            "JanelaId",
            "_Id",
            "Row Id",
            "Row ID",
            "Key",
            "Chave",
            "NumeroTransporte",
            "Numero",
        )
        result: list[tuple[str, str]] = []
        for column in priority:
            value = str(key_row.get(column) or "").strip()
            if value:
                result.append((column, value))
        return result

    def mark_error(self, table_name: str, message: str) -> None:
        with self._connect() as conn:
            with conn.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO appsheet_cache_meta(
                        table_name, synced_at, row_count, status, message, company_id, branch_id
                    )
                    VALUES (%s, %s, 0, 'error', %s, %s, %s)
                    ON CONFLICT(company_id, branch_id, table_name) DO UPDATE SET
                        status = 'error',
                        message = excluded.message
                    """,
                    (table_name, self._now(), message[:500], self.company_id, self.branch_id),
                )

    def _query(self, query, parameters: tuple[Any, ...] = ()) -> list[dict[str, Any]]:
        with self._query_lock:
            conn = self._query_connection
            if conn is None or conn.closed:
                conn = self._connect()
                conn.autocommit = True
                self._query_connection = conn
            try:
                with conn.cursor() as cursor:
                    cursor.execute(query, parameters)
                    return list(cursor.fetchall())
            except psycopg.Error:
                try:
                    conn.rollback()
                except psycopg.Error:
                    pass
                try:
                    conn.close()
                except psycopg.Error:
                    pass
                self._query_connection = None
                raise

    def _connect(self):
        return psycopg.connect(self.dsn, connect_timeout=20, row_factory=dict_row)

    def _target_table(self, table_name: str, *, cursor=None) -> str:
        if not self._table_catalog:
            self._load_catalog(cursor=cursor)
        return self._table_catalog.get(table_name, "")

    def _columns_for(self, table_name: str, *, cursor=None) -> dict[str, str]:
        if table_name not in self._column_catalog:
            self._load_columns(table_name, cursor=cursor)
        return self._column_catalog.get(table_name, {})

    def _load_catalog(self, *, cursor=None) -> None:
        query = "SELECT source_table, target_table FROM terminal_table_catalog"
        try:
            if cursor is not None:
                cursor.execute(query)
                rows = cursor.fetchall()
            else:
                rows = self._query(query)
        except psycopg.Error:
            self._table_catalog = {}
            return
        self._table_catalog = {row["source_table"]: row["target_table"] for row in rows}

    def _load_columns(self, table_name: str, *, cursor=None) -> None:
        query = """
            SELECT source_column, target_column
            FROM terminal_column_catalog
            WHERE source_table = %s
        """
        if cursor is not None:
            cursor.execute(query, (table_name,))
            rows = cursor.fetchall()
        else:
            rows = self._query(query, (table_name,))
        self._column_catalog[table_name] = {
            row["source_column"]: row["target_column"] for row in rows
        }

    def _ensure_terminal_columns(
        self,
        cursor,
        table_name: str,
        target_table: str,
        row: dict[str, Any],
        *,
        physical_columns: set[str] | None = None,
    ) -> dict[str, str]:
        column_map = dict(self._columns_for(table_name, cursor=cursor))
        physical = physical_columns if physical_columns is not None else self._physical_columns(
            cursor, target_table
        )
        used = set(column_map.values()) | {
            "source_table",
            "source_row_key",
            "raw_payload",
            "materialized_at",
        }
        changed = False
        for source_column in row:
            target_column = column_map.get(source_column)
            if target_column and target_column in physical:
                continue
            if not target_column:
                target_column = self._unique_name(self._slugify(source_column), used)
            used.add(target_column)
            if target_column not in physical:
                cursor.execute(
                    sql.SQL("ALTER TABLE {} ADD COLUMN IF NOT EXISTS {} text").format(
                        sql.Identifier(target_table),
                        sql.Identifier(target_column),
                    )
                )
                physical.add(target_column)
            cursor.execute(
                """
                INSERT INTO terminal_column_catalog(
                    source_table, target_table, source_column, target_column
                )
                VALUES (%s, %s, %s, %s)
                ON CONFLICT(source_table, source_column) DO UPDATE SET
                    target_table = excluded.target_table,
                    target_column = excluded.target_column
                """,
                (table_name, target_table, source_column, target_column),
            )
            column_map[source_column] = target_column
            changed = True
        if changed:
            self._column_catalog[table_name] = column_map
        return column_map

    @staticmethod
    def _physical_columns(cursor, target_table: str) -> set[str]:
        cursor.execute(
            """
            SELECT column_name
            FROM information_schema.columns
            WHERE table_schema = current_schema()
              AND table_name = %s
            """,
            (target_table,),
        )
        return {str(row["column_name"]) for row in cursor.fetchall()}

    def _table_columns(self, table_name: str) -> set[str]:
        if table_name not in self._physical_column_cache:
            rows = self._query(
                """
                SELECT column_name
                FROM information_schema.columns
                WHERE table_schema = current_schema()
                  AND table_name = %s
                """,
                (table_name,),
            )
            self._physical_column_cache[table_name] = {
                str(row["column_name"]) for row in rows
            }
        return self._physical_column_cache[table_name]

    def _scope_clause(self, table_name: str) -> tuple[Any | None, list[Any]]:
        columns = self._table_columns(table_name)
        if {"company_id", "branch_id"}.issubset(columns):
            return (
                sql.SQL("company_id = %s AND branch_id = %s"),
                [self.company_id, self.branch_id],
            )
        return None, []

    def _scope_where_sql(self, table_name: str, *, prefix: str = "WHERE"):
        columns = self._table_columns(table_name)
        if {"company_id", "branch_id"}.issubset(columns):
            return sql.SQL("{} company_id = {} AND branch_id = {}").format(
                sql.SQL(prefix),
                sql.Literal(self.company_id),
                sql.Literal(self.branch_id),
            )
        return sql.SQL("")

    def _upsert_terminal_row(
        self,
        cursor,
        table_name: str,
        target_table: str,
        row_key: str,
        row: dict[str, Any],
        *,
        physical_columns: set[str] | None = None,
    ) -> None:
        row = self._sanitize_terminal_row(table_name, row)
        column_map = self._ensure_terminal_columns(
            cursor,
            table_name,
            target_table,
            row,
            physical_columns=physical_columns,
        )
        physical_columns = physical_columns or self._physical_columns(cursor, target_table)
        source_columns = [source for source in row if source in column_map]
        target_columns = [
            "source_table",
            "source_row_key",
            "raw_payload",
            *[column_map[source] for source in source_columns],
        ]
        values = [table_name, row_key, Jsonb(row), *[row.get(source) for source in source_columns]]
        conflict_columns = ["source_row_key"]
        if {"company_id", "branch_id"}.issubset(physical_columns):
            target_columns = ["company_id", "branch_id", *target_columns]
            values = [self.company_id, self.branch_id, *values]
            conflict_columns = ["company_id", "branch_id", "source_row_key"]
        assignments = [
            sql.SQL("{} = EXCLUDED.{}").format(sql.Identifier("raw_payload"), sql.Identifier("raw_payload")),
            sql.SQL("{} = now()").format(sql.Identifier("materialized_at")),
            *[
                sql.SQL("{} = EXCLUDED.{}").format(
                    sql.Identifier(column_map[source]),
                    sql.Identifier(column_map[source]),
                )
                for source in source_columns
            ],
        ]
        cursor.execute(
            sql.SQL("INSERT INTO {} ({}) VALUES ({}) ON CONFLICT({}) DO UPDATE SET {}").format(
                sql.Identifier(target_table),
                sql.SQL(", ").join(sql.Identifier(column) for column in target_columns),
                sql.SQL(", ").join(sql.Placeholder() for _ in values),
                sql.SQL(", ").join(sql.Identifier(column) for column in conflict_columns),
                sql.SQL(", ").join(assignments),
            ),
            values,
        )

    @staticmethod
    def _sanitize_terminal_row(table_name: str, row: dict[str, Any]) -> dict[str, Any]:
        """Remove campos fora do schema materializado Neon."""
        if table_name == "Transportes":
            omitted = {"Cliente", "Material"}
            if omitted.intersection(row):
                return {key: value for key, value in row.items() if key not in omitted}
            return row
        # Juncoes M:N: so chaves de vinculo (evita ALTER/INSERT de auditoria no DDL).
        junction_allowed = {
            "Notas Fiscais do Lote": {
                "LoteNotaFiscalId",
                "NotaFiscalId",
                "LoteId",
            },
            "Transportes do Lote": {
                "LoteTransporteId",
                "LoteId",
                "Lote",
                "TransporteId",
                "TipoOperacao",
                "TipoVinculo",
                "DataVinculo",
                "Origem",
            },
        }
        allowed = junction_allowed.get(table_name)
        if not allowed:
            return row
        return {key: value for key, value in row.items() if key in allowed}

    def _upsert_cache_row(self, cursor, table_name: str, row_key: str, row: dict[str, Any]) -> None:
        cursor.execute(
            """
            INSERT INTO appsheet_cache_rows(table_name, row_key, payload, company_id, branch_id)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT(company_id, branch_id, table_name, row_key) DO UPDATE SET
                payload = excluded.payload,
                company_id = excluded.company_id,
                branch_id = excluded.branch_id
            """,
            (table_name, row_key, Jsonb(row), self.company_id, self.branch_id),
        )

    def _update_table_catalog_count(
        self,
        cursor,
        table_name: str,
        target_table: str,
        row_count: int,
    ) -> None:
        cursor.execute(
            """
            INSERT INTO terminal_table_catalog(
                source_table, target_table, classification, source_row_count
            )
            VALUES (%s, %s, 'support', %s)
            ON CONFLICT(source_table) DO UPDATE SET
                target_table = excluded.target_table,
                source_row_count = excluded.source_row_count,
                materialized_at = now()
            """,
            (table_name, target_table, int(row_count)),
        )

    def _cache_has_table(self, table_name: str) -> bool:
        rows = self._query(
            """
            SELECT 1
            FROM appsheet_cache_meta
            WHERE table_name = %s
              AND company_id = %s
              AND branch_id = %s
              AND COALESCE(status, 'ok') = 'ok'
              AND COALESCE(row_count, 0) > 0
            """,
            (table_name, self.company_id, self.branch_id),
        )
        return bool(rows)

    def _cache_list_rows(
        self,
        table_name: str,
        *,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        query = (
            "SELECT payload FROM appsheet_cache_rows "
            "WHERE table_name = %s AND company_id = %s AND branch_id = %s ORDER BY row_key"
        )
        params: list[Any] = [table_name, self.company_id, self.branch_id]
        skip = max(0, int(offset or 0))
        if limit is not None:
            query += " LIMIT %s"
            params.append(int(limit))
        if skip:
            query += " OFFSET %s"
            params.append(skip)
        return self._payload_rows(self._query(query, tuple(params)))

    def _cache_search_rows(
        self,
        table_name: str,
        search_text: str,
        *,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        query = (
            "SELECT payload FROM appsheet_cache_rows "
            "WHERE table_name = %s AND company_id = %s AND branch_id = %s AND payload::text ILIKE %s ORDER BY row_key"
        )
        params: list[Any] = [table_name, self.company_id, self.branch_id, f"%{search_text}%"]
        if limit is not None:
            query += " LIMIT %s"
            params.append(int(limit))
        return self._payload_rows(self._query(query, tuple(params)))

    def _cache_find_rows_by_row_keys(
        self,
        table_name: str,
        row_keys: list[str],
        *,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        query = (
            "SELECT payload FROM appsheet_cache_rows "
            "WHERE table_name = %s AND company_id = %s AND branch_id = %s AND row_key = ANY(%s) ORDER BY row_key"
        )
        params: list[Any] = [table_name, self.company_id, self.branch_id, row_keys]
        if limit is not None:
            query += " LIMIT %s"
            params.append(int(limit))
        return self._payload_rows(self._query(query, tuple(params)))

    @staticmethod
    def _payload_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        for row in rows:
            payload = row["payload"]
            if isinstance(payload, dict):
                result.append(payload)
        return result

    @staticmethod
    def _now() -> str:
        return datetime.now(UTC).astimezone().isoformat(timespec="seconds")

    @staticmethod
    def _row_key(row: dict[str, Any], index: int, table_name: str = "") -> str:
        return AppSheetCacheRepository._row_key(row, index, table_name)

    @staticmethod
    def _slugify(value: str) -> str:
        normalized = unicodedata.normalize("NFKD", str(value))
        ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
        text = re.sub(r"[^a-zA-Z0-9]+", "_", ascii_text).strip("_").lower()
        if not text:
            text = "campo"
        if text[0].isdigit():
            text = f"c_{text}"
        return text[:55]

    @staticmethod
    def _unique_name(base: str, used: set[str]) -> str:
        name = base
        suffix = 2
        while name in used:
            short = base[: 55 - len(str(suffix)) - 1]
            name = f"{short}_{suffix}"
            suffix += 1
        return name

    @staticmethod
    def _postgres_dsn() -> str:
        return database_dsn()
