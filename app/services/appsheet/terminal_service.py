"""Operações de alto nível do módulo Terminal sobre SQLite local."""

import re
import secrets
import uuid
from typing import Any

from app.repositories.appsheet_cache_repository import AppSheetCacheRepository
from app.services.appsheet.amb_workspace import (
    AMB_SHELL_TABLES,
    MATERIAIS_EM_TRANSITO_TABLE,
    build_amb_shell_rows,
    build_materiais_em_transito_rows,
)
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
from app.services.appsheet.checklists_operacionais import (
    OPERATIONAL_CHECKLIST_TABLES,
    assert_transport_checklists_allow_liberation,
    enforce_operational_checklist_row,
    is_liberation_status,
)
from app.services.appsheet.data_policy import (
    can_sync_remote_table,
    is_active_terminal_table,
    is_eliminated_terminal_table,
)
from app.services.appsheet.equipamentos_indicadores import (
    ALERTAS_PREVENTIVA_TABLE,
    EQUIPAMENTOS_INDICADORES_TABLE,
    PECAS_CRITICAS_ALERTAS_TABLE,
    build_alertas_preventiva_rows,
    build_equipamentos_indicadores_rows,
    build_pecas_criticas_alertas_rows,
)
from app.services.appsheet.estoque_atual import (
    ESTOQUE_ATUAL_TABLE,
    build_estoque_atual_rows,
)
from app.services.appsheet.eventos_lote import (
    EVENTOS_LOTE_TABLE,
    build_eventos_lote_rows,
)
from app.services.appsheet.homologacao_terminal import (
    HOMOLOGACAO_TERMINAL_TABLE,
    build_homologacao_terminal_rows,
)
from app.services.appsheet.inventario_rotativo import (
    INVENTARIO_ROTATIVO_TABLE,
    build_inventario_rotativo_rows,
    enforce_inventario_row,
)
from app.services.appsheet.lotes_operacionais import (
    IMAGENS_TABLE,
    LOTES_NOTAS_FISCAIS_TABLE,
    LOTES_OPERACIONAIS_TABLE,
    NOTAS_FISCAIS_TABLE,
    _normalize_event_tipo,
    build_evento_resolve_from_resolucao,
    build_lote_notas_fiscais_rows,
    build_lote_unlock_from_resolucao,
    build_lotes_operacionais_rows,
    build_notas_fiscais_rows,
    imagem_resolucao_date,
)
from app.services.appsheet.reconciliacao_sap import (
    RECONCILIACAO_SAP_TABLE,
    SAP_FIORI_OPERACOES_TABLE,
    build_reconciliacao_sap_rows,
    build_sap_fiori_operacoes_rows,
)
from app.services.appsheet.requisitos_amb2026_terminal import (
    REQUISITOS_AMB2026_TERMINAL_TABLE,
    build_requisitos_amb2026_terminal_rows,
)
from app.services.appsheet.schedule_service import parse_appsheet_datetime
from app.services.appsheet.server_query_filters import (
    is_server_side_filter_table,
    normalize_query_limit,
    normalize_query_offset,
    panel_filters_to_column_predicates,
    query_source_table,
)
from app.services.appsheet.table_views import (
    TableReference,
    filter_columns_for,
    is_id_column,
    references_for,
)
from app.services.appsheet.transportes_terminal import (
    TRANSPORTES_TERMINAL_TABLE,
    build_transportes_terminal_rows,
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
    # Notas Fiscais / Lotes Operacionais / Notas Fiscais do Lote sao persistidas
    # no Neon (input fiscal e operacao). Estoque Atual continua virtual e le
    # essas bases materializadas.
    TRANSPORTES_TERMINAL_TABLE,
    CHECKLIST_NORMALIZADO_TABLE,
    HOMOLOGACAO_TERMINAL_TABLE,
    REQUISITOS_AMB2026_TERMINAL_TABLE,
    OPERADORES_ATIVOS_TABLE,
    MATERIAIS_EM_TRANSITO_TABLE,
    INVENTARIO_ROTATIVO_TABLE,
    RECONCILIACAO_SAP_TABLE,
    SAP_FIORI_OPERACOES_TABLE,
    EQUIPAMENTOS_INDICADORES_TABLE,
    ALERTAS_PREVENTIVA_TABLE,
    PECAS_CRITICAS_ALERTAS_TABLE,
    *AMB_SHELL_TABLES,
}
LOCAL_CACHE_TABLES = OPERATIONAL_CHECKLIST_TABLES | frozenset({INVENTARIO_ROTATIVO_TABLE})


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
        "Agendamentos", "AgendamentoEventos", "TransporteMotoristas", "TransporteVeiculos",
        "Notas Fiscais Transporte", "Transportes do Lote", "Lotes Operacionais", "Eventos do Lote",
        "Fotos Transporte",
        "Clientes", "Transportadores", "Users", OPERADORES_ATIVOS_TABLE,
    ),
    "Agendamentos": ("AgendamentoEventos",),
    "Estoque Atual": (
        "Transportes do Lote",
        "Eventos do Lote",
        "Notas Fiscais do Lote",
        "Notas Fiscais Transporte",
        "Lotes Operacionais",
        "Imagens",
        "Transportes",
    ),
    "Lotes Operacionais": (
        "Notas Fiscais do Lote",
        "Notas Fiscais Transporte",
        "Transportes do Lote",
        "Imagens",
        "Eventos do Lote",
        "Transportes",
    ),
    "Eventos do Lote": ("Imagens",),
}

