"""Cache local SQLite das tabelas do Terminal Expedire (leitura rapida)."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

# Tabelas cuja coluna generica de prioridade (ex.: "Lote") nao e unica por
# linha, exigindo o uso explicito da chave real da tabela na hora de gerar o
# row_key. Sem isso, varios eventos do mesmo lote colidem no cache (o ultimo
# sobrescreve os anteriores) e a exclusao por EventoId nunca encontra a linha
# gravada, pois o row_key usado na insercao nao bate com o usado na remocao.
_TABLE_ROW_KEY_PRIORITY: dict[str, tuple[str, ...]] = {
    "Eventos do Lote": ("EventoId",),
    "Transportes do Lote": ("LoteTransporteId",),
    "Notas Fiscais do Lote": ("LoteNotaFiscalId",),
    "TransporteMotoristas": ("TransporteMotoristaId",),
    "TransporteVeiculos": ("TransporteVeiculoId",),
}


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

    def list_rows(
        self,
        table_name: str,
        *,
        limit: int | None = None,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        sql = (
            "SELECT payload FROM appsheet_cache_rows "
            "WHERE table_name = ? ORDER BY row_key"
        )
        params: list[Any] = [table_name]
        skip = max(0, int(offset or 0))
        if limit is not None:
            sql += " LIMIT ?"
            params.append(int(limit))
            if skip:
                sql += " OFFSET ?"
                params.append(skip)
        elif skip:
            sql += " LIMIT -1 OFFSET ?"
            params.append(skip)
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

    def distinct_values(
        self,
        table_name: str,
        columns: tuple[str, ...],
        *,
        limit: int = 5000,
    ) -> list[str]:
        """Valores distintos a partir do cache local (todas as linhas)."""
        rows = self.list_rows(table_name, limit=None)
        values: list[str] = []
        seen: set[str] = set()
        for row in rows:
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
        """Fallback local: filtra em memoria apos list_rows (SQLite)."""
        rows = self.list_rows(table_name, limit=None)
        needle = str(search_text or "").strip().casefold()
        skip = max(0, int(offset or 0))
        result: list[dict[str, Any]] = []
        matched = 0
        for row in rows:
            if needle:
                blob = " ".join(
                    str(v).casefold() for v in row.values() if v not in (None, "")
                )
                if needle not in blob:
                    continue
            if predicates and not self._row_matches_predicates(row, predicates):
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
    def _row_matches_predicates(
        row: dict[str, Any], predicates: list[dict[str, Any]]
    ) -> bool:
        from datetime import date, datetime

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
                    try:
                        parsed = datetime.strptime(raw[:10], "%d/%m/%Y").date()
                        break
                    except ValueError:
                        continue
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
            self._row_key(key, index, table_name)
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

    def find_rows_by_values(
        self,
        table_name: str,
        columns: tuple[str, ...] | list[str],
        values: Any,
        *,
        limit: int | None = None,
        match: str = "exact",
    ) -> list[dict[str, Any]]:
        """Busca linhas pelas colunas informadas, sem varrer a tabela inteira no Python.

        match='exact'    → igualdade (case-insensitive)
        match='contains' → substring (para listas tipo "TR-1, TR-9")
        """
        source_columns = [str(column).strip() for column in (columns or ()) if str(column).strip()]
        needles = [
            str(value or "").strip()
            for value in (values or [])
            if str(value or "").strip()
        ]
        # Preserve order, drop duplicates.
        needles = list(dict.fromkeys(needles))
        if not source_columns or not needles:
            return []

        mode = str(match or "exact").strip().casefold()
        where_parts: list[str] = []
        parameters: list[Any] = [table_name]
        for column in source_columns:
            json_path = self._json_extract_path(column)
            extracted = f"COALESCE(json_extract(payload, '{json_path}'), '')"
            if mode == "contains":
                for needle in needles:
                    where_parts.append(f"{extracted} LIKE ?")
                    parameters.append(f"%{needle}%")
            else:
                placeholders = ", ".join("?" for _ in needles)
                where_parts.append(f"LOWER({extracted}) IN ({placeholders})")
                parameters.extend(needle.casefold() for needle in needles)

        sql = (
            "SELECT payload FROM appsheet_cache_rows "
            f"WHERE table_name = ? AND ({' OR '.join(where_parts)}) "
            "ORDER BY row_key"
        )
        if limit is not None:
            sql += " LIMIT ?"
            parameters.append(int(limit))
        return self._decode_payload_rows(self.db.query(sql, tuple(parameters)))

    @staticmethod
    def _json_extract_path(column: str) -> str:
        escaped = str(column).replace("\\", "\\\\").replace('"', '\\"')
        return f'$."{escaped}"'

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
                row_key = self._row_key(row, index, table_name)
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
                row_key = self._row_key(row, index, table_name)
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
        missed_keys: list[dict[str, Any]] = []
        with self.db.transaction() as cursor:
            for index, key_row in enumerate(keys):
                row_key = self._row_key(key_row, index, table_name)
                cursor.execute(
                    "DELETE FROM appsheet_cache_rows WHERE table_name = ? AND row_key = ?",
                    (table_name, row_key),
                )
                if not cursor.rowcount:
                    missed_keys.append(key_row)
            self._sync_meta_row_count(cursor, table_name)
        if missed_keys:
            self._delete_rows_by_payload_fallback(table_name, missed_keys)

    def _delete_rows_by_payload_fallback(
        self, table_name: str, missed_keys: list[dict[str, Any]]
    ) -> None:
        # Linhas antigas podem ter sido gravadas com um row_key calculado por
        # outra coluna (ex.: antes de um ajuste na prioridade da chave real da
        # tabela). Localiza pelo conteudo e remove pelo row_key atual.
        candidates = self.list_rows(table_name, limit=None)
        matches = self._filter_payloads_by_keys(candidates, missed_keys)
        if not matches:
            return
        with self.db.transaction() as cursor:
            for match_index, match in enumerate(matches):
                match_key = self._row_key(match, match_index, table_name)
                cursor.execute(
                    "DELETE FROM appsheet_cache_rows WHERE table_name = ? AND row_key = ?",
                    (table_name, match_key),
                )
            self._sync_meta_row_count(cursor, table_name)

    def _sync_meta_row_count(self, cursor, table_name: str) -> None:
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
            (total, self._now(), table_name),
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
    def _row_key(row: dict[str, Any], index: int, table_name: str = "") -> str:
        for column in _TABLE_ROW_KEY_PRIORITY.get(table_name, ()):
            value = row.get(column)
            if value not in (None, ""):
                return f"{column}:{value}"
        for column in (
            "FotoId",
            "NotaFiscalId",
            "AgendamentoEventoId",
            "AgendamentoId",
            "JanelaId",
            "TransporteId",
            "TransporteMotoristaId",
            "TransporteVeiculoId",
            "VeiculoId",
            "ColetaId",
            "LoteTransporteId",
            "LoteNotaFiscalId",
            "LoteId",
            "Lote",
            "AnomaliaId",
            "ImagemAnomaliaId",
            "ReclassificacaoId",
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
            "SaidaId",
            "SapRef",
            "Lote",
            "Transporte",
            "Transportes",
            "TransporteSaida",
            "Lotes",
            "LoteColetado",
            "LoteRef",
        ):
            value = row.get(column)
            if value not in (None, ""):
                return f"{column}:{value}"
        return f"idx:{index}:{hash(json.dumps(row, sort_keys=True, ensure_ascii=False))}"
