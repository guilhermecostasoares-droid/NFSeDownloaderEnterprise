"""Cache local SQLite das tabelas AppSheet (leitura rápida)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any


class AppSheetCacheRepository:
    def __init__(self, database):
        self.db = database

    def has_table(self, table_name: str) -> bool:
        rows = self.db.query(
            "SELECT row_count FROM appsheet_cache_meta WHERE table_name = ?",
            (table_name,),
        )
        return bool(rows and int(rows[0]["row_count"] or 0) > 0)

    def get_meta(self, table_name: str) -> dict[str, Any] | None:
        rows = self.db.query(
            """
            SELECT table_name, synced_at, row_count, status, message
            FROM appsheet_cache_meta
            WHERE table_name = ?
            """,
            (table_name,),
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

    def list_rows(self, table_name: str, *, limit: int | None = None) -> list[dict[str, Any]]:
        sql = (
            "SELECT payload FROM appsheet_cache_rows "
            "WHERE table_name = ? ORDER BY row_key"
        )
        params: list[Any] = [table_name]
        if limit is not None:
            sql += " LIMIT ?"
            params.append(int(limit))
        rows = self.db.query(sql, tuple(params))
        result: list[dict[str, Any]] = []
        for row in rows:
            try:
                payload = json.loads(row["payload"])
            except json.JSONDecodeError:
                continue
            if isinstance(payload, dict):
                result.append(payload)
        return result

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
        sql = (
            "SELECT payload FROM appsheet_cache_rows "
            "WHERE table_name = ? AND payload LIKE ? ORDER BY row_key"
        )
        params: list[Any] = [table_name, f"%{needle}%"]
        if limit is not None:
            sql += " LIMIT ?"
            params.append(int(limit))
        return self._decode_payload_rows(self.db.query(sql, tuple(params)))

    def find_rows_by_keys(
        self,
        table_name: str,
        keys: list[dict[str, Any]],
        *,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        row_keys = [
            self._row_key(key, index)
            for index, key in enumerate(keys)
            if isinstance(key, dict) and key
        ]
        if not row_keys:
            return []

        placeholders = ", ".join("?" for _ in row_keys)
        sql = (
            "SELECT payload FROM appsheet_cache_rows "
            f"WHERE table_name = ? AND row_key IN ({placeholders}) "
            "ORDER BY row_key"
        )
        parameters: list[Any] = [table_name, *row_keys]
        if limit is not None:
            sql += " LIMIT ?"
            parameters.append(int(limit))

        rows = self.db.query(sql, tuple(parameters))
        found = self._decode_payload_rows(rows)
        if found:
            return found

        # Compatibilidade: registros antigos podem ter sido gravados com uma
        # chave fisica diferente da chave de busca recebida.
        candidates = self.list_rows(table_name, limit=None)
        filtered = self._filter_payloads_by_keys(candidates, keys)
        return filtered[: int(limit)] if limit is not None else filtered

    def replace_table(self, table_name: str, rows: list[dict[str, Any]]) -> dict[str, Any]:
        synced_at = self._now()
        with self.db.transaction() as cursor:
            cursor.execute(
                "DELETE FROM appsheet_cache_rows WHERE table_name = ?",
                (table_name,),
            )
            batch = []
            seen_keys: dict[str, int] = {}
            for index, row in enumerate(rows):
                row_key = self._row_key(row, index)
                repeat = seen_keys.get(row_key, 0)
                seen_keys[row_key] = repeat + 1
                if repeat:
                    row_key = f"{row_key}#{repeat + 1}"
                batch.append((table_name, row_key, json.dumps(row, ensure_ascii=False)))
            if batch:
                cursor.executemany(
                    """
                    INSERT INTO appsheet_cache_rows(table_name, row_key, payload)
                    VALUES (?, ?, ?)
                    """,
                    batch,
                )
            cursor.execute(
                """
                INSERT INTO appsheet_cache_meta(table_name, synced_at, row_count, status, message)
                VALUES (?, ?, ?, 'ok', '')
                ON CONFLICT(table_name) DO UPDATE SET
                    synced_at = excluded.synced_at,
                    row_count = excluded.row_count,
                    status = excluded.status,
                    message = excluded.message
                """,
                (table_name, synced_at, len(rows)),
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
        with self.db.transaction() as cursor:
            for index, row in enumerate(rows):
                row_key = self._row_key(row, index)
                cursor.execute(
                    """
                    INSERT INTO appsheet_cache_rows(table_name, row_key, payload)
                    VALUES (?, ?, ?)
                    ON CONFLICT(table_name, row_key) DO UPDATE SET
                        payload = excluded.payload
                    """,
                    (table_name, row_key, json.dumps(row, ensure_ascii=False)),
                )
            count_row = cursor.execute(
                "SELECT COUNT(*) AS total FROM appsheet_cache_rows WHERE table_name = ?",
                (table_name,),
            ).fetchone()
            total = int(count_row[0] if count_row else 0)
            synced_at = self._now()
            cursor.execute(
                """
                INSERT INTO appsheet_cache_meta(table_name, synced_at, row_count, status, message)
                VALUES (?, ?, ?, 'ok', '')
                ON CONFLICT(table_name) DO UPDATE SET
                    synced_at = excluded.synced_at,
                    row_count = excluded.row_count,
                    status = 'ok'
                """,
                (table_name, synced_at, total),
            )

    def delete_rows(self, table_name: str, keys: list[dict[str, Any]]) -> None:
        if not keys:
            return
        with self.db.transaction() as cursor:
            for index, key_row in enumerate(keys):
                row_key = self._row_key(key_row, index)
                cursor.execute(
                    "DELETE FROM appsheet_cache_rows WHERE table_name = ? AND row_key = ?",
                    (table_name, row_key),
                )
                # also try matching by scanning if key shape differs
            count_row = cursor.execute(
                "SELECT COUNT(*) AS total FROM appsheet_cache_rows WHERE table_name = ?",
                (table_name,),
            ).fetchone()
            total = int(count_row[0] if count_row else 0)
            cursor.execute(
                """
                UPDATE appsheet_cache_meta
                SET row_count = ?, synced_at = ?
                WHERE table_name = ?
                """,
                (
                    total,
                    self._now(),
                    table_name,
                ),
            )

    def mark_error(self, table_name: str, message: str) -> None:
        self.db.execute(
            """
            INSERT INTO appsheet_cache_meta(table_name, synced_at, row_count, status, message)
            VALUES (?, ?, 0, 'error', ?)
            ON CONFLICT(table_name) DO UPDATE SET
                status = 'error',
                message = excluded.message
            """,
            (
                table_name,
                self._now(),
                message[:500],
            ),
        )

    @staticmethod
    def _now() -> str:
        return datetime.now(UTC).astimezone().isoformat(timespec="seconds")

    @staticmethod
    def _decode_payload_rows(rows) -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = []
        for row in rows:
            try:
                payload = json.loads(row["payload"])
            except json.JSONDecodeError:
                continue
            if isinstance(payload, dict):
                result.append(payload)
        return result

    @classmethod
    def _filter_payloads_by_keys(
        cls,
        rows: list[dict[str, Any]],
        keys: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        normalized_keys = [
            {
                str(column): cls._normalize(value)
                for column, value in key.items()
                if value not in (None, "")
            }
            for key in keys
        ]
        result: list[dict[str, Any]] = []
        for row in rows:
            if any(
                key and all(cls._normalize(row.get(column)) == value for column, value in key.items())
                for key in normalized_keys
            ):
                result.append(row)
        return result

    @staticmethod
    def _normalize(value: Any) -> str:
        return str(value or "").strip().casefold()

    @staticmethod
    def _row_key(row: dict[str, Any], index: int) -> str:
        for column in (
            "FotoId",
            "NotaFiscalId",
            "VeiculoId",
            "ColetaId",
            "ManutencaoId",
            "HomologacaoId",
            "InspecaoId",
            "ChecklistId",
            "PecaId",
            "OperadorId",
            "DocumentoId",
            "MovimentacaoId",
            "EquipamentoId",
            "_Id",
            "Row Id",
            "Row ID",
            "Key",
            "Chave",
            "ChaveRecepcao",
            "ChaveSaida",
            "EventoId",
            "TransporteId",
            "SaidaId",
            "SapRef",
            "Lote",
            "Transporte",
            "TransporteSaida",
            "Lotes",
            "LoteColetado",
            "LoteRef",
        ):
            value = row.get(column)
            if value not in (None, ""):
                return f"{column}:{value}"
        return f"idx:{index}:{hash(json.dumps(row, sort_keys=True, ensure_ascii=False))}"
