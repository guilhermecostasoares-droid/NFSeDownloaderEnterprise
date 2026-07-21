"""Operações de alto nível do módulo Terminal sobre SQLite local."""

import re
import secrets
import uuid
from typing import Any

from app.repositories.appsheet_cache_repository import AppSheetCacheRepository
from app.services.appsheet.appsheet_client import AppSheetError
from app.services.appsheet.appsheet_manifest import AppSheetManifest, TableDefinition, get_manifest
from app.services.appsheet.canonical_operations import (
    OPERADORES_ATIVOS_TABLE,
    build_operadores_ativos_rows,
)
from app.services.appsheet.checklist_normalizado import (
    CHECKLIST_NORMALIZADO_TABLE,
    build_checklist_normalizado_rows,
)
from app.services.appsheet.checklists_operacionais import OPERATIONAL_CHECKLIST_TABLES
from app.services.appsheet.coleta_saida_enxuta import (
    COLETA_SAIDA_ENXUTA_TABLE,
    build_coleta_saida_enxuta_rows,
)
from app.services.appsheet.devolucoes_sigot import (
    DEVOLUCOES_SIGOT_TABLE,
    build_devolucoes_sigot_rows,
)
from app.services.appsheet.estoque_atual import (
    ESTOQUE_ATUAL_TABLE,
    build_estoque_atual_rows,
)
from app.services.appsheet.eventos_lote import (
    EVENTOS_LOTE_TABLE,
    build_eventos_lote_rows,
)
from app.services.appsheet.homologacao_sigot import (
    HOMOLOGACAO_SIGOT_TABLE,
    build_homologacao_sigot_rows,
)
from app.services.appsheet.requisitos_amb2026_sigot import (
    REQUISITOS_AMB2026_SIGOT_TABLE,
    build_requisitos_amb2026_sigot_rows,
)
from app.services.appsheet.schedule_service import parse_appsheet_datetime
from app.services.appsheet.table_views import (
    TableReference,
    filter_columns_for,
    is_id_column,
    references_for,
)
from app.services.appsheet.transportes_sigot import (
    TRANSPORTES_SIGOT_TABLE,
    build_transportes_sigot_rows,
)
from app.services.equipment_governance_service import EQUIPMENT_TABLE_HEADERS

DEFAULT_SYNC_LIMIT = 1200
# Tabelas de agenda: manter mais linhas recentes sem carregar volumes desnecessarios.
SCHEDULE_SYNC_LIMIT = 2500
RELATED_SYNC_LIMIT = 1500
HISTORICAL_SYNC_LIMIT = 900
CANONICAL_SYNC_LIMIT = 6000
VIRTUAL_TABLES = {
    ESTOQUE_ATUAL_TABLE,
    EVENTOS_LOTE_TABLE,
    TRANSPORTES_SIGOT_TABLE,
    COLETA_SAIDA_ENXUTA_TABLE,
    CHECKLIST_NORMALIZADO_TABLE,
    DEVOLUCOES_SIGOT_TABLE,
    HOMOLOGACAO_SIGOT_TABLE,
    REQUISITOS_AMB2026_SIGOT_TABLE,
    OPERADORES_ATIVOS_TABLE,
}

SYNC_CLEANUP_BLOCKED_PREFIXES = ("Pagina", "Página")
SYNC_CLEANUP_BLOCKED_KEYWORDS = ("backup",)
SYNC_CLEANUP_BLOCKED_TABLES = {
    "Relatórios",
    "Relatórios 2",
    "Relatorios",
    "Relatorios 2",
    "RelatorioTW",
}

# Tabelas filhas necessárias para listas Related no detalhe (sync sob demanda, leve)
RELATED_CHILD_TABLES: dict[str, tuple[str, ...]] = {
    "Transportes": (
        "Notas Fiscais Transporte", "Coletas", "Base de Lotes",
        "Entrada de lotes", "Fotos Transporte",
        "Registros Fotográficos Carregamentos",
        "Clientes", "Transportadores", "Users", OPERADORES_ATIVOS_TABLE,
    ),
    "Agendamentos": (
        "Entradas",
        "Entrada de lotes",
        "Coleta Saída",
        "CheckList Carregamento",
        "CheckList Carga",
        "Registros Fotográficos Carregamentos",
    ),
    "Descarga": (
        "Entradas",
        "Entrada de lotes",
        "Base de Lotes",
        "CheckList descarga",
        "XML Notas Fiscais",
    ),
    "Entrada de lotes": ("Entradas",),
    "Entradas": ("Entrada de lotes",),
}

# Colunas alternativas na tabela filha para o mesmo vínculo AppSheet
ALTERNATE_TARGET_COLUMNS: dict[tuple[str, str], tuple[str, ...]] = {
    # Descarga → Entradas: SOMENTE Transporte de Entrada == Descarga._Id
    ("Entradas", "Transporte de Entrada"): ("Transporte de Entrada",),
    # Carregamento → Entradas direto fica desativado; usamos deref via lotes
    ("Entradas", "Carregamento"): ("Carregamento",),
    ("Base de Lotes", "Transporte"): ("Transporte", "Descarga", "Carregamento"),
    ("Base de Lotes", "Descarga"): ("Descarga", "Transporte", "Carregamento"),
    ("Entrada de lotes", "TransporteEntrada"): ("TransporteEntrada", "Transporte"),
    ("Entrada de lotes", "Carregamento"): ("Carregamento", "Transporte"),
    ("Entrada de lotes", "Chave"): ("Chave", "ChaveRecepcao"),
    ("Entrada de lotes", "Lotes"): ("Lotes", "LoteColetado"),
    ("Romaneio", "Transporte"): ("Transporte",),
    ("CheckList descarga", "Transporte"): ("Transporte",),
    ("CheckList Carregamento", "Transporte"): ("Transporte",),
    ("CheckList Carga", "Transporte"): ("Transporte",),
    ("Registros Fotográficos Carregamentos", "Carregamento"): ("Carregamento", "Transporte"),
    ("Coleta Sa\u00edda", "Entrada de Lote"): ("Entrada de Lote", "LoteRef", "Lotes"),
    ("Coleta Sa\u00edda", "Transporte"): ("Transporte", "TransporteSaida", "Transporte de Entrada"),
    ("Coleta Sa\u00edda", "Transporte de Entrada"): (
        "Transporte de Entrada",
        "TransporteEntrada",
        "Transporte",
    ),
    ("XML Notas Fiscais", "Transporte"): ("Transporte",),
}