ALTERNATE_TARGET_COLUMNS: dict[tuple[str, str], tuple[str, ...]] = {
    ("Lotes Operacionais", "Transportes"): (
        "Transportes",
        "TransporteEntrada",
        "TransporteSaida",
        "Transporte",
        "TransporteId",
    ),
    ("Lotes Operacionais", "TransporteId"): (
        "Transportes",
        "TransporteEntrada",
        "TransporteSaida",
        "Transporte",
        "TransporteId",
    ),
    ("Transportes", "TransporteId"): ("TransporteId", "NumeroTransporte", "Transporte", "IdLegado"),
    ("Eventos do Lote", "Transporte"): ("Transporte", "TransporteId"),
    ("Eventos do Lote", "Lote"): ("Lote", "LoteId", "SapRef"),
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
        config: dict[str, Any] | None = None,
    ):
        self.client = client
        self.manifest = manifest or get_manifest()
        self.cache = cache
        self.equipment_service = equipment_service
        self.config = config or {}
        self.audit_service = audit_service
        self.event_bus = event_bus
        self._reference_lookup_cache: dict[tuple[str, str], dict[str, str]] = {}
        self._clientes_by_cnpj_cache: dict[str, str] | None = None
        self._inventory_filter_options_cache: dict[str, list[str]] | None = None
        self._advanced_filter_options_cache: dict[str, dict[str, list[str]]] = {}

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

    def inventory_filter_options(self, *, force: bool = False) -> dict[str, list[str]]:
        """Listas de apoio dos filtros do Estoque Atual (cadastros Neon/cache)."""
        return self.advanced_filter_options("Estoque Atual", force=force)

    def inventory_filter_options_cached(self) -> dict[str, list[str]] | None:
        return self.advanced_filter_options_cached("Estoque Atual")

    def advanced_filter_options(
        self, table_name: str, *, force: bool = False
    ) -> dict[str, list[str]]:
        """Listas de apoio dos paineis avancados por tabela."""
        table = str(table_name or "").strip()
        cache = getattr(self, "_advanced_filter_options_cache", None)
        if cache is None:
            self._advanced_filter_options_cache = {}
            cache = self._advanced_filter_options_cache
        if not force and table in cache:
            cached = cache[table]
            return {key: list(values) for key, values in cached.items()}

        if table == "Estoque Atual":
            options = self._build_estoque_filter_options()
        elif table == "Clientes":
            options = self._build_clientes_filter_options()
        elif table == "Motoristas":
            options = self._build_motoristas_filter_options()
        elif table == "Transportes Terminal":
            options = self._build_transportes_terminal_filter_options()
        elif table == "Eventos do Lote":
            options = self._build_eventos_filter_options()
        elif table == "Transportadores":
            options = self._build_transportadores_filter_options()
        elif table == "Transportes":
            options = self._build_transportes_filter_options()
        elif table == "Veiculos":
            options = self._build_veiculos_filter_options()
        elif table in {
            "Checklist Normalizado",
            "Checklist Entrada Operacional",
            "Checklist Saida Operacional",
            "Checklist Veiculo Operacional",
        }:
            options = self._build_checklist_filter_options(table)
        else:
            options = self._build_generic_filter_options(table)

        self._advanced_filter_options_cache[table] = {
            key: list(values) for key, values in options.items()
        }
        if table == "Estoque Atual":
            self._inventory_filter_options_cache = {
                key: list(values) for key, values in options.items()
            }
        return options

    def advanced_filter_options_cached(
        self, table_name: str
    ) -> dict[str, list[str]] | None:
        table = str(table_name or "").strip()
        cache = getattr(self, "_advanced_filter_options_cache", None) or {}
        cached = cache.get(table)
        if cached is None and table == "Estoque Atual":
            cached = getattr(self, "_inventory_filter_options_cache", None)
        if cached is None:
            return None
        return {key: list(values) for key, values in cached.items()}

    def _build_estoque_filter_options(self) -> dict[str, list[str]]:
        """Opcoes dos filtros a partir do que realmente existe no estoque."""
        from app.services.appsheet.estoque_atual import _normalize_status_fiscal

        status_fiscal = self._distinct_lookup_values(
            "Lotes Operacionais",
            ("StatusFiscal", "Status Fiscal"),
            limit=200,
        )
        status_operacional = self._distinct_lookup_values(
            "Lotes Operacionais",
            ("StatusOperacional", "Status Operacional"),
            limit=200,
        )
        # Normaliza status fiscal quando o catalogo ainda traz texto cru.
        normalized_fiscal: list[str] = []
        seen_fiscal: set[str] = set()
        for raw in status_fiscal:
            fiscal = str(_normalize_status_fiscal(raw) or raw or "").strip()
            if not fiscal:
                continue
            key = fiscal.casefold()
            if key in seen_fiscal:
                continue
            seen_fiscal.add(key)
            normalized_fiscal.append(fiscal)
        status_fiscal = sorted(normalized_fiscal, key=str.casefold)
        status_operacional = sorted(
            {str(v or "").strip() for v in status_operacional if str(v or "").strip()},
            key=str.casefold,
        )
        return {
            "status_fiscal": status_fiscal,
            "status_operacional": status_operacional,
            "clientes": self._distinct_lookup_values(
                "Clientes",
                ("CLIENTE", "Cliente", "Nome"),
                limit=2000,
            ),
            "materiais": self._distinct_lookup_values(
                "Produtos",
                ("Material",),
                limit=2000,
            ),
            "descricoes": self._distinct_lookup_values(
                "Produtos",
                ("Descrição", "Descricao", "Descricao Material"),
                limit=2000,
            ),
        }

    def _lookup_table_rows(
        self,
        table_name: str,
        *,
        limit: int = 2000,
    ) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        if self.cache is not None and self.cache.has_table(table_name):
            try:
                rows = self.cache.list_rows(table_name, limit=limit) or []
            except Exception:
                rows = []
        if not rows:
            try:
                rows = self.fetch_rows(table_name, limit=limit) or []
            except Exception:
                rows = []
        return rows

    def _build_clientes_filter_options(self) -> dict[str, list[str]]:
        return {
            "clientes": self._distinct_lookup_values(
                "Clientes",
                ("CLIENTE", "Cliente", "Nome"),
                limit=2000,
            ),
            "cidades": self._distinct_lookup_values(
                "Clientes",
                ("Cidade",),
                limit=2000,
            ),
            "ufs": self._distinct_lookup_values(
                "Clientes",
                ("UF",),
                limit=2000,
            ),
        }

    def _build_motoristas_filter_options(self) -> dict[str, list[str]]:
        return {
            "nomes": self._distinct_lookup_values(
                "Motoristas",
                ("Nome", "Nome Motorista"),
                limit=2000,
            ),
            "empresas": self._distinct_lookup_values(
                "Motoristas",
                ("Empresa",),
                limit=2000,
            ),
            "situacoes": self._distinct_lookup_values(
                "Motoristas",
                ("Situação Motorista", "Situacao Motorista", "Situação"),
                limit=2000,
            ),
        }

    def _build_transportes_terminal_filter_options(self) -> dict[str, list[str]]:
        return {
            "status": self._distinct_lookup_values(
                "Transportes Terminal",
                ("Status Transporte", "Status"),
                limit=2000,
            ),
            "operacoes": self._distinct_lookup_values(
                "Transportes Terminal",
                ("Operacoes", "Operações"),
                limit=2000,
            ),
            "transportadoras": self._distinct_lookup_values(
                "Transportes Terminal",
                ("Transportadora",),
                limit=2000,
            )
            or self._distinct_lookup_values(
                "Transportadores",
                ("Transportadora", "Nome", "Razao Social"),
                limit=2000,
            ),
            "destinos": self._distinct_lookup_values(
                "Transportes Terminal",
                ("Destino",),
                limit=2000,
            ),
            "motoristas": self._distinct_lookup_values(
                "Transportes Terminal",
                ("Motorista",),
                limit=2000,
            )
            or self._distinct_lookup_values(
                "Motoristas",
                ("Nome", "Nome Motorista"),
                limit=2000,
            ),
        }

    def _build_transportadores_filter_options(self) -> dict[str, list[str]]:
        return {
            "nomes": self._distinct_lookup_values(
                "Transportadores",
                ("Nome", "Transportadora", "Razao Social"),
                limit=2000,
            ),
            "municipios": self._distinct_lookup_values(
                "Transportadores",
                ("Mun", "Municipio", "Cidade"),
                limit=2000,
            ),
            "ufs": self._distinct_lookup_values(
                "Transportadores",
                ("UF",),
                limit=2000,
            ),
        }

    def _build_transportes_filter_options(self) -> dict[str, list[str]]:
        return {
            "tipos_operacao": self._distinct_lookup_values(
                "Transportes",
                ("TipoOperacao", "Tipo Operacao"),
                limit=2000,
            ),
            "status": self._distinct_lookup_values(
                "Transportes",
                ("Status",),
                limit=2000,
            ),
            "transportadoras": self._distinct_lookup_values(
                "Transportes",
                ("Transportadora",),
                limit=2000,
            )
            or self._distinct_lookup_values(
                "Transportadores",
                ("Nome", "Transportadora", "Razao Social"),
                limit=2000,
            ),
            "destinos": self._distinct_lookup_values(
                "Transportes",
                ("Destino",),
                limit=2000,
            ),
            "motoristas": self._distinct_lookup_values(
                "Transportes",
                ("MotoristaId", "Motorista", "Nome Motorista"),
                limit=2000,
            )
            or self._distinct_lookup_values(
                "Motoristas",
                ("Nome", "Nome Motorista"),
                limit=2000,
            ),
        }

    def _build_veiculos_filter_options(self) -> dict[str, list[str]]:
        return {
            "tipos": self._distinct_lookup_values(
                "Veiculos",
                ("TipoVeiculo", "Tipo"),
                limit=2000,
            ),
            "marcas": self._distinct_lookup_values(
                "Veiculos",
                ("Marca",),
                limit=2000,
            ),
            "status": self._distinct_lookup_values(
                "Veiculos",
                ("Status",),
                limit=2000,
            ),
            "proprietarios": self._distinct_lookup_values(
                "Veiculos",
                ("ProprietarioNome", "Proprietario", "Empresa"),
                limit=2000,
            ),
            "carrocerias": self._distinct_lookup_values(
                "Veiculos",
                ("TipoCarroceria", "Carroceria"),
                limit=2000,
            ),
        }

    def _build_checklist_filter_options(self, table_name: str) -> dict[str, list[str]]:
        return {
            "tipos": self._distinct_lookup_values(
                table_name,
                ("Tipo Checklist", "TipoChecklist", "Tipo"),
                limit=2000,
            ),
            "status": self._distinct_lookup_values(
                table_name,
                ("Status",),
                limit=2000,
            ),
            "resultados": self._distinct_lookup_values(
                table_name,
                ("Resultado", "ResultadoGeral"),
                limit=2000,
            ),
            "responsaveis": self._distinct_lookup_values(
                table_name,
                ("Responsavel", "Responsável"),
                limit=2000,
            ),
        }

    def _build_eventos_filter_options(self) -> dict[str, list[str]]:
        return {
            "tipos_evento": self._distinct_lookup_values(
                "Eventos do Lote",
                ("Tipo Evento", "TipoEvento"),
                limit=2000,
            ),
            "status": self._distinct_lookup_values(
                "Eventos do Lote",
                ("Status",),
                limit=2000,
            ),
            "origens": self._distinct_lookup_values(
                "Eventos do Lote",
                ("Origem",),
                limit=2000,
            ),
            "localizacoes": self._distinct_lookup_values(
                "Eventos do Lote",
                ("Localizacao", "Localização"),
                limit=2000,
            )
            or self._distinct_lookup_values(
                "Localização",
                ("Localizacao", "Localização", "Nome"),
                limit=2000,
            ),
        }

    def _build_generic_filter_options(self, table_name: str) -> dict[str, list[str]]:
        """Opcoes padrao Estoque Atual para tabelas sem builder dedicado."""
        return {
            "status": self._distinct_lookup_values(
                table_name,
                (
                    "Status",
                    "StatusLocal",
                    "EstadoDecisao",
                    "StatusEquipamento",
                    "Status Cliente",
                    "XMLStatus",
                    "Severidade",
                    "Ativo",
                ),
                limit=2000,
            ),
            "prioridades": self._distinct_lookup_values(
                table_name,
                ("Prioridade", "Criticidade", "Severidade"),
                limit=2000,
            ),
            "responsaveis": self._distinct_lookup_values(
                table_name,
                (
                    "Responsavel",
                    "Operador",
                    "Fornecedor",
                    "ProprietarioNome",
                    "EmitenteNome",
                    "Motorista",
                ),
                limit=2000,
            ),
        }

    def _distinct_lookup_values(
        self,
        table_name: str,
        columns: tuple[str, ...],
        *,
        limit: int = 5000,
    ) -> list[str]:
        if self.cache is not None:
            distinct_fn = getattr(self.cache, "distinct_values", None)
            if callable(distinct_fn):
                try:
                    values = distinct_fn(table_name, columns, limit=limit)
                    if values:
                        return list(values)
                except Exception:
                    pass
        rows: list[dict[str, Any]] = []
        if self.cache is not None and self.cache.has_table(table_name):
            try:
                # Catalogo de filtros: capped list, nunca tabela inteira sem limite.
                rows = self.cache.list_rows(table_name, limit=min(int(limit), 5000))
            except Exception:
                rows = []
        if not rows:
            try:
                rows = self.fetch_rows(table_name, limit=min(int(limit), 500))
            except Exception:
                rows = []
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
        offset: int = 0,
        search_text: str = "",
        column_filters: dict[str, str] | None = None,
        query_filters: dict[str, Any] | None = None,
        force_remote: bool = False,
    ) -> list[dict[str, Any]]:
        table = self._require_table(table_name)
        if is_eliminated_terminal_table(table.name):
            return []
        page_offset = normalize_query_offset(offset)
        if (
            not force_remote
            and self.cache is not None
            and is_server_side_filter_table(table.name)
            and (query_filters is not None or search_text.strip())
        ):
            rows = self._fetch_server_filtered_rows(
                table.name,
                query_filters=query_filters or {},
                search_text=search_text,
                limit=limit,
                offset=page_offset,
            )
            if column_filters:
                rows = self._apply_column_filters(rows, column_filters)
            return rows
        if not can_sync_remote_table(table.name) and table.name not in VIRTUAL_TABLES:
            if self.cache is not None and is_active_terminal_table(table.name):
                if search_text.strip():
                    rows = self.cache.search_rows(
                        table.name, search_text.strip(), limit=limit
                    )
                    if page_offset:
                        rows = rows[page_offset:]
                    if limit is not None:
                        rows = rows[: int(limit)]
                else:
                    try:
                        rows = self.cache.list_rows(
                            table.name, limit=limit, offset=page_offset
                        )
                    except TypeError:
                        rows = self.cache.list_rows(table.name, limit=limit)
                        if page_offset:
                            rows = rows[page_offset:]
                        if limit is not None:
                            rows = rows[: int(limit)]
                if column_filters:
                    rows = self._apply_column_filters(rows, column_filters)
                return rows
            raise AppSheetError(
                f"Tabela '{table.name}' nao aceita sincronizacao remota legado."
            )
        if is_eliminated_terminal_table(table.name):
            return {
                "table_name": table.name,
                "synced_at": "",
                "row_count": 0,
                "status": "eliminated",
                "message": "Tabela legada removida do runtime Neon.",
            }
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
            if page_offset:
                rows = rows[page_offset:]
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
        if page_offset:
            rows = rows[page_offset:]
        if limit is not None:
            rows = rows[: int(limit)]
        if table.name == "Descarga":
            from app.services.appsheet.virtual_columns import enrich_descarga_rows

            rows = enrich_descarga_rows(
                rows,
                row_provider=lambda name: self._load_rows(name, limit=500, force_remote=False),
            )
        return rows

    def _fetch_server_filtered_rows(
        self,
        table_name: str,
        *,
        query_filters: dict[str, Any],
        search_text: str = "",
        limit: int | None = None,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        """Consulta tabelas grandes no Neon com WHERE + LIMIT/OFFSET."""
        if self.cache is None:
            return []
        query_limit = normalize_query_limit(limit, table_name=table_name)
        page_offset = normalize_query_offset(offset)
        source = query_source_table(table_name)
        predicates = panel_filters_to_column_predicates(table_name, query_filters)

        list_filtered = getattr(self.cache, "list_rows_filtered", None)
        if not callable(list_filtered):
            source_rows = self.cache.list_rows(source, limit=query_limit)
            if page_offset:
                source_rows = source_rows[page_offset : page_offset + query_limit]
        else:
            source_rows = list_filtered(
                source,
                predicates=predicates,
                search_text=search_text,
                limit=query_limit,
                offset=page_offset,
            )

        if table_name == ESTOQUE_ATUAL_TABLE:
            rows = build_estoque_atual_rows(lambda _name: source_rows)
            return rows[:query_limit]

        if table_name == TRANSPORTES_TERMINAL_TABLE:
            # Projecao leve: so transportes ja filtrados no Neon.
            rows = build_transportes_terminal_rows(
                lambda name: source_rows if name == "Transportes" else []
            )
            return rows[:query_limit]

        rows = self._enrich_display_rows(table_name, source_rows)
        return rows[:query_limit]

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
            "Transportes", "Veiculos", "Notas Fiscais Transporte", "Eventos do Lote",
            "Fotos Transporte", "Notas Fiscais", "Lotes Operacionais", "Notas Fiscais do Lote",
            "Transportes do Lote",
            "Imagens",
        }:
            return CANONICAL_SYNC_LIMIT
        if table_name in {"Agendamentos", "Programações"}:
            return SCHEDULE_SYNC_LIMIT
        if table_name in {
            "Motoristas",
            "Clientes",
            "Localização",
            "XML Notas Fiscais",
        }:
            return RELATED_SYNC_LIMIT
        return DEFAULT_SYNC_LIMIT

    @staticmethod
    def _ordered_sync_names(table_names: list[str]) -> list[str]:
        seen: set[str] = set()
        real: list[str] = []
        virtual: list[str] = []
        for name in table_names:
            if not name or name in seen:
                continue
            if is_eliminated_terminal_table(name):
                continue
            if TerminalService._is_cleanup_blocked_table(name):
                continue
            if name not in VIRTUAL_TABLES and not can_sync_remote_table(name):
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

        if reference.reverse and reference.resolve_lote_invoices:
            return self._find_lote_invoices(source_record, limit=limit)

        if reference.reverse and reference.target_table == "Notas Fiscais Transporte":
            return self._find_transport_invoices(source_record, limit=limit)

        needles = {
            self._normalize_key(value)
            for value in self._split_ref_values(source_record.get(reference.source_column))
            if self._normalize_key(value)
        }
        # Chaves humanas extras so fazem sentido em listas Related (reverse).
        # Em Refs diretos (ex.: Abrir lote), poluir com NumeroTransporte quebra o match.
        if reference.reverse:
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
                "Transportes",
                "TransporteEntrada",
                "TransporteSaida",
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
            if (
                reference.target_table == "Lotes Operacionais"
                and reference.target_column == "Transportes"
            ):
                transport_needles = {
                    self._normalize_key(value)
                    for column in ("TransporteId", "NumeroTransporte", "Transporte")
                    for value in self._split_ref_values(source_record.get(column))
                    if self._normalize_key(value)
                }
                if transport_needles:
                    needles = transport_needles
        elif reference.target_table == "Lotes Operacionais":
            for column in ("Lote", "LoteId", "SapRef", "LoteOriginal"):
                for value in self._split_ref_values(source_record.get(column)):
                    normalized = self._normalize_key(value)
                    if normalized:
                        needles.add(normalized)

        related_raw = None
        if reference.related_list_column:
            related_raw = source_record.get(reference.related_list_column)
            if related_raw in (None, "") and reference.related_list_column == "Related Lotes":
                related_raw = source_record.get("Lotes")
            if related_raw in (None, "") and reference.related_list_column == "Related Romaneios":
                related_raw = source_record.get("Related Romaneios")

        list_keys = [
            self._normalize_key(value)
            for value in self._split_ref_values(related_raw)
            if self._normalize_key(value)
        ]
        list_key_set = set(list_keys)

        key_columns = reference.target_key_columns or (
            "_Id",
            "Row Id",
            "Row ID",
            "Chave",
            "ChaveRecepcao",
            "ChaveSaida",
            "Key",
            "SapRef",
            "Lote",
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
        search_values = set(needles) | list_key_set
        if not search_values:
            return []
        search_columns = tuple(
            dict.fromkeys(
                [
                    *target_columns,
                    *(key_columns if list_key_set else ()),
                ]
            )
        )
        rows = self._related_candidate_rows(
            reference.target_table,
            search_columns,
            search_values,
            limit=limit,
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

            if reference.event_tipos:
                allowed = {_normalize_event_tipo(tipo) for tipo in reference.event_tipos}
                event_tipo = _normalize_event_tipo(
                    row.get("Tipo Evento") or row.get("TipoEvento")
                )
                if event_tipo not in allowed:
                    continue

            row_id = ""
            for column in reference.target_key_columns:
                row_id = self._normalize_key(row.get(column))
                if row_id:
                    break
            if not row_id:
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

        if reference.target_table in {
            "Agendamentos",
            "TransporteMotoristas",
            "TransporteVeiculos",
            "Notas Fiscais Transporte",
            "Lotes Operacionais",
            "Eventos do Lote",
            "Fotos Transporte",
        }:
            return matched
        return self._enrich_display_rows(reference.target_table, matched)

    def _related_candidate_rows(
        self,
        target_table: str,
        target_columns: tuple[str, ...],
        needles: set[str],
        *,
        limit: int,
    ) -> list[dict[str, Any]]:
        if not needles:
            return []

        keyed = self._rows_matching_values(
            target_table,
            target_columns,
            needles,
            limit=limit,
        )
        if keyed:
            return keyed

        if self.cache is not None:
            search_columns = {
                "TransporteId",
                "Transporte",
                "Transportes",
                "Numero",
                "Número NF",
                "Numero NF",
                "Row Id",
                "Lote",
                "SapRef",
            }
            if set(target_columns) & search_columns:
                result: list[dict[str, Any]] = []
                seen: set[str] = set()
                for needle in sorted(needles, key=len, reverse=True):
                    try:
                        rows = self.cache.search_rows(target_table, needle, limit=limit)
                    except Exception:
                        rows = []
                    for row in rows:
                        row_id = self._related_row_identity(row)
                        if row_id in seen:
                            continue
                        seen.add(row_id)
                        result.append(row)
                        if len(result) >= limit:
                            return result
                return result
            # Cache disponivel: nao faz full-table scan so porque a chave nao bateu.
            return []

        # Sem cache (testes / fallback): varre so o limite pedido, nao a base toda.
        try:
            return self._load_rows(target_table, limit=limit, force_remote=False)
        except Exception:
            return []

    def _rows_matching_values(
        self,
        table_name: str,
        columns: tuple[str, ...] | list[str],
        values: set[str] | list[str],
        *,
        limit: int,
    ) -> list[dict[str, Any]]:
        """Resolve linhas por chave no cache (exact + contains), sem full-table."""
        if self.cache is None or not values or not columns:
            return []
        finder = getattr(self.cache, "find_rows_by_values", None)
        if not callable(finder):
            return []

        result: list[dict[str, Any]] = []
        seen: set[str] = set()

        def _absorb(rows: list[dict[str, Any]]) -> bool:
            for row in rows or []:
                row_id = self._related_row_identity(row)
                if row_id in seen:
                    continue
                seen.add(row_id)
                result.append(row)
                if len(result) >= limit:
                    return True
            return False

        try:
            exact_rows = finder(
                table_name,
                columns,
                values,
                limit=limit,
                match="exact",
            )
        except Exception:
            exact_rows = []
        if _absorb(exact_rows):
            return result

        # Listas multi-valor (ex.: Transportes="TR-1, TR-9") precisam de contains.
        try:
            contains_rows = finder(
                table_name,
                columns,
                values,
                limit=limit,
                match="contains",
            )
        except Exception:
            contains_rows = []
        _absorb(contains_rows)
        return result

    @classmethod
    def _related_row_identity(cls, row: dict[str, Any]) -> str:
        return cls._normalize_key(
            row.get("FotoId")
            or row.get("NotaFiscalId")
            or row.get("AgendamentoId")
            or row.get("AgendamentoEventoId")
            or row.get("TransporteMotoristaId")
            or row.get("TransporteVeiculoId")
            or row.get("ColetaId")
            or row.get("EventoId")
            or row.get("LoteNotaFiscalId")
            or row.get("_Id")
            or row.get("Row Id")
            or row.get("Row ID")
            or row.get("Chave")
            or row.get("Lote")
            or id(row)
        )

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
        if not needles:
            return []
        result = []
        seen = set()
        table_name = "Fotos Transporte"
        transport_column = "TransporteId"
        rows = self._rows_matching_values(
            table_name,
            (transport_column, "Transporte"),
            needles,
            limit=limit,
        )
        if not rows and self.cache is None:
            try:
                rows = self._load_rows(table_name, limit=limit, force_remote=False)
            except Exception:
                rows = []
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
                break
        return self._enrich_display_rows("Fotos Transporte", result)

    def _find_transport_invoices(
        self, source_record: dict[str, Any], *, limit: int
    ) -> list[dict[str, Any]]:
        """Une notas fiscais do transporte pelo modelo atual do Terminal."""
        needles = {
            self._normalize_key(source_record.get(column))
            for column in ("TransporteId", "IdLegado", "NumeroTransporte", "_Id")
            if self._normalize_key(source_record.get(column))
        }
        if not needles:
            return []
        result: list[dict[str, Any]] = []
        seen: set[str] = set()
        canonical = self._rows_matching_values(
            "Notas Fiscais Transporte",
            ("TransporteId", "Transporte"),
            needles,
            limit=limit,
        )
        if not canonical and self.cache is None:
            try:
                canonical = self._load_rows(
                    "Notas Fiscais Transporte", limit=limit, force_remote=False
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
            if identity in seen:
                continue
            seen.add(identity)
            result.append(dict(row))
            if len(result) >= limit:
                break

        return self._enrich_display_rows("Notas Fiscais Transporte", result)

    def _find_lote_invoices(
        self, source_record: dict[str, Any], *, limit: int
    ) -> list[dict[str, Any]]:
        """Resolve NFs do lote via vinculo → consulta XML (Notas Fiscais Transporte)."""
        lote_needles = {
            self._normalize_key(value)
            for column in ("Lote", "LoteId")
            for value in self._split_ref_values(source_record.get(column))
            if self._normalize_key(value)
        }
        if not lote_needles:
            return []

        invoice_needles: set[str] = set()
        for column in ("NF", "NFAtual", "NotaFiscalAtualId", "NotaFiscalId"):
            for value in self._split_ref_values(source_record.get(column)):
                normalized = self._normalize_key(value)
                if normalized:
                    invoice_needles.add(normalized)

        links = self._rows_matching_values(
            "Notas Fiscais do Lote",
            ("Lote", "LoteId"),
            lote_needles,
            limit=max(limit, 200),
        )
        if not links and self.cache is None:
            try:
                links = self._load_rows(
                    "Notas Fiscais do Lote", limit=max(limit, 5000), force_remote=False
                )
            except Exception:
                links = []

        for link in links:
            link_lotes = {
                self._normalize_key(link.get(column))
                for column in ("Lote", "LoteId")
                if self._normalize_key(link.get(column))
            }
            if not lote_needles.intersection(link_lotes):
                continue
            for column in ("NotaFiscalId", "ChaveAcesso", "NF", "Numero"):
                normalized = self._normalize_key(link.get(column))
                if normalized:
                    invoice_needles.add(normalized)

        if not invoice_needles:
            return []

        invoices = self._rows_matching_values(
            "Notas Fiscais Transporte",
            ("NotaFiscalId", "ChaveAcesso", "Numero", "NF"),
            invoice_needles,
            limit=max(limit, 200),
        )
        if not invoices and self.cache is None:
            try:
                invoices = self._load_rows(
                    "Notas Fiscais Transporte",
                    limit=max(limit, 5000),
                    force_remote=False,
                )
            except Exception:
                invoices = []

        result: list[dict[str, Any]] = []
        seen: set[str] = set()
        for row in invoices:
            values = {
                self._normalize_key(row.get(column))
                for column in ("NotaFiscalId", "ChaveAcesso", "Numero", "NF")
                if self._normalize_key(row.get(column))
            }
            if not invoice_needles.intersection(values):
                continue
            identity = self._normalize_key(
                row.get("NotaFiscalId") or row.get("ChaveAcesso") or row.get("Numero")
            )
            if identity in seen:
                continue
            seen.add(identity)
            result.append(dict(row))
            if len(result) >= limit:
                break

        return self._enrich_display_rows("Notas Fiscais Transporte", result)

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
            "Lotes Operacionais": ("Transportes", "NumeroTransporteSap"),
            "Transportes do Lote": ("TransporteId", "NumeroTransporte"),
            "Eventos do Lote": ("Transporte", "TransporteId"),
            "Notas Fiscais Transporte": ("TransporteId",),
            "Fotos Transporte": ("TransporteId",),
        }
        found_rows: dict[str, list[dict[str, Any]]] = {}
        for table_name, columns in detail_columns.items():
            if self.manifest.get_table(table_name) is None:
                continue
            table_values = list(identity_values)
            if not table_values:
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
        for lookup in ("Clientes", "Transportadores", "Users", OPERADORES_ATIVOS_TABLE):
            if self.cache is None or not self.cache.has_table(lookup):
                try:
                    results.append(self.sync_table(lookup))
                except Exception:
                    continue
        return results

    def find_transport(self, source_record: dict[str, Any], *, enrich: bool = True) -> dict[str, Any]:
        """Localiza no cache a versão mais recente do transporte aberto."""
        identity_needles = {
            self._normalize_key(source_record.get(column))
            for column in ("TransporteId", "IdLegado", "_Id")
            if self._normalize_key(source_record.get(column))
        }
        number_needle = self._normalize_key(source_record.get("NumeroTransporte"))
        if self.cache is not None:
            search_values = [
                str(source_record.get(column) or "").strip()
                for column in ("TransporteId", "IdLegado", "_Id", "NumeroTransporte")
                if str(source_record.get(column) or "").strip()
            ]
            for search_value in search_values:
                try:
                    candidates = self.cache.search_rows("Transportes", search_value, limit=10)
                except Exception:
                    candidates = []
                found = self._match_transport_candidate(
                    candidates,
                    identity_needles,
                    number_needle,
                    require_identity=bool(identity_needles),
                )
                if found:
                    row = self._normalize_transport_row(found)
                    return self.enrich_record("Transportes", row) if enrich else row
        # Fallback pontual: busca limitada por chave (sem listar Transportes inteiro).
        for search_value in (
            str(source_record.get(column) or "").strip()
            for column in ("TransporteId", "IdLegado", "_Id", "NumeroTransporte")
            if str(source_record.get(column) or "").strip()
        ):
            try:
                candidates = self._load_rows(
                    "Transportes",
                    limit=50,
                    force_remote=False,
                    search_text=search_value,
                )
            except TypeError:
                try:
                    candidates = self._load_rows("Transportes", limit=50, force_remote=False)
                except Exception:
                    candidates = []
            except Exception:
                candidates = []
            found = self._match_transport_candidate(
                candidates,
                identity_needles,
                number_needle,
                require_identity=bool(identity_needles),
            )
            if found:
                row = self._normalize_transport_row(found)
                return self.enrich_record("Transportes", row) if enrich else row
        row = self._normalize_transport_row(source_record)
        return self.enrich_record("Transportes", row) if enrich else row

    def _match_transport_candidate(
        self,
        rows: list[dict[str, Any]],
        identity_needles: set[str],
        number_needle: str,
        *,
        require_identity: bool,
    ) -> dict[str, Any] | None:
        for row in rows:
            identities = {
                self._normalize_key(row.get(column))
                for column in ("TransporteId", "IdLegado", "_Id")
                if self._normalize_key(row.get(column))
            }
            identity_match = bool(identity_needles.intersection(identities))
            number_match = (
                not require_identity
                and bool(number_needle)
                and number_needle == self._normalize_key(row.get("NumeroTransporte"))
            )
            if identity_match or number_match:
                return row
        return None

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
            if not info.ref_table or not info.ref_key:
                continue
            row_values = [
                normalized
                for row in result
                for value in self._split_ref_values(row.get(column.name))
                if (normalized := self._normalize_key(value))
            ]
            if not row_values or not self.cache.has_table(info.ref_table):
                continue
            lookup = self._reference_lookup(
                info.ref_table,
                info.ref_key,
                keys=row_values,
            )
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

    def _reference_lookup(
        self,
        table_name: str,
        key_column: str,
        keys: list[str] | None = None,
    ) -> dict[str, str]:
        cache_key = (table_name, key_column)
        cached = self._reference_lookup_cache.setdefault(cache_key, {})
        if keys is not None:
            missing = [
                key
                for key in dict.fromkeys(keys)
                if key and key not in cached
            ]
            if missing:
                cached.update(
                    self._fetch_reference_labels(table_name, key_column, missing)
                )
            return cached

        # Sem chaves pedidas: nao carrega a tabela inteira.
        return cached

    def _fetch_reference_labels(
        self,
        table_name: str,
        key_column: str,
        keys: list[str],
    ) -> dict[str, str]:
        if self.cache is None or not keys:
            return {}
        label_columns = self._label_columns(table_name)
        rows: list[dict[str, Any]] = []
        finder = getattr(self.cache, "find_rows_by_values", None)
        if callable(finder):
            try:
                rows = finder(
                    table_name,
                    (key_column,),
                    keys,
                    limit=max(len(keys) * 3, 50),
                    match="exact",
                )
            except Exception:
                rows = []
        if not rows:
            # Fallback pontual por chave — ainda evita list_rows(limit=None).
            for key in keys:
                try:
                    rows.extend(self.cache.search_rows(table_name, key, limit=5))
                except Exception:
                    continue

        lookup: dict[str, str] = {}
        wanted = {self._normalize_key(key) for key in keys if self._normalize_key(key)}
        for target in rows:
            key = self._normalize_key(target.get(key_column))
            if not key or key not in wanted or key in lookup:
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
        legacy_current_fields = {
            "MotoristaId": "MotoristaAtualId",
            "VeiculoCavaloId": "VeiculoCavaloAtualId",
            "VeiculoCarreta1Id": "VeiculoCarreta1AtualId",
            "VeiculoCarreta2Id": "VeiculoCarreta2AtualId",
        }
        for legacy, current in legacy_current_fields.items():
            if updated.get(legacy) and not updated.get(current):
                updated[current] = updated.get(legacy)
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
            rows = self.cache.list_rows("Clientes", limit=5000)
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
        if table_name in {"Notas Fiscais", "Notas Fiscais Transporte"}:
            self._apply_nota_fiscal_id_from_chave(payload)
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
            rows = [self._enforce_transport_checklist_gate(row) for row in rows]
        prepared = [self.prepare_new_row(table_name, row) for row in rows]
        if self._is_operational_checklist_table(table_name):
            prepared = [
                enforce_operational_checklist_row(table_name, row)
                for row in prepared
            ]
        elif table_name == INVENTARIO_ROTATIVO_TABLE:
            prepared = [enforce_inventario_row(row) for row in prepared]
        if self._is_equipment_table(table_name):
            result = self._equipment_service().add_rows(table_name, prepared)
        elif self._is_local_cache_table(table_name):
            if self.cache is None:
                raise AppSheetError("Cache local do Terminal não está disponível.")
            result = prepared
        else:
            result = self.client.add(table_name, prepared)
        if self.cache is not None:
            self.cache.upsert_rows(table_name, result or prepared)
            self._clear_lookup_caches()
        self._audit_rows("add", table, result or prepared, source="terminal_service")
        self._publish_rows_added(table.name, result or prepared)
        if table_name == IMAGENS_TABLE:
            self._apply_imagem_resolucao_unlocks(result or prepared)
        return result

    def edit_rows(self, table_name: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        table = self._require_table(table_name)
        if table_name == "Transportes":
            rows = [self._normalize_transport_row(row) for row in rows]
            rows = [self._enforce_transport_checklist_gate(row) for row in rows]
        if table_name in {"Notas Fiscais", "Notas Fiscais Transporte"}:
            for row in rows:
                self._apply_nota_fiscal_id_from_chave(row)
        if self._is_operational_checklist_table(table_name):
            rows = [
                enforce_operational_checklist_row(table_name, row)
                for row in rows
            ]
        elif table_name == INVENTARIO_ROTATIVO_TABLE:
            rows = [enforce_inventario_row(row) for row in rows]
        before_rows = self._cached_rows_for_payload(table, rows)
        if self._is_equipment_table(table_name):
            result = self._equipment_service().edit_rows(table_name, rows)
        elif self._is_local_cache_table(table_name):
            if self.cache is None:
                raise AppSheetError("Cache local do Terminal não está disponível.")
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
        if table_name == IMAGENS_TABLE:
            self._apply_imagem_resolucao_unlocks(result or rows)
        return result

    def _apply_imagem_resolucao_unlocks(self, rows: list[dict[str, Any]]) -> None:
        """Quando DataResolucao e preenchida, desbloqueia o lote e resolve o evento."""
        for row in rows or []:
            data_resolucao = imagem_resolucao_date(row)
            if not data_resolucao:
                continue
            lote_key = str(
                row.get("Lote") or row.get("LoteId") or row.get("SapRef") or ""
            ).strip()
            if lote_key:
                lot = self._find_lote_operacional_row(lote_key)
                unlocked = build_lote_unlock_from_resolucao(
                    lot or {},
                    data_resolucao=data_resolucao,
                )
                if unlocked and lot is not None:
                    self.edit_rows(LOTES_OPERACIONAIS_TABLE, [unlocked])

            evento_id = str(row.get("EventoId") or "").strip()
            event = None
            if evento_id:
                event = self._find_row_by_column(
                    EVENTOS_LOTE_TABLE, "EventoId", evento_id
                )
            if event is None and lote_key:
                event = self._find_open_anomaly_event_for_lote(lote_key)
            resolved = build_evento_resolve_from_resolucao(
                event or {},
                data_resolucao=data_resolucao,
            )
            if resolved and event is not None:
                self.edit_rows(EVENTOS_LOTE_TABLE, [resolved])

    def _find_lote_operacional_row(self, lote_key: str) -> dict[str, Any] | None:
        needle = str(lote_key or "").strip()
        if not needle:
            return None
        try:
            rows = self._rows_matching_values(
                LOTES_OPERACIONAIS_TABLE,
                ("Lote", "LoteId", "SapRefAtual"),
                {needle.casefold()},
                limit=20,
            )
        except Exception:
            rows = []
        needle_cf = needle.casefold()
        for row in rows:
            candidates = (
                str(row.get("Lote") or "").strip(),
                str(row.get("LoteId") or "").strip(),
                str(row.get("SapRefAtual") or "").strip(),
            )
            if any(value.casefold() == needle_cf for value in candidates if value):
                return dict(row)
        try:
            rows = self.fetch_rows(LOTES_OPERACIONAIS_TABLE, limit=20, search_text=needle) or []
        except Exception:
            return None
        for row in rows:
            candidates = (
                str(row.get("Lote") or "").strip(),
                str(row.get("LoteId") or "").strip(),
                str(row.get("SapRefAtual") or "").strip(),
            )
            if any(value.casefold() == needle_cf for value in candidates if value):
                return dict(row)
        return None

    def _find_row_by_column(
        self,
        table_name: str,
        column: str,
        value: str,
    ) -> dict[str, Any] | None:
        needle = str(value or "").strip()
        if not needle:
            return None
        try:
            rows = self._rows_matching_values(
                table_name,
                (column,),
                {needle.casefold()},
                limit=20,
            )
        except Exception:
            rows = []
        for row in rows:
            if str(row.get(column) or "").strip() == needle:
                return dict(row)
        try:
            rows = self.fetch_rows(table_name, limit=20, search_text=needle) or []
        except Exception:
            return None
        for row in rows:
            if str(row.get(column) or "").strip() == needle:
                return dict(row)
        return None

    def _find_open_anomaly_event_for_lote(self, lote_key: str) -> dict[str, Any] | None:
        needle = str(lote_key or "").strip().casefold()
        if not needle:
            return None
        try:
            rows = self._rows_matching_values(
                EVENTOS_LOTE_TABLE,
                ("Lote", "LoteId"),
                {needle},
                limit=50,
            )
        except Exception:
            rows = []
        for row in rows:
            lote = str(row.get("Lote") or row.get("LoteId") or "").strip().casefold()
            if lote != needle:
                continue
            tipo = _normalize_event_tipo(row.get("Tipo Evento") or row.get("TipoEvento"))
            if tipo not in {"anomalia", "avaria"}:
                continue
            status = str(row.get("Status") or "").strip().casefold()
            if status in {
                "resolvida",
                "resolvido",
                "fechada",
                "fechado",
                "cancelada",
                "cancelado",
            }:
                continue
            return dict(row)
        return None

    def _enforce_transport_checklist_gate(self, row: dict[str, Any]) -> dict[str, Any]:
        if not is_liberation_status(row.get("Status")):
            return row
        transport_id = str(
            row.get("TransporteId")
            or row.get("NumeroTransporte")
            or row.get("Transporte")
            or ""
        ).strip()
        if not transport_id:
            raise ValueError(
                "Liberacao bloqueada: transporte sem identificador para validar checklists."
            )
        operation = str(row.get("TipoOperacao") or row.get("__operation") or "").strip()
        checklist_rows_by_table = {
            table_name: self._checklist_rows_for_transport(table_name, transport_id)
            for table_name in OPERATIONAL_CHECKLIST_TABLES
        }
        assert_transport_checklists_allow_liberation(
            operation=operation,
            checklist_rows_by_table=checklist_rows_by_table,
        )
        return row

    def _checklist_rows_for_transport(
        self,
        table_name: str,
        transport_id: str,
    ) -> list[dict[str, Any]]:
        needle = str(transport_id or "").strip()
        if not needle or self.cache is None or not self.cache.has_table(table_name):
            return []
        matched = self._rows_matching_values(
            table_name,
            ("TransporteId", "NumeroTransporte", "Transporte"),
            {needle.casefold()},
            limit=200,
        )
        return [
            row
            for row in matched
            if needle
            in {
                str(row.get("TransporteId") or "").strip(),
                str(row.get("NumeroTransporte") or "").strip(),
                str(row.get("Transporte") or "").strip(),
            }
        ]

    def delete_rows(self, table_name: str, keys: list[dict[str, Any]]) -> list[dict[str, Any]]:
        table = self._require_table(table_name)
        normalized = [self._extract_keys(table, row) for row in keys]
        before_rows = self._cached_rows_for_payload(table, normalized)
        if self._is_equipment_table(table.name):
            result = self._equipment_service().delete_rows(table.name, normalized)
        elif self._is_operational_checklist_table(table.name):
            if self.cache is None:
                raise AppSheetError("Cache local do Terminal não está disponível.")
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
        if is_eliminated_terminal_table(table_name):
            return []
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

        if force_remote and not can_sync_remote_table(table_name):
            if self.cache is not None and is_active_terminal_table(table_name):
                if search_text.strip():
                    return self.cache.search_rows(table_name, search_text.strip(), limit=limit)
                return self.cache.list_rows(table_name, limit=limit)
            raise AppSheetError(
                f"Tabela '{table_name}' nao aceita sincronizacao remota legado."
            )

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
            meta = self.cache.get_meta(table_name) or {}
            cached_count = int(meta.get("row_count") or 0)
            if cached_count > 0:
                return self.cache.list_rows(table_name, limit=limit)

        # Estoque Atual: projecao sob demanda a partir de Lotes Operacionais.
        # Evita rewrite de dezenas de milhares de linhas no cache a cada abertura.
        if table_name == ESTOQUE_ATUAL_TABLE and not force_rebuild:
            lots = self._load_rows(
                "Lotes Operacionais",
                limit=limit,
                force_remote=False,
            )
            rows = build_estoque_atual_rows(lambda _name: lots)
            if limit is not None:
                return rows[: int(limit)]
            return rows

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
                return self._load_rows(name, limit=5000, force_remote=False)
            except Exception:
                return []

        if table_name == ESTOQUE_ATUAL_TABLE:
            return build_estoque_atual_rows(provider)
        if table_name == EVENTOS_LOTE_TABLE:
            return build_eventos_lote_rows(provider)
        if table_name == NOTAS_FISCAIS_TABLE:
            return build_notas_fiscais_rows(provider)
        if table_name == LOTES_OPERACIONAIS_TABLE:
            return build_lotes_operacionais_rows(provider)
        if table_name == LOTES_NOTAS_FISCAIS_TABLE:
            return build_lote_notas_fiscais_rows(provider)
        if table_name == TRANSPORTES_TERMINAL_TABLE:
            return build_transportes_terminal_rows(provider)
        if table_name == CHECKLIST_NORMALIZADO_TABLE:
            return build_checklist_normalizado_rows(provider)
        if table_name == HOMOLOGACAO_TERMINAL_TABLE:
            return build_homologacao_terminal_rows(provider)
        if table_name == REQUISITOS_AMB2026_TERMINAL_TABLE:
            return build_requisitos_amb2026_terminal_rows()
        if table_name == OPERADORES_ATIVOS_TABLE:
            return build_operadores_ativos_rows(provider)
        if table_name == MATERIAIS_EM_TRANSITO_TABLE:
            return build_materiais_em_transito_rows(provider)
        if table_name == INVENTARIO_ROTATIVO_TABLE:
            cached: list[dict[str, Any]] = []
            if self.cache is not None and self.cache.has_table(table_name):
                cached = self.cache.list_rows(table_name, limit=5000)

            def inventario_provider(name: str) -> list[dict[str, Any]]:
                if name == INVENTARIO_ROTATIVO_TABLE:
                    return cached
                return provider(name)

            return build_inventario_rotativo_rows(inventario_provider)
        if table_name == RECONCILIACAO_SAP_TABLE:
            return build_reconciliacao_sap_rows(
                provider,
                sap_settings=self._sap_settings(),
            )
        if table_name == SAP_FIORI_OPERACOES_TABLE:
            return build_sap_fiori_operacoes_rows(sap_settings=self._sap_settings())
        if table_name == EQUIPAMENTOS_INDICADORES_TABLE:
            return build_equipamentos_indicadores_rows(provider)
        if table_name == ALERTAS_PREVENTIVA_TABLE:
            return build_alertas_preventiva_rows(provider)
        if table_name == PECAS_CRITICAS_ALERTAS_TABLE:
            return build_pecas_criticas_alertas_rows(provider)
        if table_name in AMB_SHELL_TABLES:
            return build_amb_shell_rows(table_name)
        return []

    def _sap_settings(self) -> dict[str, Any]:
        for source in (
            getattr(self, "config", None),
            getattr(self.equipment_service, "config", None) if self.equipment_service else None,
            getattr(self.client, "config", None),
        ):
            if isinstance(source, dict):
                return dict(source.get("sap_terminal_api") or {})
        return {}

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

    @staticmethod
    def _is_local_cache_table(table_name: str) -> bool:
        return table_name in LOCAL_CACHE_TABLES

    def _equipment_service(self) -> Any:
        if self.equipment_service is None:
            raise AppSheetError("Governanca de equipamentos nao configurada no TerminalService.")
        return self.equipment_service

    def _fetch_equipment_rows(self, table_name: str) -> list[dict[str, Any]]:
        rows = self._equipment_service().find_rows(table_name)
        return list(rows or [])

    def _build_selector(self, table_name: str, *, limit: int) -> str:
        quoted_name = table_name
        if " " in table_name or any(ord(char) > 127 for char in table_name):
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
                "LoteId",
                "LoteNotaFiscalId",
                "LoteTransporteId",
                "AnomaliaId",
                "ImagemAnomaliaId",
                "ReclassificacaoId",
                "Lotes",
                "LoteColetado",
                "LoteRef",
                "Transporte",
                "Transportes",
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
        finder = getattr(self.cache, "find_rows_by_keys", None)
        if callable(finder):
            try:
                keys = [self._extract_keys(table, row) for row in payload_rows]
                found = finder(table.name, keys) or []
                return [
                    self._find_matching_row(table, found, row) for row in payload_rows
                ]
            except Exception:
                pass
        try:
            cached = self.cache.list_rows(table.name, limit=max(len(payload_rows) * 20, 200))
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
        for column in (
            "_Id",
            "Row Id",
            "Key",
            "Chave",
            "LoteId",
            "LoteNotaFiscalId",
            "AnomaliaId",
            "ImagemAnomaliaId",
            "ReclassificacaoId",
            "Lotes",
            "Transporte",
        ):
            value = row.get(column)
            if value not in (None, ""):
                return str(value)
        return ""

    @staticmethod
    def _apply_nota_fiscal_id_from_chave(payload: dict[str, Any]) -> None:
        """Usa a chave de acesso da NF-e como NotaFiscalId para evitar duplicatas."""
        chave = "".join(char for char in str(payload.get("ChaveAcesso") or "") if char.isdigit())
        if len(chave) != 44:
            return
        payload["ChaveAcesso"] = chave
        if not str(payload.get("NotaFiscalId") or "").strip():
            payload["NotaFiscalId"] = chave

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