class TerminalService:
    DEFAULT_LIMIT = 500

    def __init__(
        self,
        client: Any,
        manifest: AppSheetManifest | None = None,
        cache: AppSheetCacheRepository | None = None,
        equipment_service: Any | None = None,
        audit_service: Any | None = None,
        event_bus: Any | None = None,
    ):
        self.client = client
        self.manifest = manifest or get_manifest()
        self.cache = cache
        self.equipment_service = equipment_service
        self.audit_service = audit_service
        self.event_bus = event_bus
        self._reference_lookup_cache: dict[tuple[str, str], dict[str, str]] = {}
        self._clientes_by_cnpj_cache: dict[str, str] | None = None

    def list_domains(self) -> list[tuple[str, str]]:
        return self.manifest.list_domains()

    def tables_for_domain(self, domain_id: str) -> list[TableDefinition]:
        return self.manifest.tables_for_domain(domain_id)

    def get_table(self, table_name: str) -> TableDefinition | None:
        return self.manifest.get_table(table_name)

    def references_for(self, table_name: str) -> tuple[TableReference, ...]:
        return references_for(table_name)

    def filter_columns_for(self, table_name: str) -> list[str]:
        table = self._require_table(table_name)
        return filter_columns_for(table_name, [column.name for column in table.columns])

    def cache_meta(self, table_name: str) -> dict[str, Any] | None:
        if self.cache is None:
            return None
        return self.cache.get_meta(table_name)

    def enrich_record(self, table_name: str, record: dict[str, Any]) -> dict[str, Any]:
        rows = self._enrich_display_rows(table_name, [dict(record)])
        return rows[0] if rows else dict(record)

    def has_local_data(self, table_name: str) -> bool:
        return bool(self.cache and self.cache.has_table(table_name))

    def fetch_rows(
        self,
        table_name: str,
        *,
        limit: int | None = None,
        search_text: str = "",
        column_filters: dict[str, str] | None = None,
        force_remote: bool = False,
    ) -> list[dict[str, Any]]:
        table = self._require_table(table_name)
        if table.name in VIRTUAL_TABLES:
            if (
                not force_remote
                and search_text.strip()
                and self.cache is not None
                and self.cache.has_table(table.name)
            ):
                rows = self.cache.search_rows(table.name, search_text.strip(), limit=limit)
            else:
                rows = self._load_virtual_rows(
                    table.name,
                    force_rebuild=force_remote,
                    limit=limit,
                )
            if column_filters:
                rows = self._apply_column_filters(rows, column_filters)
            if search_text.strip() and not (
                self.cache is not None
                and self.cache.has_table(table.name)
                and not force_remote
            ):
                rows = self._filter_rows(rows, search_text.strip().lower())
            if limit is not None:
                rows = rows[: int(limit)]
            return rows
        rows = self._load_rows(
            table.name,
            limit=limit,
            force_remote=force_remote,
            search_text=search_text,
        )
        rows = self._enrich_display_rows(table.name, rows)
        if column_filters:
            rows = self._apply_column_filters(rows, column_filters)
        if search_text.strip() and not (
            self.cache is not None
            and self.cache.has_table(table.name)
            and not force_remote
        ):
            rows = self._filter_rows(rows, search_text.strip().lower())
        if limit is not None:
            rows = rows[: int(limit)]
        if table.name == "Descarga":
            from app.services.appsheet.virtual_columns import enrich_descarga_rows

            rows = enrich_descarga_rows(
                rows,
                row_provider=lambda name: self._load_rows(name, limit=None, force_remote=False),
            )
        return rows

    def sync_table(self, table_name: str, *, limit: int | None = None) -> dict[str, Any]:
        table = self._require_table(table_name)
        if self.cache is None:
            raise AppSheetError("Cache local do Terminal não está disponível.")
        if table.name in VIRTUAL_TABLES:
            rows = self._build_virtual_rows(table.name)
            meta = self.cache.replace_table(table.name, rows)
            self._clear_lookup_caches()
            return meta
        if self._is_equipment_table(table.name):
            rows = self._fetch_equipment_rows(table.name)
            meta = self.cache.replace_table(table.name, rows)
            self._clear_lookup_caches()
            return meta
        if self._is_operational_checklist_table(table.name):
            rows = self.cache.list_rows(table.name, limit=None) if self.cache.has_table(table.name) else []
            meta = self.cache.replace_table(table.name, rows)
            self._clear_lookup_caches()
            return meta
        sync_limit = limit if limit is not None else self._default_limit_for(table.name)
        selector = self._build_selector(table.name, limit=sync_limit)
        try:
            rows = self.client.find(table.name, selector=selector)
            rows = self._select_newest_rows(rows, sync_limit)
            meta = self.cache.replace_table(table.name, rows)
            self._clear_lookup_caches()
            return meta
        except Exception as exc:
            self.cache.mark_error(table.name, str(exc))
            raise

    def sync_tables(self, table_names: list[str], *, limit: int | None = None) -> list[dict[str, Any]]:
        """Atualiza tabelas em sequência de forma estavel."""
        names = self._ordered_sync_names(table_names)
        if not names:
            return []
        if self._supports_batch_find():
            return self._sync_tables_batched(names, limit=limit)
        results: list[dict[str, Any]] = []
        errors: list[Exception] = []
        for name in names:
            try:
                table_limit = limit
                if table_limit is None:
                    table_limit = self._default_limit_for(name)
                results.append(self.sync_table(name, limit=table_limit))
            except Exception as exc:
                errors.append(exc)
        if errors and not results:
            raise errors[0]
        return results

    def _sync_tables_batched(
        self,
        names: list[str],
        *,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        results: list[dict[str, Any]] = []
        errors: list[Exception] = []
        batchable = [
            name
            for name in names
            if name not in VIRTUAL_TABLES and not self._is_equipment_table(name)
        ]
        standalone = [
            name
            for name in names
            if name in VIRTUAL_TABLES or self._is_equipment_table(name)
        ]

        if batchable:
            try:
                table_limits = {
                    name: limit if limit is not None else self._default_limit_for(name)
                    for name in batchable
                }
                grouped_rows = self.client.find_many(batchable, limits=table_limits)
                for name in batchable:
                    table_limit = table_limits[name]
                    rows = self._select_newest_rows(grouped_rows.get(name, []), table_limit)
                    results.append(self.cache.replace_table(name, rows))
                self._clear_lookup_caches()
            except Exception as exc:
                errors.append(exc)
                for name in batchable:
                    try:
                        table_limit = limit if limit is not None else self._default_limit_for(name)
                        results.append(self.sync_table(name, limit=table_limit))
                    except Exception as item_exc:
                        errors.append(item_exc)

        for name in standalone:
            try:
                table_limit = limit if limit is not None else self._default_limit_for(name)
                results.append(self.sync_table(name, limit=table_limit))
            except Exception as exc:
                errors.append(exc)

        if errors and not results:
            raise errors[0]
        return results

    def _supports_batch_find(self) -> bool:
        return callable(getattr(type(self.client), "find_many", None))

    @staticmethod
    def _default_limit_for(table_name: str) -> int:
        if table_name in {
            "Transportes", "Coletas", "Veiculos", "Notas Fiscais Transporte",
            "Fotos Transporte",
        }:
            return CANONICAL_SYNC_LIMIT
        if table_name in {"Agendamentos", "Descarga", "Programações"}:
            return SCHEDULE_SYNC_LIMIT
        if table_name in {
            "Entrada de lotes",
            "Entradas",
            "Motoristas",
            "Base de Lotes",
            "Clientes",
            "Localização",
            "CheckList descarga",
            "CheckList Carregamento",
            "CheckList Carga",
            "Registros Fotográficos Carregamentos",
            "XML Notas Fiscais",
        }:
            return RELATED_SYNC_LIMIT
        if table_name in {"Coleta Saída", "Rastro Localizações", "Avarias", "Imagens"}:
            return HISTORICAL_SYNC_LIMIT
        return DEFAULT_SYNC_LIMIT

    @staticmethod
    def _ordered_sync_names(table_names: list[str]) -> list[str]:
        seen: set[str] = set()
        real: list[str] = []
        virtual: list[str] = []
        for name in table_names:
            if not name or name in seen:
                continue
            if TerminalService._is_cleanup_blocked_table(name):
                continue
            seen.add(name)
            if name in VIRTUAL_TABLES:
                virtual.append(name)
            else:
                real.append(name)
        return real + virtual

    @staticmethod
    def _is_cleanup_blocked_table(table_name: str) -> bool:
        if table_name in SYNC_CLEANUP_BLOCKED_TABLES:
            return True
        if table_name.startswith(SYNC_CLEANUP_BLOCKED_PREFIXES):
            return True
        return any(keyword in table_name.lower() for keyword in SYNC_CLEANUP_BLOCKED_KEYWORDS)

    @staticmethod
    def _select_newest_rows(rows: list[dict[str, Any]], limit: int | None) -> list[dict[str, Any]]:
        """Mantem as N linhas mais recentes quando existe _RowNumber legado.

        Preserva a semantica dos seletores antigos sem depender de backend remoto.
        """
        if not limit or len(rows) <= int(limit):
            return rows

        def row_number(row: dict[str, Any]) -> int:
            raw = row.get("_RowNumber")
            try:
                return int(raw)
            except (TypeError, ValueError):
                return 0

        newest = sorted(rows, key=row_number, reverse=True)[: int(limit)]
        # Mantém ordem crescente de linha para estabilidade visual
        newest.sort(key=row_number)
        return newest

    def ensure_related_tables(self, table_name: str) -> list[dict[str, Any]]:
        """Sincroniza só tabelas filhas ausentes (limites baixos, em sequência)."""
        targets = RELATED_CHILD_TABLES.get(table_name, ())
        missing = [
            name
            for name in targets
            if self.manifest.get_table(name) is not None
            and (self.cache is None or not self.cache.has_table(name))
        ]
        if not missing:
            return []
        return self.sync_tables(missing)

    def find_related(
        self,
        reference: TableReference,
        source_record: dict[str, Any],
        *,
        limit: int = 1000,
        ensure_cache: bool = False,
    ) -> list[dict[str, Any]]:
        """Resolve listas Related / REF_ROWS e Refs diretos (somente cache local)."""
        del ensure_cache

        if reference.reverse and reference.target_table == "Fotos Transporte":
            return self._find_transport_photos(source_record, limit=limit)

        if reference.reverse and reference.target_table == "Notas Fiscais Transporte":
            return self._find_transport_invoices(source_record, limit=limit)

        # Carregamento → NFs: dereflist NFEVigente dos lotes → Entradas
        if (
            reference.reverse
            and reference.target_table == "Entradas"
            and reference.target_column == "Carregamento"
        ):
            return self._find_entradas_via_lotes_nfevigente(source_record, limit=limit)

        # Descarga → NFs: Entradas.Transporte de Entrada == Descarga._Id
        if (
            reference.reverse
            and reference.target_table == "Entradas"
            and reference.target_column == "Transporte de Entrada"
        ):
            return self._find_entradas_by_transporte_entrada(source_record, limit=limit)

        needles = {
            self._normalize_key(value)
            for value in self._split_ref_values(source_record.get(reference.source_column))
            if self._normalize_key(value)
        }
        # Sempre considera chaves humanas do transporte (AppSheet usa _Id e Transporte)
        for column in (
            "_Id",
            "Row Id",
            "Row ID",
            "Chave",
            "ChaveRecepcao",
            "ChaveSaida",
            "Key",
            "SapRef",
            "Transporte",
            "TransporteEntrada",
            "TransporteSaida",
            "Lotes",
            "LoteColetado",
            "LoteRef",
            "NF",
            "NFEVigente",
            "TransporteId",
            "NumeroTransporte",
            "IdLegado",
        ):
            for value in self._split_ref_values(source_record.get(column)):
                normalized = self._normalize_key(value)
                if normalized:
                    needles.add(normalized)

        related_raw = None
        if reference.related_list_column:
            related_raw = source_record.get(reference.related_list_column)
            if related_raw in (None, "") and reference.related_list_column == "Related Lotes":
                related_raw = (
                    source_record.get("Related Entrada de lotes")
                    or source_record.get("Lotes")
                )
            if related_raw in (None, "") and reference.related_list_column == "Related Romaneios":
                related_raw = source_record.get("Related Romaneios")

        list_keys = [
            self._normalize_key(value)
            for value in self._split_ref_values(related_raw)
            if self._normalize_key(value)
        ]
        list_key_set = set(list_keys)

        try:
            rows = self._load_rows(reference.target_table, limit=None, force_remote=False)
        except Exception:
            rows = []

        key_columns = reference.target_key_columns or (
            "_Id",
            "Row Id",
            "Row ID",
            "Chave",
            "ChaveRecepcao",
            "ChaveSaida",
            "Key",
            "SapRef",
            "Lotes",
            "Lote",
            "LoteColetado",
            "LoteRef",
            "Transporte",
            "TransporteEntrada",
            "TransporteSaida",
            "NF",
        )
        target_columns = ALTERNATE_TARGET_COLUMNS.get(
            (reference.target_table, reference.target_column),
            (reference.target_column,),
        )
        matched: list[dict[str, Any]] = []
        seen: set[str] = set()

        for row in rows:
            hit = False
            target_values: set[str] = set()
            for column in target_columns:
                for item in self._split_ref_values(row.get(column)):
                    normalized = self._normalize_key(item)
                    if normalized:
                        target_values.add(normalized)
            if needles and (needles & target_values):
                hit = True
            elif list_key_set:
                for column in key_columns:
                    key_value = self._normalize_key(row.get(column))
                    if key_value and key_value in list_key_set:
                        hit = True
                        break
            elif needles:
                for column in target_columns:
                    target_raw = row.get(column)
                    if target_raw in (None, ""):
                        continue
                    normalized_raw = self._normalize_key(target_raw)
                    if any(value in normalized_raw for value in needles):
                        hit = True
                        break

            if not hit:
                continue

            row_id = self._normalize_key(
                row.get("_Id")
                or row.get("Row Id")
                or row.get("Row ID")
                or row.get("Chave")
                or row.get("ChaveRecepcao")
                or row.get("ChaveSaida")
                or row.get("Key")
                or row.get("SapRef")
                or row.get("Lotes")
                or row.get("Lote")
                or row.get("LoteColetado")
                or row.get("LoteRef")
                or id(row)
            )
            if row_id in seen:
                continue
            seen.add(row_id)
            matched.append(row)
            if len(matched) >= limit:
                break

        return self._enrich_display_rows(reference.target_table, matched)

    def _find_transport_photos(
        self, source_record: dict[str, Any], *, limit: int
    ) -> list[dict[str, Any]]:
        needles = set()
        for column in (
            "TransporteId", "NumeroTransporte", "IdLegado", "_Id", "Transporte"
        ):
            for value in self._split_ref_values(source_record.get(column)):
                normalized = self._normalize_key(value)
                if normalized:
                    needles.add(normalized)
        result = []
        seen = set()
        sources = (
            ("Fotos Transporte", "TransporteId"),
            ("Registros Fotográficos Carregamentos", "Carregamento"),
        )
        for table_name, transport_column in sources:
            try:
                rows = self._load_rows(table_name, limit=None, force_remote=False)
            except Exception:
                continue
            for row in rows:
                values = {
                    self._normalize_key(value)
                    for value in self._split_ref_values(
                        row.get(transport_column) or row.get("Transporte")
                    )
                    if self._normalize_key(value)
                }
                if not needles.intersection(values):
                    continue
                photo_id = str(
                    row.get("FotoId") or row.get("Row Id") or row.get("_Id") or id(row)
                )
                dedupe_key = f"{table_name}:{photo_id}"
                if dedupe_key in seen:
                    continue
                seen.add(dedupe_key)
                normalized_row = dict(row)
                normalized_row.setdefault("FotoId", photo_id)
                normalized_row.setdefault("TransporteId", row.get(transport_column, ""))
                normalized_row["__source_table"] = table_name
                result.append(normalized_row)
                if len(result) >= limit:
                    return self._enrich_display_rows("Fotos Transporte", result)
        return self._enrich_display_rows("Fotos Transporte", result)

    def _find_transport_invoices(
        self, source_record: dict[str, Any], *, limit: int
    ) -> list[dict[str, Any]]:
        """Une notas canônicas e notas legadas referenciadas pelos lotes."""
        needles = {
            self._normalize_key(source_record.get(column))
            for column in ("TransporteId", "IdLegado", "NumeroTransporte", "_Id")
            if self._normalize_key(source_record.get(column))
        }
        result: list[dict[str, Any]] = []
        seen: set[str] = set()
        try:
            canonical = self._load_rows(
                "Notas Fiscais Transporte", limit=None, force_remote=False
            )
        except Exception:
            canonical = []
        for row in canonical:
            values = {
                self._normalize_key(row.get(column))
                for column in ("TransporteId", "Transporte")
                if self._normalize_key(row.get(column))
            }
            if not needles.intersection(values):
                continue
            identity = self._normalize_key(
                row.get("NotaFiscalId") or row.get("ChaveAcesso") or row.get("Numero")
            )
            seen.add(identity)
            result.append(dict(row))

        invoice_refs: set[str] = set()
        try:
            lots = self._load_rows("Entrada de lotes", limit=None, force_remote=False)
        except Exception:
            lots = []
        for row in lots:
            transport_values = {
                self._normalize_key(row.get(column))
                for column in ("Carregamento", "TransporteEntrada", "TransporteId")
                if self._normalize_key(row.get(column))
            }
            if not needles.intersection(transport_values):
                continue
            for column in ("NFEVigente", "NFE", "NF", "SapRef"):
                for value in self._split_ref_values(row.get(column)):
                    normalized = self._normalize_key(value)
                    if normalized:
                        invoice_refs.add(normalized)
        if invoice_refs:
            try:
                legacy = self._load_rows("Entradas", limit=None, force_remote=False)
            except Exception:
                legacy = []
            for row in legacy:
                identities = {
                    self._normalize_key(row.get(column))
                    for column in ("Row Id", "_Id", "Chave", "ChaveAcesso", "NF")
                    if self._normalize_key(row.get(column))
                }
                if not invoice_refs.intersection(identities):
                    continue
                identity = self._normalize_key(
                    row.get("ChaveAcesso") or row.get("Chave") or row.get("NF")
                )
                if identity in seen:
                    continue
                seen.add(identity)
                result.append(
                    {
                        "NotaFiscalId": row.get("Row Id") or row.get("_Id") or identity,
                        "TransporteId": source_record.get("TransporteId") or "",
                        "Numero": row.get("NF") or row.get("Numero") or "",
                        "Serie": row.get("Serie") or "",
                        "ChaveAcesso": row.get("ChaveAcesso") or row.get("Chave") or "",
                        "DataEmissao": row.get("Data Emissão") or row.get("DataEmissao") or "",
                        "EmitenteNome": row.get("Emitente") or row.get("Nome Emitente") or "",
                        "DestinatarioNome": row.get("Nome Cliente") or row.get("Destinatario") or "",
                        "ValorTotal": row.get("Valor Total") or row.get("ValorTotal") or "",
                        "PesoBruto": row.get("Peso Nf-e") or row.get("PesoBruto") or "",
                        "Volumes": row.get("Volumes") or "",
                        "Status": row.get("Status NF") or row.get("Status") or "",
                        "__source_table": "Entradas",
                    }
                )
                if len(result) >= limit:
                    break
        return self._enrich_display_rows("Notas Fiscais Transporte", result[:limit])

    def sync_transport_detail(self, source_record: dict[str, Any]) -> list[dict[str, Any]]:
        """Atualiza somente as tabelas necessárias ao transporte aberto."""
        results: list[dict[str, Any]] = []
        identity_values = []
        for column in ("TransporteId", "IdLegado", "_Id"):
            value = source_record.get(column)
            if value not in (None, "") and value not in identity_values:
                identity_values.append(value)
        number_value = source_record.get("NumeroTransporte")
        is_loading = (
            str(source_record.get("TipoOperacao") or "").strip().casefold()
            == "carregamento"
        )
        detail_columns = {
            "Transportes": ("TransporteId",),
            "Base de Lotes": (
                ("Carregamento",)
                if is_loading
                else ("Transporte", "TransporteId", "Descarga")
            ),
            "Entrada de lotes": (
                ("Carregamento",)
                if is_loading
                else ("TransporteEntrada", "TransporteId")
            ),
            "Coletas": ("TransporteId",),
            "Notas Fiscais Transporte": ("TransporteId",),
            "Fotos Transporte": ("TransporteId",),
            "Registros Fotográficos Carregamentos": ("Carregamento",),
        }
        found_rows: dict[str, list[dict[str, Any]]] = {}
        for table_name, columns in detail_columns.items():
            if self.manifest.get_table(table_name) is None:
                continue
            table_values = list(identity_values)
            if not table_values or (table_name == "Base de Lotes" and not is_loading):
                if number_value not in (None, "") and number_value not in table_values:
                    table_values.append(number_value)
            keys = [{column: value} for column in columns for value in table_values]
            if not keys:
                continue
            try:
                rows = self.client.find(table_name, keys=keys)
                found_rows[table_name] = rows
                if self.cache is not None:
                    self.cache.upsert_rows(table_name, rows)
                results.append(
                    {
                        "table_name": table_name,
                        "row_count": len(rows),
                        "status": "ok",
                        "message": "",
                    }
                )
            except Exception as exc:
                if self.cache is not None:
                    self.cache.mark_error(table_name, str(exc))
        legacy_invoice_values: list[Any] = []
        for lot in found_rows.get("Entrada de lotes", []):
            for column in ("NFEVigente", "NFE", "NF", "SapRef"):
                for value in self._split_ref_values(lot.get(column)):
                    if value not in (None, "") and value not in legacy_invoice_values:
                        legacy_invoice_values.append(value)
        if legacy_invoice_values and self.manifest.get_table("Entradas") is not None:
            keys = [
                {column: value}
                for column in ("Row Id", "NF")
                for value in legacy_invoice_values
            ]
            try:
                rows = self.client.find("Entradas", keys=keys)
                if self.cache is not None:
                    self.cache.upsert_rows("Entradas", rows)
                results.append(
                    {
                        "table_name": "Entradas",
                        "row_count": len(rows),
                        "status": "ok",
                        "message": "",
                    }
                )
            except Exception as exc:
                if self.cache is not None:
                    self.cache.mark_error("Entradas", str(exc))
        for lookup in ("Clientes", "Transportadores", "Users", OPERADORES_ATIVOS_TABLE):
            if self.cache is None or not self.cache.has_table(lookup):
                try:
                    results.append(self.sync_table(lookup))
                except Exception:
                    continue
        return results

    def find_transport(self, source_record: dict[str, Any]) -> dict[str, Any]:
        """Localiza no cache a versão mais recente do transporte aberto."""
        identity_needles = {
            self._normalize_key(source_record.get(column))
            for column in ("TransporteId", "IdLegado", "_Id")
            if self._normalize_key(source_record.get(column))
        }
        number_needle = self._normalize_key(source_record.get("NumeroTransporte"))
        try:
            rows = self._load_rows("Transportes", limit=None, force_remote=False)
        except Exception:
            rows = []
        for row in rows:
            identities = {
                self._normalize_key(row.get(column))
                for column in ("TransporteId", "IdLegado", "_Id")
                if self._normalize_key(row.get(column))
            }
            identity_match = bool(identity_needles.intersection(identities))
            number_match = (
                not identity_needles
                and bool(number_needle)
                and number_needle == self._normalize_key(row.get("NumeroTransporte"))
            )
            if identity_match or number_match:
                return self.enrich_record("Transportes", self._normalize_transport_row(row))
        return self.enrich_record(
            "Transportes", self._normalize_transport_row(source_record)
        )

    def _find_entradas_via_lotes_nfevigente(
        self,
        source_record: dict[str, Any],
        *,
        limit: int,
    ) -> list[dict[str, Any]]:
        """NFs do carregamento = Entradas apontadas por NFEVigente dos lotes."""
        lotes_ref = TableReference(
            source_column="_Id",
            target_table="Entrada de lotes",
            target_column="Carregamento",
            label="lotes",
            reverse=True,
            related_list_column="Related Lotes",
            target_key_columns=("Chave", "ChaveRecepcao", "Lotes", "LoteColetado", "_Id"),
        )
        lotes = self.find_related(lotes_ref, source_record, limit=max(limit, 2000))
        nfe_keys: set[str] = set()
        for lot in lotes:
            for column in ("NFEVigente", "NFE", "NF", "SapRef"):
                for value in self._split_ref_values(lot.get(column)):
                    normalized = self._normalize_key(value)
                    if normalized:
                        nfe_keys.add(normalized)
        if not nfe_keys:
            return []

        try:
            entradas = self._load_rows("Entradas", limit=None, force_remote=False)
        except Exception:
            return []

        matched: list[dict[str, Any]] = []
        seen: set[str] = set()
        key_columns = ("Row Id", "Key", "_Id", "NF", "SapRef")
        for row in entradas:
            hit = False
            for column in key_columns:
                key_value = self._normalize_key(row.get(column))
                if key_value and key_value in nfe_keys:
                    hit = True
                    break
            if not hit:
                continue
            row_id = self._normalize_key(
                row.get("Row Id") or row.get("Key") or row.get("_Id") or row.get("NF") or id(row)
            )
            if row_id in seen:
                continue
            seen.add(row_id)
            matched.append(row)
            if len(matched) >= limit:
                break
        return self._enrich_display_rows("Entradas", matched)

    def _find_entradas_by_transporte_entrada(
        self,
        source_record: dict[str, Any],
        *,
        limit: int,
    ) -> list[dict[str, Any]]:
        """NFs da descarga: Entradas.Transporte de Entrada == Descarga._Id."""
        needle = self._normalize_key(source_record.get("_Id"))
        if not needle:
            return []
        try:
            entradas = self._load_rows("Entradas", limit=None, force_remote=False)
        except Exception:
            return []

        matched: list[dict[str, Any]] = []
        seen: set[str] = set()
        for row in entradas:
            if self._normalize_key(row.get("Transporte de Entrada")) != needle:
                continue
            row_id = self._normalize_key(
                row.get("Row Id") or row.get("Key") or row.get("_Id") or row.get("NF") or id(row)
            )
            if row_id in seen:
                continue
            seen.add(row_id)
            matched.append(row)
            if len(matched) >= limit:
                break
        return self._enrich_display_rows("Entradas", matched)

    def _fetch_target_rows_by_keys(
        self,
        table_name: str,
        keys: list[str],
        *,
        key_columns: tuple[str, ...],
        limit: int,
    ) -> list[dict[str, Any]]:
        """Desativado: sync pontual por chave baixava a aba inteira e derrubava o app."""
        del table_name, keys, key_columns, limit
        return []

    def _enrich_display_rows(
        self, table_name: str, rows: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        if not rows:
            return rows
        if table_name == "Transportes":
            rows = [self._normalize_transport_row(row) for row in rows]
        if table_name == "Entradas":
            clientes = self._lookup_clientes_by_cnpj()
            if not clientes:
                return rows
            enriched: list[dict[str, Any]] = []
            for row in rows:
                current = str(row.get("Nome Cliente") or "").strip()
                cnpj = str(row.get("Cliente") or "").strip()
                if not current and cnpj in clientes:
                    updated = dict(row)
                    updated["Nome Cliente"] = clientes[cnpj]
                    enriched.append(updated)
                else:
                    enriched.append(row)
            rows = enriched
        return self._enrich_reference_labels(table_name, rows)

    def _enrich_reference_labels(
        self, table_name: str, rows: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        table = self.manifest.get_table(table_name)
        if table is None or self.cache is None:
            return rows
        result = [dict(row) for row in rows]
        for column in table.columns:
            info = column.resolved_type()
            if not info.ref_table or not info.ref_key or not self.cache.has_table(info.ref_table):
                continue
            lookup = self._reference_lookup(info.ref_table, info.ref_key)
            if not lookup:
                continue
            for row in result:
                labels = []
                for value in self._split_ref_values(row.get(column.name)):
                    normalized = self._normalize_key(value)
                    labels.append(lookup.get(normalized, str(value).strip()))
                if labels:
                    row[f"__display__{column.name}"] = ", ".join(labels)
        return result

    def _reference_lookup(self, table_name: str, key_column: str) -> dict[str, str]:
        cache_key = (table_name, key_column)
        cached = self._reference_lookup_cache.get(cache_key)
        if cached is not None:
            return cached
        if self.cache is None:
            return {}
        try:
            targets = self.cache.list_rows(table_name, limit=None)
        except Exception:
            return {}
        label_columns = self._label_columns(table_name)
        lookup: dict[str, str] = {}
        for target in targets:
            key = self._normalize_key(target.get(key_column))
            if not key:
                continue
            label = next(
                (
                    str(target.get(name) or "").strip()
                    for name in label_columns
                    if str(target.get(name) or "").strip()
                ),
                "",
            )
            if label:
                lookup[key] = label
        self._reference_lookup_cache[cache_key] = lookup
        return lookup

    @staticmethod
    def _label_columns(table_name: str) -> tuple[str, ...]:
        specific = {
            "Clientes": ("CLIENTE", "Nome", "Nome Cliente"),
            "Transportadores": ("Nome",),
            "Users": ("Nome",),
            "Operadores Ativos": ("Nome",),
            "Motoristas": ("Nome", "Nome Motorista"),
            "Veiculos": ("Placa", "Codigo", "Descricao"),
        }
        return specific.get(table_name, ("Nome", "Descricao", "Status"))

    @staticmethod
    def _normalize_transport_row(row: dict[str, Any]) -> dict[str, Any]:
        updated = dict(row)
        if str(updated.get("TipoOperacao") or "").strip().casefold() != "descarga":
            return updated
        destination = str(updated.get("Destino") or "").strip()
        parsed_destination = parse_appsheet_datetime(destination)
        expected = "25284506000443"
        if parsed_destination is not None:
            current_date = str(updated.get("DataPrevista") or "").strip()
            current_parsed = parse_appsheet_datetime(current_date)
            if current_parsed is None or (
                current_parsed.hour == 0 and current_parsed.minute == 0
            ):
                updated["DataPrevista"] = parsed_destination.strftime("%d/%m/%Y %H:%M:%S")
        updated["Destino"] = expected
        return updated

    def _lookup_clientes_by_cnpj(self) -> dict[str, str]:
        if self._clientes_by_cnpj_cache is not None:
            return self._clientes_by_cnpj_cache
        if self.cache is None or not self.cache.has_table("Clientes"):
            return {}
        try:
            rows = self.cache.list_rows("Clientes", limit=None)
        except Exception:
            self._clientes_by_cnpj_cache = {}
            return {}
        lookup: dict[str, str] = {}
        for row in rows:
            cnpj = str(row.get("CNPJ") or "").strip()
            name = str(row.get("CLIENTE") or row.get("Nome") or "").strip()
            if cnpj and name:
                lookup[cnpj] = name
        self._clientes_by_cnpj_cache = lookup
        return lookup

    def prepare_new_row(self, table_name: str, values: dict[str, Any] | None = None) -> dict[str, Any]:
        table = self._require_table(table_name)
        payload = dict(values or {})
        for column in table.columns:
            if not is_id_column(column.name):
                continue
            current = str(payload.get(column.name) or "").strip()
            if current:
                continue
            payload[column.name] = self._generate_row_id(column.name)
        for key_column in table.key_columns:
            if key_column not in payload or not str(payload.get(key_column) or "").strip():
                if (
                    is_id_column(key_column)
                    or key_column.endswith("Id")
                    or key_column in ("_Id", "Row Id", "Key", "Chave")
                ):
                    payload[key_column] = self._generate_row_id(key_column)
        return payload

    def add_rows(self, table_name: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        table = self._require_table(table_name)
        if table_name == "Transportes":
            rows = [self._normalize_transport_row(row) for row in rows]
        prepared = [self.prepare_new_row(table_name, row) for row in rows]
        if table_name == "Coletas":
            self._validate_coletas(prepared)
        if self._is_equipment_table(table_name):
            result = self._equipment_service().add_rows(table_name, prepared)
        elif self._is_operational_checklist_table(table_name):
            if self.cache is None:
                raise AppSheetError("Cache local do Terminal nÃ£o estÃ¡ disponÃ­vel.")
            result = prepared
        else:
            result = self.client.add(table_name, prepared)
        if self.cache is not None:
            self.cache.upsert_rows(table_name, result or prepared)
            self._clear_lookup_caches()
        self._audit_rows("add", table, result or prepared, source="terminal_service")
        self._publish_rows_added(table.name, result or prepared)
        return result

    @staticmethod
    def _validate_coletas(rows: list[dict[str, Any]]) -> None:
        for row in rows:
            event_type = str(row.get("TipoEvento") or "").strip().casefold()
            if event_type not in {"entrada", "saida", "movimentacao"}:
                raise AppSheetError("Informe o tipo da coleta: Entrada, Saida ou Movimentacao.")
            if not str(row.get("Lote") or "").strip():
                raise AppSheetError("Informe ou leia a etiqueta do lote.")
            if event_type in {"entrada", "movimentacao"} and not str(
                row.get("EnderecoDestino") or ""
            ).strip():
                raise AppSheetError("O endereco de destino e obrigatorio para entrada e movimentacao.")

    def edit_rows(self, table_name: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        table = self._require_table(table_name)
        if table_name == "Transportes":
            rows = [self._normalize_transport_row(row) for row in rows]
        before_rows = self._cached_rows_for_payload(table, rows)
        if self._is_equipment_table(table_name):
            result = self._equipment_service().edit_rows(table_name, rows)
        elif self._is_operational_checklist_table(table_name):
            if self.cache is None:
                raise AppSheetError("Cache local do Terminal nÃ£o estÃ¡ disponÃ­vel.")
            result = rows
        else:
            result = self.client.edit(table_name, rows)
        if self.cache is not None:
            self.cache.upsert_rows(table_name, result or rows)
            self._clear_lookup_caches()
        self._audit_rows(
            "edit",
            table,
            result or rows,
            before_rows=before_rows,
            source="terminal_service",
        )
        return result

    def delete_rows(self, table_name: str, keys: list[dict[str, Any]]) -> list[dict[str, Any]]:
        table = self._require_table(table_name)
        normalized = [self._extract_keys(table, row) for row in keys]
        before_rows = self._cached_rows_for_payload(table, normalized)
        if self._is_equipment_table(table.name):
            result = self._equipment_service().delete_rows(table.name, normalized)
        elif self._is_operational_checklist_table(table.name):
            if self.cache is None:
                raise AppSheetError("Cache local do Terminal nÃ£o estÃ¡ disponÃ­vel.")
            result = normalized
        else:
            result = self.client.delete(table.name, normalized)
        if self.cache is not None:
            self.cache.delete_rows(table.name, normalized)
            self._clear_lookup_caches()
        self._audit_rows(
            "delete",
            table,
            normalized,
            before_rows=before_rows,
            source="terminal_service",
        )
        return result

    def invoke_action(
        self,
        table_name: str,
        action_name: str,
        keys: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        table = self._require_table(table_name)
        normalized = [self._extract_keys(table, row) for row in keys]
        result = self.client.invoke_action(table.name, action_name, normalized)
        if self.cache is not None and result:
            self.cache.upsert_rows(table.name, result)
            self._clear_lookup_caches()
        self._audit_rows(
            f"action:{action_name}",
            table,
            result or normalized,
            source="terminal_service",
            metadata={"keys": normalized},
        )
        return result

    def _clear_lookup_caches(self) -> None:
        self._reference_lookup_cache.clear()
        self._clientes_by_cnpj_cache = None

    def _load_rows(
        self,
        table_name: str,
        *,
        limit: int | None,
        force_remote: bool,
        search_text: str = "",
    ) -> list[dict[str, Any]]:
        if not force_remote and self.cache is not None and self.cache.has_table(table_name):
            if search_text.strip():
                return self.cache.search_rows(table_name, search_text.strip(), limit=limit)
            return self.cache.list_rows(table_name, limit=limit)

        if self._is_equipment_table(table_name) and (force_remote or self.cache is None):
            rows = self._fetch_equipment_rows(table_name)
            if self.cache is not None:
                self.cache.replace_table(table_name, rows)
            return rows

        if self._is_operational_checklist_table(table_name):
            return []

        if self.cache is not None and not force_remote:
            # Sem cache local: não chama remoto automaticamente (evita travar/fechar).
            return []

        selector = self._build_selector(table_name, limit=limit or self._default_limit_for(table_name))
        rows = self.client.find(table_name, selector=selector)
        sync_limit = limit or self._default_limit_for(table_name)
        rows = self._select_newest_rows(rows, sync_limit)
        if self.cache is not None:
            self.cache.replace_table(table_name, rows)
        return rows

    def _load_virtual_rows(
        self,
        table_name: str,
        *,
        force_rebuild: bool,
        limit: int | None = None,
    ) -> list[dict[str, Any]]:
        if (
            not force_rebuild
            and self.cache is not None
            and self.cache.has_table(table_name)
        ):
            return self.cache.list_rows(table_name, limit=limit)
        if not force_rebuild and self.cache is not None:
            return []
        rows = self._build_virtual_rows(table_name)
        if self.cache is not None:
            self.cache.replace_table(table_name, rows)
        if limit is not None:
            return rows[: int(limit)]
        return rows

    def _build_virtual_rows(self, table_name: str) -> list[dict[str, Any]]:
        def provider(name: str) -> list[dict[str, Any]]:
            try:
                if name in VIRTUAL_TABLES and name != table_name:
                    return self._load_virtual_rows(name, force_rebuild=True)
                return self._load_rows(name, limit=None, force_remote=False)
            except Exception:
                return []

        if table_name == ESTOQUE_ATUAL_TABLE:
            return build_estoque_atual_rows(provider)
        if table_name == EVENTOS_LOTE_TABLE:
            return build_eventos_lote_rows(provider)
        if table_name == TRANSPORTES_SIGOT_TABLE:
            return build_transportes_sigot_rows(provider)
        if table_name == COLETA_SAIDA_ENXUTA_TABLE:
            return build_coleta_saida_enxuta_rows(provider)
        if table_name == CHECKLIST_NORMALIZADO_TABLE:
            return build_checklist_normalizado_rows(provider)
        if table_name == DEVOLUCOES_SIGOT_TABLE:
            return build_devolucoes_sigot_rows(provider)
        if table_name == HOMOLOGACAO_SIGOT_TABLE:
            return build_homologacao_sigot_rows(provider)
        if table_name == REQUISITOS_AMB2026_SIGOT_TABLE:
            return build_requisitos_amb2026_sigot_rows()
        if table_name == OPERADORES_ATIVOS_TABLE:
            return build_operadores_ativos_rows(provider)
        return []

    def _require_table(self, table_name: str) -> TableDefinition:
        table = self.manifest.get_table(table_name)
        if table is None:
            raise AppSheetError(f"Tabela '{table_name}' não encontrada no manifesto Terminal.")
        return table

    @staticmethod
    def _is_equipment_table(table_name: str) -> bool:
        return table_name in EQUIPMENT_TABLE_HEADERS

    @staticmethod
    def _is_operational_checklist_table(table_name: str) -> bool:
        return table_name in OPERATIONAL_CHECKLIST_TABLES

    def _equipment_service(self) -> Any:
        if self.equipment_service is None:
            raise AppSheetError("Governanca de equipamentos nao configurada no TerminalService.")
        return self.equipment_service

    def _fetch_equipment_rows(self, table_name: str) -> list[dict[str, Any]]:
        rows = self._equipment_service().find_rows(table_name)
        return list(rows or [])

    def _build_selector(self, table_name: str, *, limit: int) -> str:
        quoted_name = table_name
        if " " in table_name or any(char in table_name for char in "áéíóúãõâêôçÁÉÍÓÚÃÕÂÊÔÇ"):
            quoted_name = f'"{table_name.replace(chr(34), chr(34) * 2)}"'
        return (
            f"Top(OrderBy(Filter({quoted_name}, TRUE), [_RowNumber], FALSE), {int(limit)})"
        )

    def _extract_keys(self, table: TableDefinition, row: dict[str, Any]) -> dict[str, Any]:
        keys: dict[str, Any] = {}
        for column in table.key_columns:
            if column in row and row[column] not in (None, ""):
                keys[column] = row[column]
        if not keys:
            for column in (
                "_Id",
                "Row Id",
                "Row ID",
                "Key",
                "Chave",
                "ChaveRecepcao",
                "ChaveSaida",
                "SapRef",
                "Lotes",
                "LoteColetado",
                "LoteRef",
                "Transporte",
                "TransporteEntrada",
                "TransporteSaida",
            ):
                if column in row and row[column] not in (None, ""):
                    keys[column] = row[column]
                    break
        if not keys:
            raise AppSheetError(
                f"Não foi possível identificar a chave do registro em '{table.name}'."
            )
        return keys

    def _audit_rows(
        self,
        action: str,
        table: TableDefinition,
        rows: list[dict[str, Any]],
        *,
        before_rows: list[dict[str, Any] | None] | None = None,
        source: str = "",
        metadata: dict[str, Any] | None = None,
    ) -> None:
        if self.audit_service is None:
            return
        before_rows = before_rows or []
        for index, row in enumerate(rows or []):
            before = before_rows[index] if index < len(before_rows) else None
            self.audit_service.log(
                action=action,
                entity_type=table.name,
                entity_id=self._entity_id(table, row),
                before=before,
                after=None if action == "delete" else row,
                source=source,
                metadata=metadata,
            )

    def _publish_rows_added(self, table_name: str, rows: list[dict[str, Any]]) -> None:
        if self.event_bus is None or not rows:
            return
        from app.core.events import EXPEDIRE_TERMINAL_ROWS_ADDED

        self.event_bus.publish(
            EXPEDIRE_TERMINAL_ROWS_ADDED,
            {
                "table_name": table_name,
                "rows": rows,
            },
        )

    def _cached_rows_for_payload(
        self,
        table: TableDefinition,
        payload_rows: list[dict[str, Any]],
    ) -> list[dict[str, Any] | None]:
        if self.cache is None or not payload_rows:
            return [None for _ in payload_rows]
        try:
            cached = self.cache.list_rows(table.name, limit=None)
        except Exception:
            return [None for _ in payload_rows]
        return [self._find_matching_row(table, cached, row) for row in payload_rows]

    def _find_matching_row(
        self,
        table: TableDefinition,
        rows: list[dict[str, Any]],
        payload: dict[str, Any],
    ) -> dict[str, Any] | None:
        key_columns = [column for column in table.key_columns if column in payload]
        if not key_columns:
            key_columns = [
                column
                for column in ("_Id", "Row Id", "Key", "Chave", "Lotes", "Transporte")
                if column in payload
            ]
        if not key_columns:
            return None
        for candidate in rows:
            if all(
                column in candidate
                and self._normalize_key(candidate.get(column)) == self._normalize_key(payload.get(column))
                for column in key_columns
            ):
                return dict(candidate)
        return None

    @staticmethod
    def _entity_id(table: TableDefinition, row: dict[str, Any]) -> str:
        for column in table.key_columns:
            value = row.get(column)
            if value not in (None, ""):
                return str(value)
        for column in ("_Id", "Row Id", "Key", "Chave", "Lotes", "Transporte"):
            value = row.get(column)
            if value not in (None, ""):
                return str(value)
        return ""

    @staticmethod
    def _generate_row_id(column_name: str) -> str:
        if column_name in ("_Id",):
            return secrets.token_hex(4)
        return str(uuid.uuid4())

    @staticmethod
    def _split_ref_values(value: Any) -> list[str]:
        if value in (None, ""):
            return []
        text = str(value).strip().strip('"')
        if not text:
            return []
        parts = [part.strip().strip('"') for part in text.replace(";", ",").split(",")]
        return [part for part in parts if part]

    @staticmethod
    def _normalize_key(value: Any) -> str:
        text = str(value or "").strip().strip('"').lower()
        digits = re.sub(r"\D", "", text)
        if len(digits) in {11, 14} and not re.search(r"[a-z]", text):
            return digits
        return text

    @staticmethod
    def _apply_column_filters(
        rows: list[dict[str, Any]],
        column_filters: dict[str, str],
    ) -> list[dict[str, Any]]:
        filtered = rows
        for column, expected in column_filters.items():
            expected_norm = str(expected).strip().lower()
            if not expected_norm or expected_norm == "(todos)":
                continue
            filtered = [
                row
                for row in filtered
                if str(row.get(column) or "").strip().lower() == expected_norm
            ]
        return filtered

    @staticmethod
    def _filter_rows(rows: list[dict[str, Any]], search_text: str) -> list[dict[str, Any]]:
        filtered: list[dict[str, Any]] = []
        for row in rows:
            haystack = " ".join(
                str(value).lower() for value in row.values() if value not in (None, "")
            )
            if search_text in haystack:
                filtered.append(row)
        return filtered
