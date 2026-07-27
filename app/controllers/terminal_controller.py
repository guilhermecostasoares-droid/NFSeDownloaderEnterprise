from datetime import date, datetime, timedelta

from app.controllers.base_controller import BaseController
from app.controllers.terminal_schedule_mixin import TerminalScheduleMixin
from app.repositories.appsheet_cache_repository import AppSheetCacheRepository
from app.services.appsheet.appsheet_manifest import get_manifest
from app.services.appsheet.formula_engine import FormulaEngine
from app.services.appsheet.lotes_operacionais import _lote_id_from_lote as lotes_lote_id_from_lote
from app.services.appsheet.schedule_service import SCHEDULE_SOURCES, parse_appsheet_datetime
from app.services.appsheet.terminal_backend import (
    build_terminal_cache,
    build_terminal_client,
    is_terminal_configured,
    resolve_backend_name,
)
from app.services.appsheet.terminal_service import TerminalService
from app.services.appsheet.window_schedule_service import (
    WindowScheduleService,
    build_default_window_rows,
    parse_window_datetime,
)
from app.services.expedire_input_service import ExpedireInputService
from app.services.transport_photo_service import TransportPhotoService

SCHEDULE_TABLES = [source.table for source in SCHEDULE_SOURCES]
WARMUP_CADASTRO_TABLES = (
    "Clientes",
    "Produtos",
    "Transportadores",
    "Motoristas",
    "Users",
    "Operadores Ativos",
    "Veiculos",
)


def _dedupe_rows(rows: list[dict]) -> list[dict]:
    seen: set[str] = set()
    result: list[dict] = []
    for row in rows:
        key = str(
            row.get("NotaFiscalId")
            or row.get("TransporteId")
            or row.get("ColetaId")
            or row.get("Row Id")
            or row.get("Chave")
            or row.get("Lote")
            or row.get("Lotes")
            or id(row)
        )
        if key in seen:
            continue
        seen.add(key)
        result.append(row)
    return result


class TerminalController(TerminalScheduleMixin, BaseController):
    """Controller do módulo Terminal sobre SQLite local."""

    def __init__(self, container):
        super().__init__(container)
        self._service = None
        self._cache = None
        self._client = None
        self._formula_engine = None
        self._input_service = None
        self._sap_lotes_import_service = None
        self._ref_options_cache = {}

    @property
    def manifest(self):
        return get_manifest()

    @property
    def cache(self):
        if self._cache is None:
            self._cache = build_terminal_cache(
                self.config,
                database=self.container.database,
            )
        return self._cache

    @property
    def service(self) -> TerminalService:
        if self._service is None:
            self._service = TerminalService(
                self._build_client(),
                self.manifest,
                cache=self.cache,
                equipment_service=self.container.equipment_governance_service,
                audit_service=self.container.audit_service,
                event_bus=self.container.event_bus,
                config=self.config,
            )
        return self._service

    @property
    def formula_engine(self) -> FormulaEngine:
        if self._formula_engine is None:
            self._formula_engine = FormulaEngine(
                lambda table_name, search_text="", limit=200: self.service.fetch_rows(
                    table_name,
                    limit=limit,
                    search_text=search_text or "",
                )
            )
        return self._formula_engine

    @property
    def input_service(self) -> ExpedireInputService:
        if self._input_service is None:
            self._input_service = ExpedireInputService(self.service)
        return self._input_service

    def input_specs(self):
        return self.input_service.list_specs()

    def input_template_path(self, template_id: str):
        return self.input_service.template_path(template_id)

    def copy_input_template(self, template_id: str, destination):
        return self.input_service.copy_template(template_id, destination)

    def import_input_workbook(self, template_id: str, workbook_path):
        return self.input_service.import_workbook(template_id, workbook_path)

    @property
    def sap_lotes_import_service(self):
        if self._sap_lotes_import_service is None:
            from app.services.sap_lotes_spreadsheet_import_service import (
                SapLotesSpreadsheetImportService,
            )

            self._sap_lotes_import_service = SapLotesSpreadsheetImportService(self.service)
        return self._sap_lotes_import_service

    def import_sap_lotes_spreadsheet(
        self,
        workbook_path,
        *,
        transport: dict | None = None,
    ) -> dict:
        """Importa planilha SAP (Registros) para Lotes Operacionais e Transportes do Lote."""
        result = self.sap_lotes_import_service.import_workbook(
            workbook_path,
            transport_record=transport,
        )
        try:
            self.service.fetch_rows("Estoque Atual", force_remote=True, limit=None)
        except Exception:
            pass
        payload = result.as_dict()
        if transport:
            payload["transport"] = transport
            try:
                refreshed = self.service.find_transport(transport, enrich=True)
                if refreshed:
                    payload["transport"] = refreshed
            except Exception:
                pass
        return payload

    def link_sap_imported_lots_to_transport(self, transport: dict) -> list[dict]:
        """Ao criar descarga, vincula lotes ja importados com o mesmo NumeroTransporteSap."""
        return self.sap_lotes_import_service.link_lotes_for_transport(transport)

    def refresh_lotes_tem_entrada(self, lotes: set[str] | None = None) -> int:
        return self.sap_lotes_import_service.refresh_tem_entrada(lotes)

    def refresh_lotes_nomes_clientes(self, lotes: set[str] | None = None) -> int:
        """Atualiza NomeCliente dos lotes via Clientes.Armazenagem1."""
        return self.sap_lotes_import_service.refresh_nomes_clientes(lotes)

    def refresh_lotes_status_fiscal(self, lotes: set[str] | None = None) -> int:
        """Recalcula StatusFiscal AG/RE (ARMAZEM TSGJML) e limpa TipoEstoque."""
        return self.sap_lotes_import_service.refresh_status_fiscal(lotes)

    def backend_name(self) -> str:
        return resolve_backend_name(self.config)

    def _build_client(self):
        if self._client is not None:
            return self._client
        self._client = build_terminal_client(
            self.config,
            database=self.container.database,
            cache=self.cache,
        )
        return self._client

    def is_configured(self) -> bool:
        return is_terminal_configured(self.config)

    def list_domains(self):
        return self.service.list_domains()

    def tables_for_domain(self, domain_id: str):
        return self.service.tables_for_domain(domain_id)

    def get_table(self, table_name: str):
        return self.service.get_table(table_name)

    def cache_meta(self, table_name: str):
        return self.service.cache_meta(table_name)

    def has_local_data(self, table_name: str) -> bool:
        return self.service.has_local_data(table_name)

    def fetch_rows(
        self,
        table_name: str,
        *,
        limit: int | None = None,
        offset: int = 0,
        search_text: str = "",
        column_filters=None,
        query_filters=None,
        force_remote: bool = False,
    ):
        return self.service.fetch_rows(
            table_name,
            limit=limit,
            offset=offset,
            search_text=search_text,
            column_filters=column_filters,
            query_filters=query_filters,
            force_remote=force_remote,
        )

    def sync_table(self, table_name: str):
        return self.service.sync_table(table_name)

    def sync_schedule_tables(self):
        # As tabelas de cadastro são pequenas e garantem labels legíveis na agenda.
        tables = list(SCHEDULE_TABLES) + [
            "Clientes",
            "Transportadores",
            "Motoristas",
            "Users",
            "Operadores Ativos",
            "Veiculos",
        ]
        return self.service.sync_tables(tables)

    def warmup_startup(self, progress=None) -> dict:
        """Aquecimento leve pós-login: Neon + cadastros + agenda do dia."""

        def report(percent: int, message: str):
            if callable(progress):
                progress(int(percent), str(message))

        report(5, "Conectando ao Neon…")
        # Abre conexão e valida catálogo sem sync remoto pesado.
        try:
            self.cache.has_table("Users")
        except Exception:
            pass

        report(15, "Carregando cadastros…")
        loaded: list[str] = []
        total = len(WARMUP_CADASTRO_TABLES)
        for index, table_name in enumerate(WARMUP_CADASTRO_TABLES):
            try:
                self.fetch_rows(table_name, limit=500)
                loaded.append(table_name)
            except Exception:
                pass
            pct = 15 + int(45 * (index + 1) / max(total, 1))
            report(pct, f"Cadastro: {table_name}")

        report(65, "Preparando filtros de estoque…")
        try:
            self.inventory_filter_options(force=True)
        except Exception:
            pass

        report(80, "Carregando agenda do dia…")
        schedule_count = 0
        try:
            schedule = self.fetch_schedule("day", date.today(), sync_remote=False)
            events = {}
            if isinstance(schedule, dict):
                events = schedule.get("events_by_source") or {}
            schedule_count = sum(len(items or []) for items in events.values())
        except Exception:
            schedule = None

        report(100, "Pronto")
        return {
            "cadastros": loaded,
            "schedule_count": schedule_count,
            "schedule": schedule,
        }

    def ensure_related_tables(self, table_name: str):
        """Garante cache das tabelas filhas usadas nas abas Related do detalhe."""
        return self.service.ensure_related_tables(table_name)

    def sync_transport_detail(self, transport: dict):
        self.service.sync_transport_detail(transport)
        return self.service.find_transport(transport)

    def find_related(self, reference, source_record, *, limit: int = 1000):
        target = getattr(reference, "target_table", "") or ""
        label = str(getattr(reference, "label", "") or "")
        if getattr(reference, "resolve_lote_transports", False):
            return self.transports_for_lote(source_record or {})[: int(limit)]
        if (
            getattr(reference, "reverse", False)
            and target in {"Transportes do Lote", "Lotes Operacionais"}
            and label == "Lotes do transporte"
            and self._first_value(
                source_record or {},
                "TransporteId",
                "NumeroTransporte",
                "Transporte",
            )
        ):
            # Vinculo M:N: retorna Lotes Operacionais ligados ao transporte.
            lots = self.allocated_lots_for_transport(source_record or {})
            return list(lots or [])[: int(limit)]
        return self.service.find_related(reference, source_record, limit=limit)

    def _rows_by_values(
        self,
        table_name: str,
        columns: tuple[str, ...] | list[str],
        values,
        *,
        limit: int = 1000,
    ) -> list[dict]:
        """Busca pontual por chave — evita fetch_rows(limit=None) em tabelas grandes."""
        needles = {
            self._normalize_ref(value)
            for value in (values or [])
            if self._normalize_ref(value) and self._normalize_ref(value) != "0"
        }
        search_needles = {
            self._normalize_ref(value): str(value or "").strip()
            for value in (values or [])
            if self._normalize_ref(value) and self._normalize_ref(value) != "0"
        }
        if not needles or not columns:
            return []

        matcher = getattr(self.service, "_rows_matching_values", None)
        if callable(matcher):
            try:
                rows = matcher(table_name, tuple(columns), needles, limit=limit)
            except Exception:
                rows = None
            # Exige list[dict] real — MagicMock do service nos testes e truthy e vazio.
            if isinstance(rows, list) and rows and isinstance(rows[0], dict):
                return list(rows)

        # Fallback (testes / cache sem find_rows_by_values): search por needle.
        result: list[dict] = []
        seen: set[str] = set()
        for needle in sorted(needles, key=len, reverse=True):
            try:
                rows = self.fetch_rows(
                    table_name,
                    limit=limit,
                    search_text=search_needles.get(needle) or needle,
                ) or []
            except Exception:
                rows = []
            for row in rows:
                row_id = self._normalize_ref(
                    self._first_value(
                        row,
                        "LoteTransporteId",
                        "TransporteId",
                        "EventoId",
                        "Lote",
                        "LoteId",
                        "_Id",
                        "Row Id",
                    )
                    or id(row)
                )
                if row_id in seen:
                    continue
                seen.add(row_id)
                result.append(dict(row))
                if len(result) >= int(limit):
                    return result
        return result

    def transports_for_lote(self, lot: dict | None) -> list[dict]:
        """Transportes ligados ao lote via junção Transportes do Lote."""
        if not lot:
            return []
        lote_keys = {
            self._normalize_ref(value)
            for value in (
                lot.get("Lote"),
                lot.get("Lotes"),
                lot.get("LoteId"),
                lot.get("LoteOriginal"),
            )
            if self._normalize_ref(value)
        }
        if not lote_keys:
            return []

        from app.services.appsheet.lotes_operacionais import LOTES_TRANSPORTES_TABLE

        links = self._rows_by_values(
            LOTES_TRANSPORTES_TABLE,
            ("Lote", "LoteId", "Lotes"),
            lote_keys,
            limit=500,
        )

        transport_refs: set[str] = set()
        for link in links:
            link_lote = self._normalize_ref(
                self._first_value(link, "LoteId", "Lote", "Lotes")
            )
            if link_lote not in lote_keys:
                continue
            for value in (
                link.get("TransporteId"),
                link.get("NumeroTransporte"),
            ):
                norm = self._normalize_ref(value)
                if norm and norm != "0":
                    transport_refs.add(norm)
            link_id = str(link.get("LoteTransporteId") or "")
            if "|" in link_id:
                tail = self._normalize_ref(link_id.rsplit("|", 1)[-1])
                if tail and tail != "0":
                    transport_refs.add(tail)

        for value in (
            lot.get("TransporteId"),
            lot.get("NumeroTransporte"),
            lot.get("NumeroTransporteSap"),
            lot.get("Transporte"),
        ):
            digits = "".join(char for char in str(value or "") if char.isdigit())
            norm = self._normalize_ref(value)
            if digits:
                transport_refs.add(self._normalize_ref(digits))
            if norm and norm != "0":
                transport_refs.add(norm)

        if not transport_refs:
            return []

        transports = self._rows_by_values(
            "Transportes",
            ("TransporteId", "NumeroTransporte", "Transporte", "IdLegado"),
            transport_refs,
            limit=max(len(transport_refs) * 3, 50),
        )

        result: list[dict] = []
        seen: set[str] = set()
        for row in transports:
            candidates = {
                self._normalize_ref(value)
                for value in (
                    row.get("TransporteId"),
                    row.get("NumeroTransporte"),
                    row.get("Transporte"),
                    row.get("IdLegado"),
                )
                if self._normalize_ref(value)
            }
            number = "".join(
                char
                for char in str(row.get("NumeroTransporte") or row.get("Transporte") or "")
                if char.isdigit()
            )
            if number:
                candidates.add(self._normalize_ref(number))
            if not (candidates & transport_refs):
                continue
            key = self._normalize_ref(
                row.get("TransporteId") or row.get("NumeroTransporte") or id(row)
            )
            if not key or key in seen:
                continue
            seen.add(key)
            result.append(dict(row))
        return result

    def display_record(self, table_name: str, record: dict):
        return self.service.enrich_record(table_name, record)

    def references_for(self, table_name: str):
        return self.service.references_for(table_name)

    def filter_columns_for(self, table_name: str):
        return self.service.filter_columns_for(table_name)

    def inventory_filter_options(self, *, force: bool = False) -> dict:
        return self.service.inventory_filter_options(force=force)

    def inventory_filter_options_cached(self) -> dict | None:
        return self.service.inventory_filter_options_cached()

    def advanced_filter_options(self, table_name: str, *, force: bool = False) -> dict:
        return self.service.advanced_filter_options(table_name, force=force)

    def advanced_filter_options_cached(self, table_name: str) -> dict | None:
        return self.service.advanced_filter_options_cached(table_name)

    def prepare_new_row(self, table_name: str, values=None):
        from app.services.appsheet.default_values import apply_initial_defaults

        prepared = self.service.prepare_new_row(table_name, values)
        table = self.get_table(table_name)
        current_user = self.config.get("current_user", {}) if hasattr(self.config, "get") else {}
        if table is not None:
            prepared = apply_initial_defaults(table, prepared, current_user)
        return self.formula_engine.apply(table_name, prepared)

    def apply_formulas(self, table_name: str, values, *, changed_column=None):
        return self.formula_engine.apply(
            table_name, values, changed_column=changed_column
        )

    def ref_options(self, target_table: str, target_column: str, *, limit: int = 500):
        """Opções para combo Ref: [{key, label}, ...]."""
        cache_key = (target_table, target_column, int(limit))
        if cache_key in self._ref_options_cache:
            return [dict(item) for item in self._ref_options_cache[cache_key]]
        rows = self.service.fetch_rows(target_table, limit=limit)
        options = []
        seen = set()
        label_candidates = (
            "Nome",
            "CLIENTE",
            "Placa",
            "Descrição",
            "Nome Cliente",
            "NF",
            "Transporte",
            "Lotes",
            "Status",
            target_column,
        )
        if target_table == "Transportes":
            label_candidates = (
                "NumeroTransporte",
                "Transporte",
                "TransporteId",
                target_column,
            )
        elif target_table == "Agendamentos":
            label_candidates = (
                "DataAgendada",
                "InicioPrevisto",
                "Data/Hora",
                "Data prevista",
                "AgendamentoId",
                target_column,
            )
        for row in rows:
            key = str(row.get(target_column) or "").strip()
            if not key or key in seen:
                continue
            seen.add(key)
            label = key
            for candidate in label_candidates:
                extra = str(row.get(candidate) or "").strip()
                if extra and candidate != target_column:
                    label = extra
                    break
            options.append({"key": key, "label": label})
            if len(options) >= limit:
                break
        options.sort(
            key=lambda item: str(item.get("label") or item.get("key") or "").casefold()
        )
        self._ref_options_cache[cache_key] = tuple(dict(item) for item in options)
        return options

    def related_initial_values(self, target_table: str, parent_record: dict) -> dict:
        now = datetime.now().isoformat(timespec="seconds")
        table = self.get_table(target_table)
        transport_id = str(parent_record.get("TransporteId") or "").strip()
        operation = str(parent_record.get("TipoOperacao") or "").strip()
        programacao_key = self._programacao_key(parent_record)
        values = {}

        def put(column: str, value):
            if table is not None and table.column(column) is None:
                return
            if value not in (None, ""):
                values[column] = value

        put("TransporteId", transport_id)
        put("TipoOperacao", operation)
        put("DataHora", now)
        put("InicioVigencia", now)
        put("Status", "Atual" if target_table in {"TransporteMotoristas", "TransporteVeiculos"} else "Aberto")
        put("Transportadora", parent_record.get("Transportadora"))
        put("Responsavel", self._current_user_value("Nome", "CPF", "Email"))
        put("ResponsavelId", self._current_user_value("CPF", "Email", "Nome"))
        put("UsuarioId", self._current_user_value("CPF", "Email", "Nome"))
        put("OperadorId", self._current_user_value("CPF", "Email", "Nome"))

        if target_table == "Prioridades Materiais" and programacao_key:
            put("Programação", programacao_key)
            put("Data Prevista", parent_record.get("Data de Carregamento"))
            put("Status", "Pendente")
            put("Quantidade Separada", "0")
            put("Quantidade Atendida", "0")
        elif target_table == "Transportes" and programacao_key:
            put("TipoOperacao", "Carregamento")
            put("Status", "Em montagem")
            put("Destino", self._programacao_destino_value(parent_record))
            put("DataPrevista", parent_record.get("Data de Carregamento"))
            put("Observacoes", f"Programação: {programacao_key}")
            put("Cor Etiqueta Marcação", "Amarelo")
            put("ResponsavelId", self._current_user_value("CPF", "Email", "Nome"))
        elif target_table == "TransporteMotoristas":
            motorista_id = (
                parent_record.get("MotoristaAtualId")
                or parent_record.get("MotoristaId")
                or parent_record.get("Motorista")
            )
            put("MotoristaId", motorista_id)
            motorista = self._find_cadastro_row("Motoristas", "CPF", motorista_id)
            put("NomeMotorista", motorista.get("Nome") or parent_record.get("NomeMotorista"))
            put("DocumentoMotorista", motorista.get("CPF") or motorista_id)
            put("CNHMotorista", motorista.get("CNH") or parent_record.get("CNHMotorista"))
            put("TipoVinculo", "Operacional")
        elif target_table == "TransporteVeiculos":
            veiculo_id = (
                parent_record.get("VeiculoCavaloAtualId")
                or parent_record.get("VeiculoCarreta1AtualId")
                or parent_record.get("VeiculoCarreta2AtualId")
                or parent_record.get("VeiculoId")
            )
            put("VeiculoId", veiculo_id)
            veiculo = self._find_cadastro_row("Veiculos", "VeiculoId", veiculo_id)
            put("Placa", veiculo.get("Placa") or veiculo_id)
            put("TipoVeiculo", veiculo.get("TipoVeiculo"))
            put("Posicao", "Cavalo" if veiculo_id == parent_record.get("VeiculoCavaloAtualId") else "Carreta")
        elif target_table == "Agendamentos":
            scheduled = parent_record.get("DataAgendamento") or parent_record.get("DataPrevista")
            put("DataAgendada", scheduled)
            put("InicioPrevisto", scheduled)
            put("Status", "Aguardando Motorista")
            put("ResponsavelAgendamentoId", self._current_user_value("CPF", "Email", "Nome"))
        elif target_table == "AgendamentoEventos":
            put("AgendamentoId", parent_record.get("AgendamentoId"))
            put("DataHora", now)
            put("ResponsavelId", self._current_user_value("CPF", "Email", "Nome"))
            put("StatusAnterior", parent_record.get("Status"))
        elif target_table == "Imagens":
            put("EventoId", parent_record.get("EventoId"))
            put("SapRef", parent_record.get("SapRef") or parent_record.get("Row Id"))
            put("Lote", parent_record.get("Lote"))
            put(
                "LoteId",
                parent_record.get("LoteId")
                or self._lote_id_from_lote(parent_record.get("Lote")),
            )
            put(
                "TipoEvento",
                parent_record.get("Tipo Evento")
                or parent_record.get("TipoEvento")
                or "Anomalia",
            )
            put("DataHora", datetime.now().strftime("%d/%m/%Y %H:%M:%S"))
        return values

    def _current_user_value(self, *keys: str) -> str:
        current_user = self.config.get("current_user", {}) if hasattr(self.config, "get") else {}
        for key in keys:
            value = str(current_user.get(key) or "").strip()
            if value:
                return value
        return ""

    def _find_cadastro_row(self, table_name: str, key_column: str, value) -> dict:
        needle = str(value or "").strip()
        if not needle:
            return {}
        try:
            rows = self.service.fetch_rows(table_name, limit=10, search_text=needle)
        except Exception:
            return {}
        for row in rows:
            if str(row.get(key_column) or "").strip() == needle:
                return row
        return rows[0] if rows else {}

    def _cadastro_options(
        self,
        table_name: str,
        *,
        key_columns: tuple[str, ...],
        label_columns: tuple[str, ...],
    ) -> list[dict]:
        try:
            rows = self.fetch_rows(table_name, limit=2000)
        except Exception:
            return []
        options = []
        seen = set()
        for row in rows:
            key = ""
            for column in key_columns:
                key = str(row.get(column) or "").strip()
                if key:
                    break
            if not key or key in seen:
                continue
            seen.add(key)
            label_parts = []
            for column in label_columns:
                value = str(row.get(column) or "").strip()
                if value and value not in label_parts:
                    label_parts.append(value)
            label = " — ".join(label_parts) if label_parts else key
            options.append({"key": key, "label": label, "row": dict(row)})
        options.sort(key=lambda item: str(item.get("label") or item.get("key") or "").casefold())
        return options

    def _resolve_option_key(self, options: list[dict], typed: str) -> str:
        text = str(typed or "").strip()
        if not text:
            return ""
        normalized = self._normalize_ref(text)
        for item in options:
            key = str(item.get("key") or "").strip()
            label = str(item.get("label") or "").strip()
            if self._normalize_ref(key) == normalized or self._normalize_ref(label) == normalized:
                return key
            if normalized and (
                normalized in self._normalize_ref(label) or normalized in self._normalize_ref(key)
            ):
                return key
        return ""

    def _resolve_transportadora_key(self, value: str) -> str:
        text = str(value or "").strip()
        if not text:
            return ""
        options = self.transportadora_options()
        resolved = self._resolve_option_key(options, text)
        if resolved:
            return resolved
        # Aceita CNPJ/nome digitado mesmo sem match exato de label.
        digits = self._digits(text)
        for item in options:
            row = item.get("row") or {}
            if digits and self._digits(row.get("CNPJ26") or row.get("CNPJ")) == digits:
                return str(item.get("key") or "").strip()
            if self._normalize_ref(row.get("Nome")) == self._normalize_ref(text):
                return str(item.get("key") or "").strip()
        return text

    def _resolve_motorista_key(self, value: str) -> str:
        text = str(value or "").strip()
        if not text:
            return ""
        return self._resolve_option_key(self.motorista_options(), text) or text

    def _resolve_veiculo_key(self, value: str) -> str:
        text = str(value or "").strip()
        if not text:
            return ""
        options = self.veiculo_options()
        resolved = self._resolve_option_key(options, text)
        if resolved:
            return resolved
        plate = self._normalize_plate(text)
        for item in options:
            row = item.get("row") or {}
            if self._normalize_plate(row.get("Placa") or row.get("VeiculoId")) == plate:
                return str(item.get("key") or row.get("VeiculoId") or row.get("Placa") or "").strip()
        return ""

    def _transport_has_appointment(self, transport: dict) -> bool:
        transport_id = str(transport.get("TransporteId") or "").strip()
        if not transport_id:
            return False
        refs = self._transport_reference_set([transport])
        rows = self._rows_by_values(
            "Agendamentos",
            ("TransporteId", "Transporte"),
            refs or {self._normalize_ref(transport_id)},
            limit=50,
        )
        for row in rows:
            if self._normalize_ref(row.get("TransporteId")) in refs:
                return True
            if self._normalize_ref(row.get("Transporte")) in refs:
                return True
        return False

    def _upsert_transport_motorista(self, transport: dict, motorista_id: str) -> None:
        transport_id = str(transport.get("TransporteId") or "").strip()
        if not transport_id or not motorista_id:
            return
        motorista = self._find_cadastro_row("Motoristas", "CPF", motorista_id)
        if not motorista:
            for option in self.motorista_options():
                if self._normalize_ref(option.get("key")) == self._normalize_ref(motorista_id):
                    motorista = option.get("row") or {}
                    break
        now = datetime.now().isoformat(timespec="seconds")
        row = self.prepare_new_row(
            "TransporteMotoristas",
            {
                "TransporteId": transport_id,
                "MotoristaId": motorista_id,
                "NomeMotorista": motorista.get("Nome") or "",
                "DocumentoMotorista": motorista.get("CPF") or motorista_id,
                "CNHMotorista": motorista.get("CNH") or "",
                "TipoVinculo": "Operacional",
                "InicioVigencia": now,
                "Status": "Atual",
                "CriadoEm": now,
                "ResponsavelId": self._current_user_value("CPF", "Email", "Nome"),
            },
        )
        self.add_rows("TransporteMotoristas", [row])

    def add_rows(self, table_name: str, rows):
        return self.service.add_rows(table_name, rows)

    def create_discharge_transport(
        self,
        transport_number: str,
        trailer_plate: str,
        trailer2_plate: str = "",
    ):
        number = "".join(char for char in str(transport_number or "") if char.isdigit())
        if not number:
            raise ValueError("Informe o numero do transporte de descarga.")
        trailer = self._normalize_plate(trailer_plate)
        trailer2 = self._normalize_plate(trailer2_plate)
        if not trailer:
            raise ValueError("Informe a placa da carreta principal.")
        row = self.prepare_new_row(
            "Transportes",
            {
                "TipoOperacao": "Descarga",
                "NumeroTransporte": number,
                "Status": "Aguardando NF-e",
                "Destino": "25284506000443",
            },
        )
        result = self.add_rows("Transportes", [row])
        transport = (result or [row])[0]
        self._create_vehicle_history(
            transport,
            [
                ("Carreta 1", trailer),
                ("Carreta 2", trailer2),
            ],
        )
        transport = self._assign_discharge_fleet_from_trailer(
            transport,
            trailer_plate=trailer,
            trailer2_plate=trailer2,
        )
        self.link_sap_imported_lots_to_transport(transport)
        return transport

    def _motorista_cavalo_plate(self, row: dict) -> str:
        return self._normalize_plate(
            row.get("Cavalo Atual")
            or row.get("CavaloAtual")
            or row.get("cavalo_atual")
        )

    def _find_motorista_by_carreta(self, plate: str) -> dict:
        plate_norm = self._normalize_plate(plate)
        if not plate_norm:
            return {}
        try:
            drivers = self.fetch_rows("Motoristas", limit=500, search_text=plate_norm)
        except Exception:
            drivers = []
        for row in drivers or []:
            current = self._normalize_plate(
                row.get("Carreta Atual")
                or row.get("CarretaAtual")
                or row.get("carreta_atual")
            )
            future = self._normalize_plate(
                row.get("Carreta Operante") or row.get("carreta_operante")
            )
            if plate_norm in {current, future}:
                return dict(row)
        return {}

    def _vehicle_key_for_plate(self, plate: str) -> str:
        plate_norm = self._normalize_plate(plate)
        if not plate_norm:
            return ""
        return self._resolve_veiculo_key(plate_norm) or plate_norm

    def _assign_discharge_fleet_from_trailer(
        self,
        transport: dict,
        *,
        trailer_plate: str,
        trailer2_plate: str = "",
    ) -> dict:
        """Resolve motorista/cavalo via Motoristas[Carreta Atual] e grava historico."""
        trailer = self._normalize_plate(trailer_plate)
        trailer2 = self._normalize_plate(trailer2_plate)
        if not trailer:
            return transport

        driver = self._find_motorista_by_carreta(trailer)
        updated = dict(transport)
        carreta1_key = self._vehicle_key_for_plate(trailer)
        updated["VeiculoCarreta1AtualId"] = carreta1_key
        updated["VeiculoCarreta1Id"] = carreta1_key
        if trailer2:
            carreta2_key = self._vehicle_key_for_plate(trailer2)
            updated["VeiculoCarreta2AtualId"] = carreta2_key
            updated["VeiculoCarreta2Id"] = carreta2_key

        if not driver:
            result = self.edit_rows("Transportes", [updated])
            return (result or [updated])[0]

        motorista_id = str(
            driver.get("CPF") or driver.get("MotoristaId") or driver.get("Motorista") or ""
        ).strip()
        horse = self._motorista_cavalo_plate(driver)
        if motorista_id:
            updated["MotoristaId"] = motorista_id
            updated["MotoristaAtualId"] = motorista_id
            updated["Nome Motorista"] = str(driver.get("Nome") or "").strip()
            self._upsert_transport_motorista(updated, motorista_id)

        vehicles: list[tuple[str, str]] = []
        if horse:
            horse_key = self._vehicle_key_for_plate(horse)
            updated["VeiculoCavaloAtualId"] = horse_key
            updated["VeiculoCavaloId"] = horse_key
            vehicles.append(("Cavalo", horse_key))
        if vehicles:
            self._create_vehicle_history(updated, vehicles)

        result = self.edit_rows("Transportes", [updated])
        return (result or [updated])[0]

    def create_transport(self, operation: str, transport_number: str):
        operation_value = str(operation or "").strip().title()
        if operation_value not in {"Descarga", "Carregamento"}:
            raise ValueError("Informe se o transporte sera descarga ou carregamento.")
        number = "".join(char for char in str(transport_number or "") if char.isdigit())
        if not number:
            raise ValueError("Informe o numero do transporte.")
        row = self.prepare_new_row(
            "Transportes",
            {
                "TipoOperacao": operation_value,
                "NumeroTransporte": number,
                "Status": "Aguardando Agendamento",
            },
        )
        result = self.add_rows("Transportes", [row])
        transport = (result or [row])[0]
        if operation_value == "Descarga":
            self.link_sap_imported_lots_to_transport(transport)
        return transport

    def create_programacao(
        self,
        *,
        cliente: str | list[str] | tuple[str, ...] | None,
        materials: list[dict],
        requested_date: date | datetime | str | None = None,
        source: str = "E-mail",
        fiori_id: str = "",
    ) -> dict:
        """Cria a programacao pai e os materiais solicitados como filhos."""
        cliente_value = self._format_client_list(cliente)
        if not cliente_value:
            raise ValueError("Informe ao menos um cliente da programacao.")
        if not materials:
            raise ValueError("Informe ao menos um material solicitado.")

        scheduled = self._format_date_only(requested_date or date.today())
        total = sum(self._to_float(item.get("quantidade") or item.get("Quantidade")) for item in materials)
        programacao = self.prepare_new_row(
            "Programações",
            {
                "Cliente": cliente_value,
                "Nome Cliente": cliente_value,
                "Data de Carregamento": scheduled,
                "Data de entrega": scheduled,
                "Data e Hora de Criação": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
                "Solicitante": self._current_user_value("Nome", "Email", "CPF"),
                "Situação": "Em montagem",
                "Color": "Laranja",
                "Quantidade Total": self._format_number(total),
                "Informações adiocionais": f"Origem: {source}; ID Fiori: {fiori_id}".strip("; "),
            },
        )
        created_programacao = (self.add_rows("Programações", [programacao]) or [programacao])[0]
        programacao_key = self._programacao_key(created_programacao)

        child_rows = []
        for item in materials:
            material = str(
                item.get("material")
                or item.get("Material")
                or item.get("codigo")
                or item.get("Código")
                or ""
            ).strip()
            if not material:
                raise ValueError("Todos os itens precisam ter material.")
            quantity = self._to_float(item.get("quantidade") or item.get("Quantidade"))
            child_rows.append(
                self.prepare_new_row(
                    "Prioridades Materiais",
                    {
                        "Programação": programacao_key,
                        "Material": material,
                        "Quantidade Solicitada": self._format_number(quantity),
                        "Quantidade Separada": "0",
                        "Quantidade Atendida": "0",
                        "Status": "Pendente",
                        "Status Fiscal": str(item.get("status_fiscal") or item.get("Status Fiscal") or ""),
                        "Tipo NF": str(item.get("tipo_nf") or item.get("Tipo NF") or ""),
                        "Data Prevista": scheduled,
                        "Info1": str(item.get("descricao") or item.get("Descrição") or ""),
                    },
                )
            )
        if child_rows:
            self.add_rows("Prioridades Materiais", child_rows)
        return created_programacao

    def create_loading_transport_for_programacao(
        self,
        programacao: dict,
        transport_number: str = "",
    ) -> dict:
        """Cria um transporte filho da programacao, ainda sem transportador."""
        programacao_key = self._programacao_key(programacao)
        number = "".join(char for char in str(transport_number or "") if char.isdigit())
        if not number:
            number = f"CARGA-{datetime.now().strftime('%Y%m%d%H%M%S')}"
        row = self.prepare_new_row(
            "Transportes",
            {
                "TipoOperacao": "Carregamento",
                "NumeroTransporte": number,
                "Status": "Em montagem",
                "Destino": self._programacao_destino_value(programacao),
                "Observacoes": f"Programação: {programacao_key}",
                "DataPrevista": self._first_value(programacao, "Data de Carregamento", "Data inicial"),
                "Cor Etiqueta Marcação": "Amarelo",
                "ResponsavelId": self._current_user_value("CPF", "Email", "Nome"),
            },
        )
        result = self.add_rows("Transportes", [row])
        return (result or [row])[0]

    def available_lots_for_programacao(
        self,
        programacao: dict,
        *,
        cliente: str | None = None,
        materials: list[str] | None = None,
        status_operacional: str = "",
        status_fiscal: str = "",
    ) -> list[dict]:
        """Lista lotes em estoque filtrados por cliente e materiais da programacao."""
        if materials is None:
            material_rows = self._programacao_materials(programacao)
            material_filter = {
                self._normalize_ref(row.get("Material"))
                for row in material_rows
                if self._normalize_ref(row.get("Material"))
            }
        else:
            material_filter = {
                self._normalize_ref(material)
                for material in materials
                if self._normalize_ref(material)
            }
        if cliente is None or str(cliente).strip() in {"", "(todos)"}:
            client_filter = {
                self._normalize_ref(value)
                for value in self._programacao_client_values(programacao)
                if self._normalize_ref(value)
            }
        else:
            client_filter = {self._normalize_ref(cliente)}
            client_filter.discard("")
        # Sem filtro de material/cliente nao varre o estoque inteiro.
        if not material_filter and not client_filter:
            return []
        rows = self._estoque_atual_inventory_rows(
            materials=material_filter or None,
            clients=client_filter or None,
        )
        lote_keys = {
            self._normalize_ref(self._first_value(row, "Lote", "Lotes"))
            for row in rows
            if self._normalize_ref(self._first_value(row, "Lote", "Lotes"))
        }
        allocated_keys, out_of_stock_keys = self._lot_availability_gates(lote_keys=lote_keys)
        result: list[dict] = []
        for row in rows:
            lote_key = self._normalize_ref(self._first_value(row, "Lote", "Lotes"))
            if lote_key and (lote_key in allocated_keys or lote_key in out_of_stock_keys):
                continue
            if self._is_lot_allocated(row):
                continue
            if client_filter:
                row_clients = {
                    self._normalize_ref(row.get("Cliente")),
                    self._normalize_ref(row.get("ClienteNF")),
                    self._normalize_ref(row.get("Destinatario")),
                    self._normalize_ref(row.get("NomeCliente")),
                    self._normalize_ref(row.get("Nome Cliente")),
                }
                row_clients.discard("")
                if not client_filter.intersection(row_clients):
                    continue
            row_materials = {
                self._normalize_ref(row.get("CodMaterial")),
                self._normalize_ref(row.get("Material")),
                self._normalize_ref(row.get("Produto")),
            }
            if material_filter and not material_filter.intersection(row_materials):
                continue
            if status_operacional and self._normalize_ref(
                self._lot_operational_status(row)
            ) != self._normalize_ref(status_operacional):
                continue
            if status_fiscal and self._normalize_ref(
                self._lot_fiscal_status(row)
            ) != self._normalize_ref(status_fiscal):
                continue
            result.append(dict(row))
        result.sort(key=self._lot_sort_key)
        return result

    def plan_loading_lot_removal(
        self,
        selected_lots: list[dict],
        inserted_lots: list[dict] | None = None,
    ) -> dict:
        """Aplica a regra AG/RE na retirada usando os lotes ja inseridos na carga."""
        pool = list(inserted_lots if inserted_lots is not None else selected_lots)
        return self.plan_loading_lot_allocation(selected_lots, available_lots=pool)

    def remove_lots_from_loading_transport(
        self,
        transport: dict,
        lots: list[dict],
        *,
        inserted_lots: list[dict] | None = None,
    ) -> dict:
        """Retira lotes da carga: apaga Separacao/MarcacaoFisica e vinculo M:N.

        RE remove todos os lotes da NF presentes na carga; AG remove so o selecionado.
        """
        transport_id = str(transport.get("TransporteId") or "").strip()
        if not transport_id:
            raise ValueError("Transporte sem identificador para remocao.")

        inserted_pool = list(inserted_lots or lots)
        # Garante que irmaos RE ja vinculados neste transporte entrem no plano.
        inserted_pool = self._enrich_inserted_pool_with_transport_links(
            transport,
            inserted_pool,
        )
        plan = self.plan_loading_lot_removal(lots, inserted_pool)
        target_lots = plan.get("lots") or list(lots)
        lot_match_keys: set[str] = set()
        for lot in target_lots:
            lot_match_keys.update(self._lot_match_keys(lot))
        if not lot_match_keys:
            return {
                "removed_count": 0,
                "deleted_events": 0,
                "deleted_links": 0,
                "weight": 0,
                "expanded_by_invoice": False,
                "transport": transport,
                "tracking": {},
                "lots": [],
            }

        refs = self._transport_reference_set([transport])
        events = self._events_for_loading_transport(transport)
        to_delete: list[dict] = []
        seen_event: set[str] = set()
        for event in events:
            if not self._event_matches_programacao_transport(event, refs):
                continue
            event_lot_keys = self._lot_match_keys(event)
            if not event_lot_keys.intersection(lot_match_keys):
                continue
            tipo = self._normalize_event_tipo(
                event.get("Tipo Evento") or event.get("TipoEvento")
            ).replace(" ", "")
            status = self._normalize_ref(event.get("Status"))
            if tipo not in {"separacao", "marcacaofisica"} and status not in {
                "alocado para carregamento",
                "localizado para embarque",
            }:
                continue
            event_id = str(
                event.get("EventoId")
                or event.get("_Id")
                or event.get("Row Id")
                or id(event)
            )
            if event_id in seen_event:
                continue
            seen_event.add(event_id)
            to_delete.append(event)

        if to_delete:
            self.delete_rows("Eventos do Lote", to_delete)

        deleted_links = self._delete_lote_transporte_links(transport, target_lots)

        updated_transport = self._update_loading_transport_summary(transport)
        tracking = self.refresh_programacao_tracking_for_transport(updated_transport)
        return {
            "removed_count": len(target_lots),
            "deleted_events": len(to_delete),
            "deleted_links": deleted_links,
            "weight": plan.get("weight") or self._sum_lot_weight(target_lots),
            "expanded_by_invoice": bool(plan.get("expanded_by_invoice")),
            "transport": updated_transport,
            "tracking": tracking,
            "lots": target_lots,
        }

    def _enrich_inserted_pool_with_transport_links(
        self,
        transport: dict,
        inserted_lots: list[dict],
    ) -> list[dict]:
        """Completa o pool de retirada com vinculos M:N ja gravados no transporte."""
        from app.services.appsheet.lotes_operacionais import LOTES_TRANSPORTES_TABLE

        pool = [dict(row) for row in inserted_lots]
        seen = {
            self._normalize_ref(self._first_value(row, "Lote", "Lotes", "LoteId"))
            for row in pool
            if self._normalize_ref(self._first_value(row, "Lote", "Lotes", "LoteId"))
        }
        refs = self._transport_reference_set([transport])
        links = self._rows_by_values(
            LOTES_TRANSPORTES_TABLE,
            ("TransporteId", "NumeroTransporte"),
            refs,
            limit=2000,
        )
        for link in links:
            link_refs = {
                self._normalize_ref(value)
                for value in (link.get("TransporteId"), link.get("NumeroTransporte"))
                if self._normalize_ref(value) and self._normalize_ref(value) != "0"
            }
            if refs and not (link_refs & refs):
                continue
            if self._normalize_ref(link.get("TipoOperacao")) == "descarga":
                continue
            lote = self._first_value(link, "Lote", "Lotes", "LoteId")
            lote_key = self._normalize_ref(lote)
            if not lote or lote_key in seen:
                continue
            seen.add(lote_key)
            pool.append(dict(link))
        return pool

    def _events_for_loading_transport(self, transport: dict) -> list[dict]:
        needles = {
            self._normalize_ref(transport.get(column))
            for column in ("TransporteId", "NumeroTransporte", "Transporte", "_Id", "Row Id")
            if self._normalize_ref(transport.get(column))
        }
        if not needles:
            return []
        return self._rows_by_values(
            "Eventos do Lote",
            ("Transporte", "TransporteId"),
            needles,
            limit=2000,
        )

    @classmethod
    def _lot_match_keys(cls, row: dict) -> set[str]:
        keys: set[str] = set()
        for column in ("Lote", "Lotes", "LoteId", "SapRef", "SapRefAtual"):
            raw = str(row.get(column) or "").strip()
            if not raw:
                continue
            normalized = cls._normalize_ref(raw)
            if normalized:
                keys.add(normalized)
            digits = cls._digits(raw)
            if digits:
                keys.add(digits)
                stripped = digits.lstrip("0") or "0"
                keys.add(stripped)
        return keys

    def plan_loading_lot_allocation(
        self,
        selected_lots: list[dict],
        available_lots: list[dict] | None = None,
    ) -> dict:
        """Aplica a regra AG/RE e retorna o conjunto efetivo de lotes.

        RE: todos os lotes da mesma NF (estoque + pool informado).
        AG: somente o lote selecionado.
        """
        pool = list(available_lots or [])
        by_key = {self._lot_key(row): dict(row) for row in pool if self._lot_key(row)}
        selected = [by_key.get(self._lot_key(row), dict(row)) for row in selected_lots]
        selected_keys = {self._lot_key(row) for row in selected if self._lot_key(row)}
        final: dict[str, dict] = {}
        expanded_by_invoice = False
        for row in selected:
            fiscal = self._lot_fiscal_code(row)
            if fiscal == "RE":
                siblings = self._lots_sharing_invoice(row, pool=pool)
                for sibling in siblings or [row]:
                    key = self._lot_key(sibling) or self._first_value(
                        sibling, "Lote", "Lotes", "LoteId"
                    )
                    if key:
                        final[str(key)] = dict(sibling)
                expanded_by_invoice = True
            else:
                key = self._lot_key(row) or self._first_value(row, "Lote", "Lotes", "LoteId")
                if key:
                    final[str(key)] = dict(row)
        lots = list(final.values())
        return {
            "lots": lots,
            "selected_count": len(selected_keys),
            "allocated_count": len(lots),
            "expanded_by_invoice": expanded_by_invoice,
            "weight": self._sum_lot_weight(lots),
            "locations": sorted({self._lot_location(row) for row in lots if self._lot_location(row)}),
        }

    def _invoice_digits_for_lot(self, row: dict) -> str:
        """Normaliza o numero da NF para agrupar lotes RE."""
        for column in (
            "NF",
            "NFAtual",
            "NFEVigente",
            "NFE",
            "Numero NF",
            "Número NF",
            "NotaFiscal",
        ):
            digits = self._digits(self._first_value(row, column))
            if digits:
                return digits
        return ""

    def _lots_sharing_invoice(
        self,
        seed: dict,
        *,
        pool: list[dict] | None = None,
    ) -> list[dict]:
        """Resolve todos os lotes da mesma NF a partir do estoque e do pool."""
        invoice = self._invoice_digits_for_lot(seed)
        if not invoice:
            # Fallback legado por chave textual.
            invoice_key = self._invoice_key_for_lot(seed)
            if not invoice_key:
                return [dict(seed)]
            candidates = list(pool or [])
            siblings = [
                dict(row)
                for row in candidates
                if self._invoice_key_for_lot(row) == invoice_key
            ]
            return siblings or [dict(seed)]

        by_lote: dict[str, dict] = {}

        def _remember(row: dict) -> None:
            if self._invoice_digits_for_lot(row) != invoice:
                return
            lote = self._first_value(row, "Lote", "Lotes", "LoteId", "LoteOriginal")
            if not lote:
                return
            key = self._normalize_ref(lote)
            if not key:
                return
            current = by_lote.get(key)
            merged = dict(current or {})
            merged.update({k: v for k, v in row.items() if v not in (None, "")})
            merged.setdefault("Lote", lote)
            merged.setdefault("Lotes", lote)
            merged.setdefault("NF", invoice)
            by_lote[key] = merged

        for row in pool or []:
            _remember(row)

        nf_columns = (
            "NF",
            "NFAtual",
            "NFEVigente",
            "NFE",
            "Numero NF",
            "Número NF",
            "NotaFiscal",
            "NotaFiscalId",
        )
        for table_name in ("Estoque Atual", "Lotes Operacionais", "Notas Fiscais do Lote"):
            rows = self._rows_by_values(table_name, nf_columns, {invoice}, limit=500)
            if not rows:
                try:
                    rows = self.fetch_rows(table_name, limit=200, search_text=invoice) or []
                except Exception:
                    rows = []
            for row in rows:
                _remember(row)

        if not by_lote:
            return [dict(seed)]
        return list(by_lote.values())

    def allocate_lots_to_loading_transport(
        self,
        transport: dict,
        selected_lots: list[dict],
        *,
        available_lots: list[dict] | None = None,
    ) -> dict:
        plan = self.plan_loading_lot_allocation(selected_lots, available_lots)
        lots = plan["lots"]
        transport_id = str(transport.get("TransporteId") or "").strip()
        if not transport_id:
            raise ValueError("Transporte sem identificador para alocacao.")
        events = []
        now = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        for lot in lots:
            events.append(
                self.prepare_new_row(
                    "Eventos do Lote",
                    {
                        "Lote": self._first_value(lot, "Lote", "Lotes"),
                        "SapRef": self._first_value(lot, "SapRef", "SapRefAtual"),
                        "Tipo Evento": "Separacao",
                        "Data Evento": now,
                        "Status": "Alocado para carregamento",
                        "Origem": "Montagem de carga",
                        "Transporte": transport_id,
                        "Localizacao": self._lot_location(lot),
                        "Peso": self._first_value(
                            lot, "Peso", "PesoLote", "PesoAtual", "Peso Atual"
                        ),
                        "Observacao": self._first_value(
                            transport,
                            "NumeroTransporte",
                            "TransporteId",
                        ),
                    },
                )
            )
        if events:
            self.add_rows("Eventos do Lote", events)
        links = self._upsert_lote_transporte_links(
            lots,
            transport,
            tipo_operacao="Carregamento",
            tipo_vinculo="Alocacao",
            status_vinculo="Alocado para carregamento",
            origem="Montagem de carga",
            data_vinculo=now,
        )
        if not links and lots:
            raise ValueError(
                "Falha ao gravar vinculos em Transportes do Lote. "
                "Nenhum registro foi inserido."
            )
        updated_transport = self._update_loading_transport_summary(transport)
        tracking = self.refresh_programacao_tracking_for_transport(updated_transport)
        return {
            **plan,
            "transport": updated_transport,
            "tracking": tracking,
            "links_written": len(links),
        }

    def _upsert_lote_transporte_links(
        self,
        lots: list[dict],
        transport: dict,
        *,
        tipo_operacao: str = "Carregamento",
        tipo_vinculo: str = "Alocacao",
        status_vinculo: str = "Ativo",
        origem: str = "",
        data_vinculo: str = "",
    ) -> list[dict]:
        """Cria/atualiza vinculos M:N em Transportes do Lote."""
        from app.services.appsheet.lotes_operacionais import (
            LOTES_TRANSPORTES_TABLE,
            build_lote_transporte_row,
            make_lote_transporte_id,
        )

        transport_id = str(
            transport.get("TransporteId")
            or transport.get("NumeroTransporte")
            or transport.get("Transporte")
            or ""
        ).strip()
        if not transport_id or not lots:
            return []
        expected_ids = {
            make_lote_transporte_id(
                self._first_value(lot, "Lote", "Lotes", "LoteId"),
                transport_id,
            )
            for lot in lots
            if self._first_value(lot, "Lote", "Lotes", "LoteId")
        }
        expected_ids = {str(value).strip() for value in expected_ids if value}
        existing_rows = self._rows_by_values(
            LOTES_TRANSPORTES_TABLE,
            ("LoteTransporteId", "TransporteId", "NumeroTransporte", "Lote", "LoteId"),
            {transport_id, *expected_ids},
            limit=max(len(lots) * 4, 100),
        )
        existing = {
            str(row.get("LoteTransporteId") or "").strip().casefold(): row
            for row in existing_rows
            if str(row.get("LoteTransporteId") or "").strip()
        }
        to_add: list[dict] = []
        to_edit: list[dict] = []
        seen: set[str] = set()
        for lot in lots:
            lote = str(self._first_value(lot, "Lote", "Lotes", "LoteId") or "").strip()
            if not lote or lote.casefold() in seen:
                continue
            seen.add(lote.casefold())
            link = build_lote_transporte_row(
                lote=lote,
                transporte_id=transport_id,
                tipo_operacao=tipo_operacao or self._first_value(
                    transport, "TipoOperacao"
                ) or "Carregamento",
                tipo_vinculo=tipo_vinculo,
                data_vinculo=data_vinculo,
                origem=origem,
                lote_id=self._first_value(lot, "LoteId") or lote,
            )
            link_id = str(link.get("LoteTransporteId") or make_lote_transporte_id(lote, transport_id))
            current = existing.get(link_id.casefold())
            if current:
                merged = dict(current)
                merged.update({k: v for k, v in link.items() if v not in (None, "")})
                if current.get("_RowNumber"):
                    merged["_RowNumber"] = current["_RowNumber"]
                to_edit.append(merged)
            else:
                to_add.append(self.prepare_new_row(LOTES_TRANSPORTES_TABLE, link))
        if to_add:
            self.add_rows(LOTES_TRANSPORTES_TABLE, to_add)
        if to_edit:
            self.edit_rows(LOTES_TRANSPORTES_TABLE, to_edit)
        return to_add + to_edit

    def _delete_lote_transporte_links(
        self,
        transport: dict,
        lots: list[dict],
    ) -> int:
        """Remove vinculos M:N do transporte para os lotes informados."""
        from app.services.appsheet.lotes_operacionais import (
            LOTES_TRANSPORTES_TABLE,
            make_lote_transporte_id,
        )

        transport_ids = {
            str(value or "").strip()
            for value in (
                transport.get("TransporteId"),
                transport.get("NumeroTransporte"),
                transport.get("Transporte"),
            )
            if str(value or "").strip() and str(value or "").strip() != "0"
        }
        if not transport_ids or not lots:
            return 0
        refs = self._transport_reference_set([transport]) | {
            self._normalize_ref(value) for value in transport_ids
        }
        lot_keys: set[str] = set()
        expected_ids: set[str] = set()
        for lot in lots:
            lot_keys.update(self._lot_match_keys(lot))
            lote = self._first_value(lot, "Lote", "Lotes", "LoteId")
            for transport_id in transport_ids:
                link_id = make_lote_transporte_id(lote, transport_id)
                if link_id:
                    expected_ids.add(link_id.casefold())
        if not lot_keys and not expected_ids:
            return 0
        links = self._rows_by_values(
            LOTES_TRANSPORTES_TABLE,
            ("LoteTransporteId", "TransporteId", "NumeroTransporte", "Lote", "LoteId"),
            refs | lot_keys | expected_ids,
            limit=max(len(lots) * 10, 200),
        )
        to_delete: list[dict] = []
        seen: set[str] = set()
        for link in links:
            link_id = str(link.get("LoteTransporteId") or "").strip()
            link_id_norm = link_id.casefold()
            link_transport_values = {
                self._normalize_ref(value)
                for value in (
                    link.get("TransporteId"),
                    link.get("NumeroTransporte"),
                )
                if self._normalize_ref(value) and self._normalize_ref(value) != "0"
            }
            matches_transport = bool(link_transport_values & refs)
            if not matches_transport and link_id_norm:
                matches_transport = any(
                    link_id_norm.endswith(f"|{transport_id}".casefold())
                    for transport_id in transport_ids
                )
            if not matches_transport and link_id_norm not in expected_ids:
                continue
            matches_lot = bool(self._lot_match_keys(link).intersection(lot_keys))
            if not matches_lot and link_id_norm not in expected_ids:
                continue
            key = link_id or str(
                link.get("_Id") or link.get("Row Id") or id(link)
            )
            if key in seen:
                continue
            seen.add(key)
            # Garante chave primaria para o delete no cache Neon.
            payload = dict(link)
            if not payload.get("LoteTransporteId") and link_id:
                payload["LoteTransporteId"] = link_id
            to_delete.append(payload)
        if to_delete:
            self.delete_rows(LOTES_TRANSPORTES_TABLE, to_delete)
        return len(to_delete)

    def register_lot_physical_marking(self, transport: dict, lot: dict) -> dict:
        """Marca a etiqueta como localizada/sinalizada para embarque."""
        now = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        transport_id = str(transport.get("TransporteId") or "").strip()
        event = self.prepare_new_row(
            "Eventos do Lote",
            {
                "Lote": self._first_value(lot, "Lote", "Lotes"),
                "SapRef": self._first_value(lot, "SapRef", "SapRefAtual"),
                "Tipo Evento": "MarcacaoFisica",
                "Data Evento": now,
                "Status": "Localizado para embarque",
                "Origem": "Conferencia fisica",
                "Transporte": transport_id,
                "Localizacao": self._lot_location(lot) or "AREA DE EMBARQUE",
                "Peso": self._first_value(lot, "Peso", "PesoLote", "PesoAtual"),
                "Cor Etiqueta Marcação": self._first_value(
                    transport,
                    "Cor Etiqueta Marcação",
                    "Cor Etiqueta",
                ),
                "Observacao": "Etiqueta coletada; lote sinalizado fisicamente para embarque.",
            },
        )
        created = self.add_rows("Eventos do Lote", [event])
        return {"lot": lot, "event": (created or [event])[0]}

    def release_loading_transport_for_scheduling(
        self,
        transport: dict,
        initial_loading_date: date | datetime | str,
        *,
        transportadora: str = "",
    ) -> dict:
        updated = dict(transport)
        updated.pop("Cliente", None)
        updated.pop("Material", None)
        updated["Status"] = "Aguardando Agendamento"
        updated["TipoOperacao"] = "Carregamento"
        updated["DataPrevista"] = self._format_datetime_or_date(initial_loading_date)
        updated["ResponsavelId"] = updated.get("ResponsavelId") or self._current_user_value(
            "CPF", "Email", "Nome"
        )
        carrier = self._resolve_transportadora_key(transportadora)
        if carrier:
            updated["Transportadora"] = carrier
        result = self.edit_rows("Transportes", [updated])
        return (result or [updated])[0]

    def loading_transports_awaiting_schedule(self) -> list[dict]:
        """Cargas liberadas e ainda sem janela agendada."""
        try:
            rows = self.fetch_rows(
                "Transportes",
                limit=2000,
                search_text="aguardando agendamento",
            )
        except Exception:
            return []
        result = []
        for row in rows:
            status = self._normalize_ref(row.get("Status"))
            if "aguardando agendamento" not in status:
                continue
            operation = self._normalize_ref(row.get("TipoOperacao") or row.get("Tipo Operacao"))
            observacoes = self._normalize_ref(
                self._first_value(row, "Observacoes", "Observação")
            )
            linked_to_programacao = "programa" in observacoes
            if operation not in {"carregamento", "carga"} and not linked_to_programacao:
                # Descarga pura nao entra na fila de carregamento.
                if operation == "descarga":
                    continue
            result.append(dict(row))
        result.sort(
            key=lambda row: (
                self._first_value(row, "DataPrevista", "DataAgendamento"),
                self._first_value(row, "NumeroTransporte", "TransporteId"),
            )
        )
        return result

    def unrelease_loading_transport_from_scheduling(self, transport: dict) -> dict:
        """Remove a carga da fila de agendamento e volta para separada fisicamente."""
        transport_id = str(transport.get("TransporteId") or "").strip()
        if not transport_id:
            raise ValueError("Transporte sem identificador.")
        if self._transport_has_appointment(transport):
            raise ValueError(
                "Esta carga ja possui agendamento. Cancele o agendamento antes de indisponibilizar."
            )
        updated = dict(transport)
        updated.pop("Cliente", None)
        updated.pop("Material", None)
        updated["Status"] = "Separada fisicamente"
        updated["ResponsavelId"] = updated.get("ResponsavelId") or self._current_user_value(
            "CPF", "Email", "Nome"
        )
        result = self.edit_rows("Transportes", [updated])
        return (result or [updated])[0]

    def assign_loading_transport_fleet(
        self,
        transport: dict,
        *,
        transportadora: str = "",
        motorista_id: str = "",
        cavalo: str = "",
        carreta1: str = "",
        carreta2: str = "",
    ) -> dict:
        """Associa transportadora, motorista e placas nas tabelas do transporte."""
        transport_id = str(transport.get("TransporteId") or "").strip()
        if not transport_id:
            raise ValueError("Transporte sem identificador.")
        updated = dict(transport)
        updated.pop("Cliente", None)
        updated.pop("Material", None)

        carrier = self._resolve_transportadora_key(
            transportadora or self._first_value(transport, "Transportadora")
        )
        if transportadora and not carrier:
            raise ValueError("Transportadora nao encontrada nos cadastros.")
        if carrier:
            updated["Transportadora"] = carrier

        motorista_key = self._resolve_motorista_key(motorista_id)
        if motorista_id and not motorista_key:
            raise ValueError("Motorista nao encontrado nos cadastros.")
        if motorista_key:
            updated["MotoristaId"] = motorista_key
            updated["MotoristaAtualId"] = motorista_key
            self._upsert_transport_motorista(updated, motorista_key)

        vehicles: list[tuple[str, str]] = []
        for position, raw in (
            ("Cavalo", cavalo),
            ("Carreta 1", carreta1),
            ("Carreta 2", carreta2),
        ):
            value = str(raw or "").strip()
            if not value:
                continue
            vehicle_key = self._resolve_veiculo_key(value)
            if not vehicle_key:
                raise ValueError(f"Veiculo '{value}' nao encontrado nos cadastros.")
            vehicles.append((position, vehicle_key))
            if position == "Cavalo":
                updated["VeiculoCavaloAtualId"] = vehicle_key
            elif position == "Carreta 1":
                updated["VeiculoCarreta1AtualId"] = vehicle_key
            elif position == "Carreta 2":
                updated["VeiculoCarreta2AtualId"] = vehicle_key
        if vehicles:
            self._create_vehicle_history(updated, vehicles)

        result = self.edit_rows("Transportes", [updated])
        return (result or [updated])[0]

    def transportadora_options(self) -> list[dict]:
        return self._cadastro_options(
            "Transportadores",
            key_columns=("CNPJ26", "CNPJ", "TransportadoraId"),
            label_columns=("Nome", "RazaoSocial", "CNPJ26", "CNPJ"),
        )

    def motorista_options(self) -> list[dict]:
        return self._cadastro_options(
            "Motoristas",
            key_columns=("CPF", "MotoristaId"),
            label_columns=("Nome", "CPF"),
        )

    def veiculo_options(self) -> list[dict]:
        return self._cadastro_options(
            "Veiculos",
            key_columns=("VeiculoId", "Placa"),
            label_columns=("Placa", "TipoVeiculo", "VeiculoId"),
        )

    def refresh_programacao_tracking_for_transport(self, transport: dict) -> dict:
        programacao = self._programacao_for_transport(transport)
        if not programacao:
            return {}
        return self.refresh_programacao_tracking(programacao, extra_transports=[transport])

    def refresh_programacao_tracking(
        self,
        programacao: dict,
        *,
        extra_transports: list[dict] | None = None,
    ) -> dict:
        """Atualiza o acompanhamento da programacao e de seus materiais filhos."""
        tracking = self.programacao_tracking(programacao, extra_transports=extra_transports)
        if not tracking:
            return {}

        material_updates = []
        for material in tracking.get("materials") or []:
            row = dict(material.get("row") or {})
            if not row:
                continue
            separated = float(material.get("separated") or 0)
            shipped = float(material.get("shipped") or 0)
            requested = float(material.get("requested") or 0)
            status, color = self._execution_status_and_color(
                requested=requested,
                separated=separated,
                shipped=shipped,
            )
            row["Quantidade Separada"] = self._format_number(separated)
            row["Quantidade Atendida"] = self._format_number(shipped)
            row["Quantidade Expedida"] = self._format_number(shipped)
            row["Status"] = status
            row["Status Execução"] = status
            row["Cor Execução"] = color
            row["Color"] = color
            material_updates.append(row)
        if material_updates:
            self.edit_rows("Prioridades Materiais", material_updates)

        updated_programacao = dict(programacao)
        updated_programacao["Quantidade Total"] = self._format_number(tracking["requested_weight"])
        updated_programacao["Total Separado"] = self._format_number(tracking["separated_weight"])
        updated_programacao["Total Expedido"] = self._format_number(tracking["shipped_weight"])
        status, color = self._execution_status_and_color(
            requested=tracking["requested_weight"],
            separated=tracking["separated_weight"],
            shipped=tracking["shipped_weight"],
        )
        updated_programacao["Situação"] = status
        updated_programacao["Status Execução"] = status
        updated_programacao["Cor Execução"] = color
        updated_programacao["Color"] = color
        result = self.edit_rows("Programações", [updated_programacao])
        tracking["programacao"] = (result or [updated_programacao])[0]
        return tracking

    def programacao_tracking(
        self,
        programacao: dict,
        *,
        extra_transports: list[dict] | None = None,
    ) -> dict:
        key = self._programacao_key(programacao)
        if not key:
            return {}
        material_rows = self._programacao_materials(programacao)
        transports = self._programacao_transports(programacao)
        for transport in extra_transports or []:
            if transport and transport not in transports:
                transports.append(transport)
        transport_refs = self._transport_reference_set(transports)
        events = (
            self._rows_by_values(
                "Eventos do Lote",
                ("Transporte", "TransporteId"),
                transport_refs,
                limit=5000,
            )
            if transport_refs
            else []
        )
        lote_keys = {
            self._normalize_ref(self._first_value(event, "Lote", "Lotes"))
            for event in events
            if self._normalize_ref(self._first_value(event, "Lote", "Lotes"))
        }
        base_by_lote = self._base_lot_metadata(lote_keys=lote_keys) if lote_keys else {}
        separated_by_lot: dict[str, dict] = {}
        shipped_by_lot: dict[str, dict] = {}

        for event in events:
            if not self._event_matches_programacao_transport(event, transport_refs):
                continue
            lote_key = self._normalize_ref(self._first_value(event, "Lote", "Lotes"))
            if not lote_key:
                continue
            merged = dict(base_by_lote.get(lote_key, {}))
            merged.update(event)
            tipo = self._normalize_ref(event.get("Tipo Evento"))
            status = self._normalize_ref(event.get("Status"))
            if tipo == "separacao" or status == "alocado para carregamento":
                separated_by_lot[lote_key] = merged
            if tipo in {"saida", "expedicao", "expedicao fiscal"} or status == "expedido":
                shipped_by_lot[lote_key] = merged

        material_track = []
        for row in material_rows:
            material_key = self._normalize_ref(row.get("Material"))
            separated_rows = [
                lot
                for lot in separated_by_lot.values()
                if self._event_lot_material_key(lot) == material_key
            ]
            shipped_rows = [
                lot
                for lot in shipped_by_lot.values()
                if self._event_lot_material_key(lot) == material_key
            ]
            requested = self._to_float(row.get("Quantidade Solicitada"))
            separated = self._sum_lot_weight(separated_rows)
            shipped = self._sum_lot_weight(shipped_rows)
            status, color = self._execution_status_and_color(
                requested=requested,
                separated=separated,
                shipped=shipped,
            )
            material_track.append(
                {
                    "row": row,
                    "material": row.get("Material"),
                    "requested": requested,
                    "separated": separated,
                    "shipped": shipped,
                    "status": status,
                    "color": color,
                    "completed": requested > 0 and separated >= requested,
                    "shipped_completed": requested > 0 and shipped >= requested,
                }
            )

        return {
            "programacao_key": key,
            "requested_weight": sum(item["requested"] for item in material_track),
            "separated_weight": self._sum_lot_weight(list(separated_by_lot.values())),
            "shipped_weight": self._sum_lot_weight(list(shipped_by_lot.values())),
            "materials": material_track,
            "transports": transports,
        }

    @staticmethod
    def _execution_status_and_color(
        *,
        requested: float,
        separated: float,
        shipped: float,
    ) -> tuple[str, str]:
        if requested <= 0:
            return "Sem quantidade solicitada", "Gray"
        if shipped >= requested:
            return "Expedido", "Green"
        if shipped > 0:
            return "Expedição parcial", "Blue"
        if separated >= requested:
            return "Separado aguardando expedição", "Yellow"
        if separated > 0:
            return "Separação parcial", "Orange"
        return "Pendente de separação", "Red"

    @staticmethod
    def _normalize_plate(value: str) -> str:
        return str(value or "").strip().upper().replace("-", "").replace(" ", "")

    def _programacao_key(self, programacao: dict) -> str:
        return str(
            programacao.get("Chave")
            or programacao.get("_Id")
            or programacao.get("Row Id")
            or programacao.get("Programação")
            or ""
        ).strip()

    @classmethod
    def _split_list_values(cls, value) -> list[str]:
        if value in (None, ""):
            return []
        if isinstance(value, (list, tuple, set)):
            parts = [str(item).strip().strip('"') for item in value]
            return [part for part in parts if part]
        text = str(value).strip().strip('"')
        if not text:
            return []
        parts = [part.strip().strip('"') for part in text.replace(";", ",").split(",")]
        return [part for part in parts if part]

    @classmethod
    def _format_client_list(cls, value) -> str:
        seen: list[str] = []
        seen_norm: set[str] = set()
        for part in cls._split_list_values(value):
            norm = cls._normalize_ref(part)
            if not norm or norm in seen_norm:
                continue
            seen_norm.add(norm)
            seen.append(part)
        seen.sort(key=lambda item: str(item).casefold())
        return ", ".join(seen)

    @classmethod
    def _programacao_client_values(cls, programacao: dict | None) -> list[str]:
        if not isinstance(programacao, dict):
            return []
        primary = cls._split_list_values(programacao.get("Cliente"))
        if primary:
            return cls._split_list_values(cls._format_client_list(primary))
        return cls._split_list_values(
            cls._format_client_list(
                [
                    *cls._split_list_values(programacao.get("Nome Cliente")),
                    *cls._split_list_values(programacao.get("NomeCliente")),
                    *cls._split_list_values(programacao.get("Destino")),
                ]
            )
        )

    @classmethod
    def _programacao_destino_value(cls, programacao: dict | None) -> str:
        clients = cls._programacao_client_values(programacao)
        if clients:
            return ", ".join(clients)
        if isinstance(programacao, dict):
            return str(programacao.get("Destino") or "").strip()
        return ""

    def _programacao_materials(self, programacao: dict) -> list[dict]:
        key = self._programacao_key(programacao)
        if not key:
            return []
        # Preferir find_related (mesmo caminho do detalhe): search_text no Neon
        # nao indexa "Programação" e devolvia lista vazia.
        try:
            from app.services.appsheet.table_views import references_for

            for reference in references_for("Programações"):
                if reference.target_table != "Prioridades Materiais":
                    continue
                related = self.find_related(reference, programacao, limit=5000)
                if isinstance(related, list):
                    return related
                break
        except Exception:
            pass
        needles = {
            self._normalize_ref(programacao.get(column))
            for column in ("Chave", "_Id", "Row Id", "Programação", "Programacao")
            if self._normalize_ref(programacao.get(column))
        }
        needles.add(self._normalize_ref(key))
        rows = self._rows_by_values(
            "Prioridades Materiais",
            ("Programação", "Programacao"),
            needles,
            limit=2000,
        )
        return [
            row
            for row in rows
            if self._normalize_ref(row.get("Programação")) in needles
            or self._normalize_ref(row.get("Programacao")) in needles
        ]

    def _programacao_transports(self, programacao: dict) -> list[dict]:
        key = self._programacao_key(programacao)
        if not key:
            return []
        normalized_key = self._normalize_ref(key)
        rows = self._rows_by_values(
            "Transportes",
            ("Programação", "Programacao", "Observacoes", "Observação"),
            {normalized_key},
            limit=2000,
        )
        return [
            row
            for row in rows
            if normalized_key
            and (
                self._normalize_ref(row.get("Programação")) == normalized_key
                or self._normalize_ref(row.get("Programacao")) == normalized_key
                or normalized_key in self._normalize_ref(row.get("Observacoes"))
                or normalized_key in self._normalize_ref(row.get("Observação"))
            )
        ]

    def _programacao_agendamentos(self, programacao: dict) -> list[dict]:
        key = self._programacao_key(programacao)
        if not key or not self.get_table("Agendamentos"):
            return []
        normalized_key = self._normalize_ref(key)
        rows = self._rows_by_values(
            "Agendamentos",
            ("Programação", "Programacao"),
            {normalized_key, key},
            limit=500,
        )
        return [
            row
            for row in rows
            if self._normalize_ref(row.get("Programação")) == normalized_key
            or self._normalize_ref(row.get("Programacao")) == normalized_key
        ]

    def _programacao_for_transport(self, transport: dict) -> dict:
        key = self._programacao_key_from_transport(transport)
        if not key:
            return {}
        for row in self.fetch_rows("Programações", limit=10, search_text=key):
            if self._normalize_ref(self._programacao_key(row)) == self._normalize_ref(key):
                return row
        return {"Chave": key}

    def _programacao_key_from_transport(self, transport: dict) -> str:
        direct = self._first_value(transport, "Programação", "Programacao")
        if direct:
            return direct
        for column in ("Observacoes", "Observação"):
            text = str(transport.get(column) or "").strip()
            if not text:
                continue
            lowered = text.casefold()
            for marker in ("programação:", "programacao:"):
                if marker in lowered:
                    start = lowered.index(marker) + len(marker)
                    return text[start:].strip().split()[0].strip(" ;,")
        return ""

    @classmethod
    def _transport_reference_set(cls, transports: list[dict]) -> set[str]:
        refs = set()
        for transport in transports:
            for column in ("TransporteId", "NumeroTransporte", "Transporte", "Chave", "_Id", "Row Id"):
                value = cls._normalize_ref(transport.get(column))
                if value and value != "0":
                    refs.add(value)
        return refs

    @classmethod
    def _event_matches_programacao_transport(cls, event: dict, transport_refs: set[str]) -> bool:
        if not transport_refs:
            return False
        for column in ("Transporte", "TransporteId", "Carregamento", "TransporteSaida"):
            if cls._normalize_ref(event.get(column)) in transport_refs:
                return True
        return False

    @classmethod
    def _event_lot_material_key(cls, row: dict) -> str:
        return cls._normalize_ref(
            cls._first_value(row, "CodMaterial", "Material", "Produto", "CodigoMaterial")
        )

    def _lot_event_inventory_rows(self) -> list[dict]:
        """Consolida estoque disponivel; prioriza Estoque Atual filtrado.

        Nao reconstrói mais o patio a partir de Eventos do Lote inteiros.
        """
        return self._estoque_atual_inventory_rows()

    def _estoque_atual_inventory_rows(
        self,
        *,
        materials: set[str] | None = None,
        clients: set[str] | None = None,
        limit: int = 5000,
    ) -> list[dict]:
        """Lotes disponiveis a partir de Estoque Atual (somente o solicitado)."""
        material_keys = {
            self._normalize_ref(value)
            for value in (materials or [])
            if self._normalize_ref(value)
        }
        client_keys = {
            self._normalize_ref(value)
            for value in (clients or [])
            if self._normalize_ref(value)
        }
        rows: list[dict] = []
        if material_keys:
            rows = self._rows_by_values(
                "Estoque Atual",
                ("Material", "CodMaterial", "Produto"),
                material_keys,
                limit=limit,
            )
        elif client_keys:
            rows = self._rows_by_values(
                "Estoque Atual",
                ("Cliente", "NomeCliente", "Nome Cliente", "Destinatario", "ClienteNF"),
                client_keys,
                limit=limit,
            )
        else:
            # Sem filtro do usuario/programacao: nao carrega o estoque inteiro.
            return []

        lote_keys = {
            self._normalize_ref(self._first_value(row, "Lote", "Lotes"))
            for row in rows
            if self._normalize_ref(self._first_value(row, "Lote", "Lotes"))
        }
        allocated_keys, out_of_stock_keys = self._lot_availability_gates(lote_keys=lote_keys)
        result: list[dict] = []
        for row in rows:
            lote = self._first_value(row, "Lote", "Lotes")
            lote_key = self._normalize_ref(lote)
            if lote_key and (lote_key in allocated_keys or lote_key in out_of_stock_keys):
                continue
            if self._is_lot_allocated(row):
                continue
            status = self._normalize_ref(self._lot_operational_status(row))
            if status in {"expedido", "saida", "saída", "nok"}:
                continue
            if not lote:
                continue
            if material_keys:
                row_materials = {
                    self._normalize_ref(row.get("CodMaterial")),
                    self._normalize_ref(row.get("Material")),
                    self._normalize_ref(row.get("Produto")),
                }
                if not material_keys.intersection(row_materials):
                    continue
            if client_keys:
                row_clients = {
                    self._normalize_ref(row.get("Cliente")),
                    self._normalize_ref(row.get("ClienteNF")),
                    self._normalize_ref(row.get("Destinatario")),
                    self._normalize_ref(row.get("NomeCliente")),
                    self._normalize_ref(row.get("Nome Cliente")),
                }
                row_clients.discard("")
                if not client_keys.intersection(row_clients):
                    continue
            normalized = dict(row)
            normalized.setdefault("Lote", lote)
            normalized.setdefault("Lotes", lote)
            normalized.setdefault(
                "CodMaterial",
                self._first_value(row, "Material", "Produto", "CodMaterial"),
            )
            normalized.setdefault(
                "Cliente",
                self._first_value(row, "Nome Cliente", "Cliente", "ClienteNF", "Destinatario"),
            )
            normalized.setdefault(
                "Descricao",
                self._first_value(row, "Descricao Material", "Descricao", "Descrição"),
            )
            normalized.setdefault(
                "PesoLote",
                self._first_value(row, "Peso Atual", "PesoLote", "Peso", "PesoAtual"),
            )
            normalized.setdefault(
                "Localizacao",
                self._first_value(row, "Localizacao Atual", "Localizacao", "Localização"),
            )
            normalized.setdefault(
                "StatusOperacional",
                self._first_value(row, "Status Operacional", "StatusOperacional"),
            )
            normalized.setdefault(
                "StatusFiscal",
                self._first_value(row, "Status Fiscal", "StatusFiscal", "Tipo Estoque"),
            )
            result.append(normalized)
        result.sort(key=self._lot_sort_key)
        return result

    def _lot_availability_gates(
        self, lote_keys: set[str] | None = None
    ) -> tuple[set[str], set[str]]:
        """Lotes alocados em carga e lotes fora do patio (somente chaves pedidas)."""
        keys = {
            self._normalize_ref(value)
            for value in (lote_keys or [])
            if self._normalize_ref(value)
        }
        if not keys:
            return set(), set()

        allocated: set[str] = set()
        last_reception: dict[str, datetime] = {}
        last_expedition: dict[str, datetime] = {}

        def _remember(bucket: dict[str, datetime], lote_key: str, value) -> None:
            parsed = parse_appsheet_datetime(value)
            if parsed is None or not lote_key:
                return
            current = bucket.get(lote_key)
            if current is None or parsed > current:
                bucket[lote_key] = parsed

        events = self._rows_by_values(
            "Eventos do Lote",
            ("Lote", "LoteId", "Lotes"),
            keys,
            limit=max(len(keys) * 20, 200),
        )
        seen_events = {
            str(
                event.get("EventoId")
                or event.get("Row Id")
                or event.get("_Id")
                or tuple(sorted((str(key), str(value)) for key, value in event.items()))
            )
            for event in events
        }
        for key in sorted(keys):
            try:
                candidate_events = self.fetch_rows(
                    "Eventos do Lote",
                    limit=max(len(keys) * 20, 200),
                    search_text=key,
                )
            except Exception:
                candidate_events = []
            for event in candidate_events or []:
                event_key = str(
                    event.get("EventoId")
                    or event.get("Row Id")
                    or event.get("_Id")
                    or tuple(sorted((str(item_key), str(value)) for item_key, value in event.items()))
                )
                if event_key in seen_events:
                    continue
                seen_events.add(event_key)
                events.append(event)
        for event in events:
            lote_key = self._normalize_ref(self._first_value(event, "Lote", "Lotes"))
            if not lote_key or lote_key not in keys:
                continue
            tipo = self._normalize_ref(event.get("Tipo Evento") or event.get("TipoEvento"))
            status = self._normalize_ref(event.get("Status"))
            event_date = self._first_value(
                event,
                "Data Evento",
                "DataHora",
                "DataRecebimento",
                "DataExpedicao",
            )
            if tipo == "separacao" or status == "alocado para carregamento":
                allocated.add(lote_key)
            if tipo in {"recepcao", "entrada"} or status in {"recebido", "entrada"}:
                _remember(last_reception, lote_key, event_date)
            if tipo in {"saida", "expedicao", "expedicao fiscal"} or status == "expedido":
                _remember(last_expedition, lote_key, event_date)

        from app.services.appsheet.lotes_operacionais import LOTES_TRANSPORTES_TABLE

        links = self._rows_by_values(
            LOTES_TRANSPORTES_TABLE,
            ("Lote", "LoteId", "Lotes"),
            keys,
            limit=max(len(keys) * 5, 100),
        )
        for link in links:
            lote_key = self._normalize_ref(self._first_value(link, "Lote", "Lotes", "LoteId"))
            if not lote_key or lote_key not in keys:
                continue
            tipo_op = self._normalize_ref(link.get("TipoOperacao"))
            status = self._normalize_ref(link.get("StatusVinculo"))
            if status in {"removido", "cancelado", "inativo"}:
                continue
            if tipo_op == "descarga":
                continue
            if tipo_op == "carregamento" or status in {
                "alocado para carregamento",
                "ativo",
            }:
                allocated.add(lote_key)

        operational = self._rows_by_values(
            "Lotes Operacionais",
            ("Lote", "LoteId", "Lotes"),
            keys,
            limit=max(len(keys) * 3, 50),
        )
        for row in operational:
            lote_key = self._normalize_ref(self._first_value(row, "Lote", "Lotes", "LoteId"))
            if not lote_key or lote_key not in keys:
                continue
            _remember(last_reception, lote_key, row.get("DataRecebimento"))
            _remember(last_expedition, lote_key, row.get("DataExpedicao"))

        out_of_stock: set[str] = set()
        for lote_key, expedition_at in last_expedition.items():
            reception_at = last_reception.get(lote_key)
            if reception_at is None or reception_at < expedition_at:
                out_of_stock.add(lote_key)
        return allocated, out_of_stock

    def allocated_lots_for_transport(self, transport: dict | None) -> list[dict]:
        """Lotes Operacionais ligados ao transporte via Transportes do Lote (M:N)."""
        if not transport:
            return []
        transport_id = str(
            transport.get("TransporteId")
            or transport.get("NumeroTransporte")
            or transport.get("Transporte")
            or ""
        ).strip()
        if not transport_id:
            return []
        refs = self._transport_reference_set([transport])

        result: list[dict] = []
        seen: set[str] = set()

        from app.services.appsheet.lotes_operacionais import LOTES_TRANSPORTES_TABLE

        links = self._rows_by_values(
            LOTES_TRANSPORTES_TABLE,
            ("TransporteId", "NumeroTransporte"),
            refs or {self._normalize_ref(transport_id)},
            limit=2000,
        )
        transport_op = self._normalize_ref(transport.get("TipoOperacao"))
        is_discharge = transport_op == "descarga"

        link_lote_keys: set[str] = set()
        matched_links: list[dict] = []
        for link in links:
            link_refs = {
                self._normalize_ref(value)
                for value in (
                    link.get("TransporteId"),
                    link.get("NumeroTransporte"),
                )
                if self._normalize_ref(value) and self._normalize_ref(value) != "0"
            }
            if not link_refs:
                link_id = str(link.get("LoteTransporteId") or "")
                if "|" in link_id:
                    link_refs.add(self._normalize_ref(link_id.rsplit("|", 1)[-1]))
            if refs and not (link_refs & refs):
                continue
            status = self._normalize_ref(link.get("StatusVinculo"))
            if status in {"removido", "cancelado", "inativo"}:
                continue
            tipo_op = self._normalize_ref(link.get("TipoOperacao"))
            # Descarga: mostrar vinculos de recepcao; carregamento: nao misturar descarga.
            if is_discharge:
                if tipo_op and tipo_op != "descarga":
                    continue
            elif tipo_op == "descarga":
                continue
            lote = self._first_value(link, "LoteId", "Lote", "Lotes")
            lote_key = self._normalize_ref(lote)
            if not lote or lote_key in seen:
                continue
            seen.add(lote_key)
            link_lote_keys.add(lote_key)
            matched_links.append(link)

        base_by_lote = (
            self._base_lot_metadata(lote_keys=link_lote_keys) if link_lote_keys else {}
        )

        for link in matched_links:
            lote = self._first_value(link, "LoteId", "Lote", "Lotes")
            lote_key = self._normalize_ref(lote)
            operational = dict(base_by_lote.get(lote_key, {}))
            if not operational:
                operational = {
                    "Lote": lote,
                    "LoteId": self._first_value(link, "LoteId") or lote,
                }
            operational.setdefault("Lote", self._first_value(operational, "Lote", "Lotes") or lote)
            operational.setdefault("Lotes", operational.get("Lote") or lote)
            operational.setdefault(
                "LoteId",
                self._first_value(operational, "LoteId") or self._first_value(link, "LoteId") or lote,
            )
            # Metadados do vinculo (nao sobrescrevem campos do lote operacional).
            operational["LoteTransporteId"] = link.get("LoteTransporteId") or ""
            operational["TransporteId"] = (
                transport.get("TransporteId")
                or link.get("TransporteId")
                or transport_id
            )
            operational["NumeroTransporte"] = (
                transport.get("NumeroTransporte")
                or transport.get("Transporte")
                or transport_id
            )
            if link.get("TipoOperacao"):
                operational["TipoOperacao"] = link.get("TipoOperacao")
            if link.get("TipoVinculo"):
                operational["TipoVinculo"] = link.get("TipoVinculo")
            if link.get("DataVinculo"):
                operational["DataVinculo"] = link.get("DataVinculo")
            if link.get("Origem"):
                operational["OrigemVinculo"] = link.get("Origem")
            if not str(operational.get("NotaFiscal") or "").strip():
                nf = self._first_value(
                    operational, "NotaFiscal", "NFAtual", "NF", "Numero NF", "Número NF"
                )
                if nf:
                    operational["NotaFiscal"] = nf
            if not str(operational.get("Peso") or "").strip():
                peso = self._first_value(operational, "PesoAtual", "PesoRecebido", "Peso")
                if peso not in (None, ""):
                    operational["Peso"] = peso
            if not str(operational.get("Localizacao") or "").strip():
                loc = self._first_value(
                    operational, "LocalizacaoAtual", "Localizacao", "Localização"
                )
                if loc:
                    operational["Localizacao"] = loc
            result.append(operational)

        if result:
            result.sort(key=self._lot_sort_key)
            return result

        # Fallback de separacao/CSV so faz sentido para carregamento.
        if is_discharge:
            return []

        # Fallback: eventos de separacao (cargas antigas sem vinculo M:N).
        events = self._rows_by_values(
            "Eventos do Lote",
            ("Transporte", "TransporteId"),
            refs or {self._normalize_ref(transport_id)},
            limit=1000,
        )
        event_lote_keys = {
            self._normalize_ref(self._first_value(event, "Lote", "Lotes"))
            for event in events
            if self._normalize_ref(self._first_value(event, "Lote", "Lotes"))
        }
        base_by_lote = (
            self._base_lot_metadata(lote_keys=event_lote_keys) if event_lote_keys else {}
        )
        for event in events:
            if not self._event_matches_programacao_transport(event, refs):
                continue
            tipo = self._normalize_event_tipo(event.get("Tipo Evento")).replace(" ", "")
            status = self._normalize_ref(event.get("Status"))
            if tipo != "separacao" and status != "alocado para carregamento":
                continue
            lote = self._first_value(event, "Lote", "Lotes")
            lote_key = self._normalize_ref(lote)
            if not lote or lote_key in seen:
                continue
            seen.add(lote_key)
            merged = dict(base_by_lote.get(lote_key, {}))
            merged.update(event)
            merged.setdefault("Lote", lote)
            merged.setdefault("Lotes", lote)
            result.append(merged)

        if result:
            # Backfill M:N a partir dos eventos legados (cargas ja montadas).
            try:
                self._upsert_lote_transporte_links(
                    result,
                    transport,
                    tipo_operacao=str(transport.get("TipoOperacao") or "Carregamento"),
                    tipo_vinculo="Alocacao",
                    status_vinculo="Alocado para carregamento",
                    origem="Backfill eventos",
                )
            except Exception:
                pass
            result.sort(key=self._lot_sort_key)
            return result

        # Fallback legado: coluna CSV Transportes em Lotes Operacionais.
        from app.services.appsheet.lotes_operacionais import split_transport_ids

        operational = self._rows_by_values(
            "Lotes Operacionais",
            ("Transportes", "TransporteEntrada", "TransporteSaida", "Transporte", "TransporteId"),
            refs or {self._normalize_ref(transport_id)},
            limit=1000,
        )
        for row in operational:
            transport_values = {
                self._normalize_ref(part)
                for part in split_transport_ids(
                    self._first_value(
                        row,
                        "Transportes",
                        "TransporteEntrada",
                        "TransporteSaida",
                        "Transporte",
                    )
                )
                if self._normalize_ref(part)
            }
            if not (transport_values & refs):
                continue
            lote = self._first_value(row, "Lote", "Lotes", "LoteId")
            lote_key = self._normalize_ref(lote)
            if not lote or lote_key in seen:
                continue
            seen.add(lote_key)
            result.append(dict(row))

        result.sort(key=self._lot_sort_key)
        return result

    def _base_lot_metadata(self, lote_keys: set[str] | None = None) -> dict[str, dict]:
        result: dict[str, dict] = {}
        keys = {
            self._normalize_ref(value)
            for value in (lote_keys or [])
            if self._normalize_ref(value)
        }
        if not keys:
            # Exige chaves: nunca mais carrega Lotes/Estoque/Base inteiros.
            return {}
        for table_name in ("Lotes Operacionais", "Base de Lotes", "Estoque Atual"):
            rows = self._rows_by_values(
                table_name,
                ("Lote", "Lotes", "LoteId", "LoteOriginal"),
                keys,
                limit=max(len(keys) * 3, 50),
            )
            for row in rows:
                lote = self._first_value(row, "Lote", "Lotes", "LoteOriginal")
                if not lote:
                    continue
                result.setdefault(self._normalize_ref(lote), dict(row))
        return result

    @classmethod
    def _event_sort_text(cls, row: dict) -> str:
        return cls._first_value(row, "Data Evento", "DataDeRecebimento", "DataRecebimento", "_RowNumber")

    def _update_loading_transport_summary(self, transport: dict) -> dict:
        lots = self.allocated_lots_for_transport(transport)
        updated = dict(transport)
        updated.pop("Cliente", None)
        updated.pop("Material", None)
        updated["Volumes"] = str(len(lots))
        updated["PesoPrevisto"] = self._format_number(self._sum_lot_weight(lots))
        updated["Status"] = "Aguardando marcação física" if lots else "Em montagem"
        result = self.edit_rows("Transportes", [updated])
        return (result or [updated])[0]

    @classmethod
    def _is_lot_allocated(cls, row: dict) -> bool:
        tipo = cls._normalize_ref(cls._first_value(row, "Tipo Evento"))
        status = cls._normalize_ref(cls._first_value(row, "Status", "Status Operacional", "StatusOperacional"))
        carregamento = str(
            cls._first_value(row, "Carregamento", "Transporte Saida", "TransporteSaida") or ""
        ).strip()
        if carregamento in {"", "0", "-", "n/a", "na"}:
            carregamento = ""
        return bool(
            carregamento
            or tipo in {"saida", "separacao"}
            or status in {"alocado para carregamento", "expedido", "saida", "saída"}
            or str(row.get("Expedido") or "").strip().casefold() in {"sim", "true", "1"}
        )

    @classmethod
    def _lot_key(cls, row: dict) -> str:
        return cls._first_value(row, "Chave", "_Id", "Row Id", "Lotes", "Lote")

    @classmethod
    def _invoice_key_for_lot(cls, row: dict) -> str:
        for column in (
            "NFEVigente",
            "NFE",
            "NF",
            "NFAtual",
            "Numero NF",
            "Número NF",
            "ChaveAcesso",
            "NotaFiscalAtualId",
            "SapRef",
        ):
            value = cls._first_value(row, column)
            if value:
                return f"NF:{value}" if column in {"NF", "NFAtual", "NFEVigente", "NFE"} else f"{column}:{value}"
        return ""

    @classmethod
    def _lot_fiscal_status(cls, row: dict) -> str:
        return cls._first_value(
            row,
            "StatusFiscalAtual",
            "Status Fiscal",
            "StatusFiscal",
            "Tipo Estoque",
            "TipoNF",
            "Tipo NF",
            "TipoNota",
        )

    @classmethod
    def _lot_fiscal_code(cls, row: dict) -> str:
        text = cls._lot_fiscal_status(row).strip()
        if not text:
            return ""
        upper = text.upper()
        lowered = text.casefold()
        if upper in {"AG", "RE"}:
            return upper
        # Prefixo comum em telas ("RE", "AG", "RE - Venda", etc.).
        token = upper.split()[0].split("-")[0].strip()
        if token in {"AG", "RE"}:
            return token
        if "armaz" in lowered or token == "AG":
            return "AG"
        if "venda" in lowered or token == "RE":
            return "RE"
        return upper

    @classmethod
    def _lot_operational_status(cls, row: dict) -> str:
        return cls._first_value(
            row,
            "Status Operacional",
            "StatusOperacional",
            "Situacao",
            "Situação",
            "Status",
        )

    @classmethod
    def _lot_location(cls, row: dict) -> str:
        return cls._first_value(
            row,
            "Localizacao Atual",
            "LocalizacaoAtual",
            "Localizacao",
            "Localização",
            "EndPatio",
            "Endereco",
            "Quadra",
        )

    @classmethod
    def _lot_sort_key(cls, row: dict):
        return (
            cls._first_value(
                row,
                "Data Recebimento",
                "Data Evento",
                "DataDeRecebimento",
                "DataRecebimento",
                "Data Última Foto",
            ),
            cls._lot_location(row),
            cls._first_value(row, "Lotes", "Lote"),
        )

    @classmethod
    def _sum_lot_weight(cls, rows: list[dict]) -> float:
        return sum(
            cls._to_float(
                cls._first_value(row, "Peso Atual", "PesoLote", "Peso", "PesoAtual")
            )
            for row in rows
        )

    @staticmethod
    def _to_float(value) -> float:
        if isinstance(value, bool):
            return 0.0
        if isinstance(value, (int, float)):
            return float(value)
        text = str(value or "").strip()
        if not text:
            return 0.0
        if "," in text:
            text = text.replace(".", "").replace(",", ".")
        elif text.count(".") > 1:
            text = text.replace(".", "")
        try:
            return float(text)
        except ValueError:
            return 0.0

    @staticmethod
    def _format_number(value: float) -> str:
        return f"{float(value):.3f}".rstrip("0").rstrip(".")

    @staticmethod
    def _format_date_only(value) -> str:
        if isinstance(value, datetime):
            return value.strftime("%d/%m/%Y")
        if isinstance(value, date):
            return value.strftime("%d/%m/%Y")
        return str(value or "").strip()

    @classmethod
    def _format_datetime_or_date(cls, value) -> str:
        if isinstance(value, datetime):
            return value.strftime("%d/%m/%Y %H:%M:%S")
        if isinstance(value, date):
            return value.strftime("%d/%m/%Y")
        return str(value or "").strip()

    def edit_rows(self, table_name: str, rows):
        return self.service.edit_rows(table_name, rows)

    def available_windows(self, operation: str, day, *, transport: dict | None = None):
        self.ensure_windows_for_day(day)
        day_text = day.strftime("%d/%m/%Y")
        schedule = WindowScheduleService(
            lambda table_name: self.service.fetch_rows(
                table_name,
                limit=500,
                search_text=day_text,
            )
            if table_name in {"Janelas", "Agendamentos"}
            else []
        )
        return schedule.available_slot_rows(
            operation,
            day,
            ignore_transport=transport,
        )

    def schedule_transport_window(
        self,
        transport: dict,
        window: dict,
        *,
        operation: str = "Descarga",
    ):
        starts_at = parse_window_datetime(window)
        if starts_at is None:
            raise ValueError("Janela de agendamento invalida.")
        day_text = starts_at.strftime("%d/%m/%Y")
        schedule = WindowScheduleService(
            lambda table_name: self.service.fetch_rows(
                table_name,
                limit=500,
                search_text=day_text,
            )
            if table_name in {"Janelas", "Agendamentos"}
            else []
        )
        if not schedule.is_available(operation, starts_at, ignore_transport=transport):
            raise ValueError("Esta janela nao esta mais disponivel.")
        date_time = starts_at.strftime("%d/%m/%Y %H:%M:%S")
        end_value = (
            self._first_value(window, "FimPrevisto", "Fim", "Hora Fim")
            or (starts_at + timedelta(hours=1)).strftime("%d/%m/%Y %H:%M:%S")
        )
        transport_id = str(transport.get("TransporteId") or "").strip()
        if not transport_id:
            raise ValueError("Transporte sem identificador para agendamento.")
        agendamento = self.prepare_new_row(
            "Agendamentos",
            {
                "TransporteId": transport_id,
                "JanelaId": self._first_value(window, "JanelaId", "Janela", "Chave", "_Id"),
                "TipoOperacao": operation,
                "Status": "Aguardando Motorista",
                "DataAgendada": date_time,
                "InicioPrevisto": date_time,
                "FimPrevisto": end_value,
                "CriadoEm": datetime.now().isoformat(timespec="seconds"),
            },
        )
        created = self.add_rows("Agendamentos", [agendamento])
        agendamento = (created or [agendamento])[0]
        updated = dict(transport)
        updated.update(
            {
                "Status": "Aguardando Motorista",
                "DataPrevista": date_time,
                "DataAgendamento": date_time,
            }
        )
        self.edit_rows("Transportes", [updated])
        return agendamento

    def register_appointment_stage(self, agendamento: dict, stage: str) -> dict:
        stage_key = str(stage or "").strip().casefold()
        stages = {
            "chegada": {
                "event": "Chegada",
                "legacy_field": "HoraChegada",
                "requires": (),
            },
            "inicio": {
                "event": "InicioOperacao",
                "legacy_field": "InicioOperacao",
                "requires": ("Chegada",),
            },
            "fim": {
                "event": "FimOperacao",
                "legacy_field": "FimOperacao",
                "requires": ("Chegada", "InicioOperacao"),
            },
            "liberacao": {
                "event": "Liberacao",
                "legacy_field": "Liberacao",
                "requires": ("Chegada", "InicioOperacao", "FimOperacao"),
            },
        }
        config = stages.get(stage_key)
        if config is None:
            raise ValueError("Etapa operacional invalida.")

        updated = dict(agendamento or {})
        agendamento_id = str(updated.get("AgendamentoId") or "").strip()
        if not agendamento_id:
            raise ValueError("Agendamento sem chave para registrar etapa.")
        transport_id = str(updated.get("TransporteId") or "").strip()
        existing_events = self._appointment_events(agendamento_id, transport_id)
        existing_event_types = {
            str(row.get("TipoEvento") or "").strip().casefold()
            for row in existing_events
        }
        legacy_by_event = {
            item["event"].casefold(): str(updated.get(item["legacy_field"]) or "").strip()
            for item in stages.values()
        }
        for required in config["requires"]:
            if required.casefold() not in existing_event_types and not legacy_by_event.get(required.casefold()):
                raise ValueError(
                    f"Registre {required} antes de registrar {config['event']}."
                )
        if config["event"].casefold() in existing_event_types or legacy_by_event.get(
            config["event"].casefold()
        ):
            raise ValueError(f"{config['event']} ja foi registrado.")

        now = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        now_iso = datetime.now().isoformat(timespec="seconds")
        user_id = self._current_user_value("CPF", "Email", "Nome")
        status = self._appointment_stage_status(stage_key, updated)
        event = self.prepare_new_row(
            "AgendamentoEventos",
            {
                "AgendamentoId": agendamento_id,
                "TransporteId": transport_id,
                "TipoEvento": config["event"],
                "DataHora": now,
                "ResponsavelId": user_id,
                "StatusAnterior": updated.get("Status"),
                "StatusNovo": status,
                "CriadoEm": now_iso,
                "CriadoPor": user_id,
            },
        )
        created_events = self.add_rows("AgendamentoEventos", [event])
        event = (created_events or [event])[0]
        updated["Status"] = status
        updated["AtualizadoEm"] = now_iso
        updated["AtualizadoPor"] = user_id
        saved = self.edit_rows("Agendamentos", [updated])
        updated = (saved or [updated])[0]

        transport = self.service.find_transport(updated, enrich=False)
        if transport:
            transport_update = dict(transport)
            transport_update["Status"] = status
            transport_update["AtualizadoEm"] = now_iso
            transport_update["AtualizadoPor"] = user_id
            self.edit_rows("Transportes", [transport_update])
        return {"agendamento": updated, "transport": transport, "evento": event}

    def _appointment_events(self, agendamento_id: str, transport_id: str = "") -> list[dict]:
        rows: list[dict] = []
        for needle in (agendamento_id, transport_id):
            if not needle:
                continue
            try:
                rows.extend(
                    self._rows_by_values(
                        "AgendamentoEventos",
                        ("AgendamentoId", "TransporteId"),
                        {needle},
                        limit=200,
                    )
                )
            except Exception:
                continue
        result = []
        seen = set()
        for row in rows:
            if str(row.get("AgendamentoId") or "").strip() != agendamento_id:
                continue
            key = str(row.get("AgendamentoEventoId") or id(row))
            if key in seen:
                continue
            seen.add(key)
            result.append(row)
        return result

    @staticmethod
    def _appointment_stage_status(stage: str, agendamento: dict) -> str:
        operation = str(agendamento.get("TipoOperacao") or "").strip().casefold()
        is_discharge = operation.startswith("desc")
        if stage == "chegada":
            return "Motorista no terminal"
        if stage == "inicio":
            return "Descarregando" if is_discharge else "Carregando"
        if stage == "fim":
            return "Descarga finalizada" if is_discharge else "Carregamento finalizado"
        if stage == "liberacao":
            return "Liberado"
        return "Atualizado"

    def ensure_windows_for_day(self, day) -> None:
        existing = self.fetch_rows("Janelas", limit=500, search_text=day.strftime("%d/%m/%Y"))
        existing_ids = {str(row.get("JanelaId") or "").strip() for row in existing}
        rows = [
            row
            for row in build_default_window_rows(day, 1)
            if str(row.get("JanelaId") or "").strip() not in existing_ids
        ]
        if rows:
            self.add_rows("Janelas", rows)

    def refresh_windows_for_day(self, day) -> None:
        day_text = day.strftime("%d/%m/%Y")
        schedule = WindowScheduleService(
            lambda table_name: self.service.fetch_rows(
                table_name,
                limit=500,
                search_text=day_text,
            )
            if table_name in {"Janelas", "Agendamentos"}
            else []
        )
        current = {
            str(row.get("JanelaId") or "").strip(): dict(row)
            for row in self.fetch_rows("Janelas", limit=500, search_text=day_text)
        }
        updates = []
        for operation in ("Descarga", "Carregamento"):
            for slot in schedule.window_slots(operation, day):
                window = current.get(slot.key)
                if not window:
                    continue
                changed = False
                desired = {
                    "Status": slot.status,
                    "Disponivel": "Sim" if slot.status == "Disponivel" else "Nao",
                    "Bloqueada": "Sim" if slot.status == "Bloqueada" else "Nao",
                    "AtualizadoEm": datetime.now().isoformat(timespec="seconds"),
                }
                for key, value in desired.items():
                    if str(window.get(key) or "") != str(value or ""):
                        window[key] = value
                        changed = True
                if changed:
                    updates.append(window)
        if updates:
            self.edit_rows("Janelas", updates)

    def block_window(self, window: dict, reason: str, user_id: str = ""):
        if not str(reason or "").strip():
            raise ValueError("Informe o motivo do bloqueio da janela.")
        updated = dict(window)
        updated.update(
            {
                "Status": "Bloqueada",
                "Disponivel": "Nao",
                "Bloqueada": "Sim",
                "MotivoBloqueio": str(reason or "").strip(),
                "BloqueadoPor": user_id,
                "BloqueadoEm": datetime.now().isoformat(timespec="seconds"),
                "AtualizadoEm": datetime.now().isoformat(timespec="seconds"),
            }
        )
        return self.edit_rows("Janelas", [updated])

    def unblock_window(self, window: dict, user_id: str = ""):
        starts_at = parse_window_datetime(window)
        status = "Perdida" if starts_at is not None and starts_at <= datetime.now() else "Disponivel"
        updated = dict(window)
        updated.update(
            {
                "Status": status,
                "Disponivel": "Sim" if status == "Disponivel" else "Nao",
                "Bloqueada": "Nao",
                "MotivoBloqueio": "",
                "DesbloqueadoPor": user_id,
                "DesbloqueadoEm": datetime.now().isoformat(timespec="seconds"),
                "AtualizadoEm": datetime.now().isoformat(timespec="seconds"),
            }
        )
        return self.edit_rows("Janelas", [updated])

    def _create_vehicle_history(self, transport: dict, vehicles: list[tuple[str, str]]) -> None:
        transport_id = str(transport.get("TransporteId") or "").strip()
        if not transport_id:
            return
        now = datetime.now().isoformat(timespec="seconds")
        rows = []
        for position, vehicle_id in vehicles:
            value = str(vehicle_id or "").strip()
            if not value:
                continue
            veiculo = self._find_cadastro_row("Veiculos", "VeiculoId", value)
            if not veiculo:
                veiculo = self._find_cadastro_row("Veiculos", "Placa", value)
            placa = str(veiculo.get("Placa") or value).strip()
            tipo = str(
                veiculo.get("TipoVeiculo")
                or ("Carreta" if "Carreta" in position else "Cavalo")
            ).strip()
            rows.append(
                self.prepare_new_row(
                    "TransporteVeiculos",
                    {
                        "TransporteId": transport_id,
                        "VeiculoId": str(veiculo.get("VeiculoId") or value).strip(),
                        "Placa": placa,
                        "TipoVeiculo": tipo,
                        "Posicao": position,
                        "InicioVigencia": now,
                        "Status": "Atual",
                        "CriadoEm": now,
                    },
                )
            )
        if rows:
            self.add_rows("TransporteVeiculos", rows)

    def delete_rows(self, table_name: str, keys):
        return self.service.delete_rows(table_name, keys)

    def delete_programacao(self, programacao: dict):
        table = self.get_table("Programações")
        if table is None:
            raise ValueError("Tabela Programações nao encontrada.")
        for material in self._programacao_materials(programacao):
            self.delete_rows("Prioridades Materiais", [material])
        for transport in self._programacao_transports(programacao):
            self.delete_transport(transport)
        for agendamento in self._programacao_agendamentos(programacao):
            self.delete_rows("Agendamentos", [agendamento])

        keys = {key: programacao.get(key, "") for key in table.key_columns}
        if not any(str(value or "").strip() for value in keys.values()):
            keys = dict(programacao)
        return self.delete_rows("Programações", [keys])

    def delete_transport(self, transport: dict):
        table = self.get_table("Transportes")
        if table is None:
            raise ValueError("Tabela Transportes nao encontrada.")
        transport_id = str(transport.get("TransporteId") or "").strip()
        transport_number = str(
            transport.get("NumeroTransporte") or transport.get("Transporte") or ""
        ).strip()
        for child_table in self._transport_child_tables():
            child_rows = self._transport_child_rows(
                child_table,
                transport_id=transport_id,
                transport_number=transport_number,
            )
            if child_rows:
                self.delete_rows(child_table, child_rows)
        keys = {key: transport.get(key, "") for key in table.key_columns}
        if not any(str(value or "").strip() for value in keys.values()):
            keys = dict(transport)
        return self.delete_rows("Transportes", [keys])

    @staticmethod
    def _transport_child_tables() -> tuple[str, ...]:
        return (
            "Agendamentos",
            "AgendamentoEventos",
            "TransporteMotoristas",
            "TransporteVeiculos",
            "Notas Fiscais Transporte",
            "Eventos do Lote",
            "Fotos Transporte",
            "Base de Lotes",
            "Checklist Entrada Operacional",
            "Checklist Saida Operacional",
            "Checklist Veiculo Operacional",
        )

    def _transport_child_rows(
        self,
        table_name: str,
        *,
        transport_id: str,
        transport_number: str,
    ) -> list[dict]:
        if not self.get_table(table_name):
            return []
        candidates: list[dict] = []
        for needle in (transport_id, transport_number):
            if not needle:
                continue
            try:
                candidates.extend(
                    self._rows_by_values(
                        table_name,
                        (
                            "TransporteId",
                            "Transporte",
                            "Transportes",
                            "NumeroTransporte",
                            "TransporteEntrada",
                            "TransporteSaida",
                            "Carregamento",
                        ),
                        {needle},
                        limit=500,
                    )
                )
            except Exception:
                try:
                    candidates.extend(
                        self.fetch_rows(table_name, limit=200, search_text=needle) or []
                    )
                except Exception:
                    continue
        result = []
        seen = set()
        for row in candidates:
            values = set()
            for column in (
                "TransporteId",
                "Transporte",
                "Transportes",
                "NumeroTransporte",
                "TransporteEntrada",
                "TransporteSaida",
                "Carregamento",
            ):
                raw = row.get(column)
                if raw in (None, ""):
                    continue
                if column == "Transportes":
                    for part in str(raw).replace(";", ",").split(","):
                        part = part.strip().strip('"')
                        if part:
                            values.add(part)
                else:
                    values.add(str(raw).strip())
            if transport_id and transport_id not in values:
                if table_name != "Base de Lotes" or transport_number not in values:
                    continue
            elif not transport_id and transport_number and transport_number not in values:
                continue
            key = str(
                row.get("AgendamentoId")
                or row.get("NotaFiscalId")
                or row.get("TransporteMotoristaId")
                or row.get("TransporteVeiculoId")
                or row.get("FotoId")
                or row.get("ChecklistId")
                or row.get("EventoId")
                or row.get("Row Id")
                or row.get("_Id")
                or id(row)
            )
            if key in seen:
                continue
            seen.add(key)
            result.append(row)
        return result

    def invoke_action(self, table_name: str, action_name: str, keys):
        return self.service.invoke_action(table_name, action_name, keys)

    def import_transport_invoice(
        self, transport: dict, access_key: str, certificate_password: str = ""
    ):
        from app.services.transport_invoice_xml_service import TransportInvoiceXmlService

        normalized_key = "".join(char for char in str(access_key or "") if char.isdigit())
        sap_settings = self.config.get("sap_terminal_api", {}) or {}
        if self._is_sap_homologation_discharge(transport, sap_settings):
            return self._import_homologation_transport_invoice(transport, normalized_key)

        transport_id = str(transport.get("TransporteId") or "").strip()
        existing_nf = self._rows_by_values(
            "Notas Fiscais Transporte",
            ("ChaveAcesso", "NotaFiscalId", "Numero"),
            {normalized_key},
            limit=50,
        )
        if not existing_nf and normalized_key:
            try:
                existing_nf = (
                    self.fetch_rows(
                        "Notas Fiscais Transporte",
                        limit=50,
                        search_text=normalized_key,
                    )
                    or []
                )
            except Exception:
                existing_nf = []
        for row in existing_nf:
            row_key = "".join(char for char in str(row.get("ChaveAcesso") or "") if char.isdigit())
            row_id = str(row.get("NotaFiscalId") or "").strip()
            same_key = row_key == normalized_key or row_id == normalized_key
            if not same_key:
                continue
            same_transport = str(row.get("TransporteId") or "").strip() == transport_id
            if same_transport:
                raise ValueError("Esta NF-e ja esta vinculada ao transporte.")
            raise ValueError("Esta NF-e ja existe na base (chave de acesso duplicada).")

        importer = TransportInvoiceXmlService(
            self.config,
            row_provider=lambda table: self.service.fetch_rows(table, limit=500),
            certificate_password=certificate_password,
        )
        values = importer.import_by_access_key(transport, normalized_key)
        if (
            sap_settings.get("enabled", False)
            and str(transport.get("TipoOperacao") or "").strip().casefold() == "descarga"
        ):
            self._ensure_sap_lookup_cache()
        return self.add_rows("Notas Fiscais Transporte", [values])

    def _import_homologation_transport_invoice(self, transport: dict, invoice_number: str):
        if not invoice_number:
            raise ValueError("Informe o numero da NF-e para consulta SAP.")
        transport_id = str(transport.get("TransporteId") or "").strip()
        if not transport_id:
            raise ValueError("Transporte sem identificacao.")
        existing_nf = self._rows_by_values(
            "Notas Fiscais Transporte",
            ("TransporteId", "Numero", "NotaFiscalId"),
            {transport_id, invoice_number},
            limit=50,
        )
        for row in existing_nf:
            same_transport = str(row.get("TransporteId") or "").strip() == transport_id
            same_invoice = self._digits(row.get("Numero")) == invoice_number
            if same_transport and same_invoice:
                raise ValueError("Esta NF-e ja esta vinculada ao transporte.")
        self._ensure_sap_lookup_cache()
        row = self.prepare_new_row(
            "Notas Fiscais Transporte",
            {
                "TransporteId": transport_id,
                "Numero": str(int(invoice_number)) if invoice_number.isdigit() else invoice_number,
                "ChaveAcesso": "",
                "XMLStatus": "Dispensado homologacao SAP",
                "Status": "Aguardando SAP",
            },
        )
        return self.add_rows("Notas Fiscais Transporte", [row])

    def _is_sap_homologation_discharge(
        self,
        transport: dict,
        sap_settings: dict,
    ) -> bool:
        return (
            bool(sap_settings.get("enabled", False))
            and str(sap_settings.get("environment") or "homologacao").strip().casefold()
            == "homologacao"
            and str(transport.get("TipoOperacao") or "").strip().casefold() == "descarga"
        )

    def consult_transport_invoices_on_sap(self, transport: dict):
        sap_settings = self.config.get("sap_terminal_api", {}) or {}
        if not sap_settings.get("enabled", False):
            raise ValueError(
                "A integracao SAP/Fiori esta desativada em Configuracoes > SAP/Fiori."
            )
        service = self.container.sap_terminal_event_service
        service.register()
        self._ensure_sap_lookup_cache()
        invoices = self._transport_invoices(transport)
        if not invoices:
            raise ValueError("Nenhuma NF-e vinculada a este transporte para consultar no SAP.")
        payloads = []
        for invoice in invoices:
            payload = dict(invoice)
            payload["transport_record"] = transport
            payloads.append(payload)
        response_rows = service.handle_consult_many(payloads)
        return {
            "transport": self.service.find_transport(transport),
            "invoices": invoices,
            "sap_rows": response_rows,
            "sap_errors": [],
            "sap_action": "Consulta SAP",
        }
        response_rows = []
        errors = []
        for invoice in invoices:
            payload = dict(invoice)
            payload["transport_record"] = transport
            try:
                response_rows.extend(service.handle_consult(payload))
            except Exception as error:  # noqa: BLE001 - precisa seguir para as demais NFs
                errors.append(
                    {
                        "invoice": self._first_value(invoice, "Numero", "NF", "Número NF")
                        or self._digits(invoice.get("ChaveAcesso")),
                        "message": str(error),
                    }
                )
        return {
            "transport": self.service.find_transport(transport),
            "invoices": invoices,
            "sap_rows": response_rows,
            "sap_errors": errors,
            "sap_action": "Consulta SAP",
        }

    def receive_transport_lots_on_sap(self, transport: dict):
        sap_settings = self.config.get("sap_terminal_api", {}) or {}
        if not sap_settings.get("enabled", False):
            raise ValueError(
                "A integracao SAP/Fiori esta desativada em Configuracoes > SAP/Fiori."
            )
        service = self.container.sap_terminal_event_service
        service.register()
        lots = self._transport_sap_lots(transport)
        if not lots:
            raise ValueError(
                "Nenhum lote SAP vinculado a este transporte. Execute Consulta SAP primeiro."
            )
        response_rows = []
        for lot in lots:
            payload = self._receipt_payload_from_lot(lot, transport)
            response_rows.extend(service.handle_receipt(payload))
        return {
            "transport": self.service.find_transport(transport),
            "lots": lots,
            "sap_rows": response_rows,
            "sap_action": "Recebimento SAP",
        }

    def refresh_transport_invoice(
        self,
        transport: dict,
        invoice: dict,
        source: str = "both",
    ) -> dict:
        """Atualiza uma NF do transporte pela origem escolhida."""
        source = str(source or "both").strip().casefold()
        if source not in {"sap", "xml", "both"}:
            raise ValueError("Origem de atualizacao invalida.")
        sap_rows = []
        xml_updated = False
        sap_settings = self.config.get("sap_terminal_api", {}) or {}
        service = None
        if source in {"sap", "both"} and sap_settings.get("enabled", False):
            service = self.container.sap_terminal_event_service
            service.register()
            payload = dict(invoice)
            payload["transport_record"] = transport
            payload["run_discharge_flow"] = False
            sap_rows = service.handle_consult(payload)
        elif source == "sap":
            raise ValueError(
                "A integracao SAP/Fiori esta desativada em Configuracoes > SAP/Fiori."
            )

        access_key = self._digits(invoice.get("ChaveAcesso"))
        if source in {"xml", "both"} and len(access_key) == 44:
            from app.services.transport_invoice_xml_service import TransportInvoiceXmlService

            importer = TransportInvoiceXmlService(
                self.config,
                row_provider=lambda table: self.service.fetch_rows(table, limit=500),
            )
            values = importer.import_by_access_key(transport, access_key)
            updated = dict(invoice)
            updated.update(values)
            if not str(updated.get("NotaFiscalId") or "").strip():
                updated["NotaFiscalId"] = access_key
            if self.get_table("Notas Fiscais Transporte") is not None:
                self.edit_rows("Notas Fiscais Transporte", [updated])
                xml_updated = True
        elif source == "xml":
            raise ValueError("Esta NF nao possui chave de acesso XML com 44 digitos.")

        if not sap_rows and not xml_updated:
            raise ValueError(
                "Nenhuma atualizacao foi realizada para esta NF."
            )
        return {
            "transport": self.service.find_transport(transport),
            "invoices": [invoice],
            "sap_rows": sap_rows,
            "xml_updated": xml_updated,
            "sap_errors": [],
            "sap_action": "Atualizacao NF",
        }

    def refresh_invoice_from_table(
        self,
        table_name: str,
        invoice: dict,
        source: str = "both",
    ) -> dict:
        """Atualiza NF exibida em qualquer view do Expedire/AppSheet."""
        transport = self._transport_for_operational_row(invoice)
        normalized = self._normalize_invoice_row(table_name, invoice, transport)
        return self.refresh_transport_invoice(transport, normalized, source=source)

    def refresh_transport_invoices_from_xml(self, transport: dict) -> dict:
        invoices = self._transport_invoices(transport)
        if not invoices:
            raise ValueError("Nenhuma NF-e vinculada a este transporte para atualizar pelo XML.")
        updated = []
        errors = []
        for invoice in invoices:
            try:
                result = self.refresh_transport_invoice(transport, invoice, source="xml")
                if result.get("xml_updated"):
                    updated.append(invoice)
            except Exception as error:  # noqa: BLE001 - continua nas demais NFs
                errors.append(
                    {
                        "invoice": self._first_value(invoice, "Numero", "NF", "Número NF")
                        or self._digits(invoice.get("ChaveAcesso")),
                        "message": str(error),
                    }
                )
        if not updated and errors:
            raise ValueError(errors[0]["message"])
        return {
            "transport": self.service.find_transport(transport),
            "invoices": invoices,
            "sap_rows": [],
            "xml_updated": bool(updated),
            "xml_updated_count": len(updated),
            "sap_errors": errors,
            "sap_action": "Atualizacao XML",
        }

    def refresh_transport_lot(self, transport: dict, lot: dict) -> dict:
        """Consulta SAP da NF do lote e grava somente o lote clicado."""
        sap_settings = self.config.get("sap_terminal_api", {}) or {}
        if not sap_settings.get("enabled", False):
            raise ValueError(
                "A integracao SAP/Fiori esta desativada em Configuracoes > SAP/Fiori."
            )
        invoice_number = self._first_value(
            lot,
            "Numero",
            "NF",
            "Número NF",
            "Numero NF",
            "Documento",
            "NFEVigente",
            "NFE",
        )
        if not self._digits(invoice_number):
            raise ValueError("Este lote nao possui numero de NF para consulta SAP.")

        service = self.container.sap_terminal_event_service
        service.register()
        payload = {
            "Numero": invoice_number,
            "NF": invoice_number,
            "transport_record": transport,
            "upload_consulted_lots": False,
            "run_discharge_flow": False,
        }
        rows = service.handle_consult(payload)
        lot_rows = [
            row
            for row in rows
            if self._sap_response_matches_lot(row.data or {}, lot)
        ]
        if not lot_rows:
            raise ValueError("O SAP nao retornou dados para este lote.")
        updated_lots = service.upload_consulted_lots(lot_rows, invoice_context=payload)
        return {
            "transport": self.service.find_transport(transport),
            "lots": updated_lots,
            "sap_rows": lot_rows,
            "sap_errors": [],
            "sap_action": "Atualizacao lote",
        }

    def refresh_lot_from_table(self, _table_name: str, lot: dict) -> dict:
        """Atualiza lote exibido em qualquer view do Expedire/AppSheet."""
        transport = self._transport_for_operational_row(lot)
        return self.refresh_transport_lot(transport, lot)

    def _normalize_invoice_row(
        self,
        table_name: str,
        invoice: dict,
        transport: dict,
    ) -> dict:
        row = dict(invoice)
        if not self._first_value(row, "TransporteId", "Transporte"):
            row["TransporteId"] = self._first_value(
                transport,
                "TransporteId",
                "IdLegado",
                "_Id",
                "NumeroTransporte",
            )
        return row

    def _transport_for_operational_row(self, row: dict) -> dict:
        direct = self._transport_from_direct_values(row)
        if direct:
            return direct
        via_invoice = self._transport_from_invoice_number(row)
        if via_invoice:
            return via_invoice
        raise ValueError(
            "Nao foi possivel localizar o transporte relacionado a esta linha. "
            "Atualize pelo transporte ou sincronize as bases relacionadas."
        )

    def _transport_from_direct_values(self, row: dict) -> dict:
        from app.services.appsheet.lotes_operacionais import split_transport_ids

        value_columns = (
            "TransporteId",
            "Transporte",
            "Transportes",
            "TransporteEntrada",
            "Transporte de Entrada",
            "Carregamento",
            "Descarga",
            "NumeroTransporte",
        )
        candidates: list[str] = []
        for column in value_columns:
            raw = row.get(column)
            if raw in (None, ""):
                continue
            if column == "Transportes":
                candidates.extend(split_transport_ids(raw))
            else:
                text = str(raw).strip()
                if text:
                    candidates.append(text)
        if not candidates:
            return {}
        for candidate in candidates:
            normalized = self._normalize_ref(candidate)
            digits = self._digits(candidate)
            for table_name in ("Transportes", "Agendamentos"):
                rows = self._rows_by_values(
                    table_name,
                    (
                        "TransporteId",
                        "IdLegado",
                        "_Id",
                        "Row Id",
                        "NumeroTransporte",
                        "Transporte",
                    ),
                    {candidate, digits} - {""},
                    limit=20,
                )
                if not rows:
                    try:
                        rows = self.fetch_rows(table_name, limit=20, search_text=candidate) or []
                    except Exception:
                        rows = []
                for transport in rows:
                    values = (
                        transport.get("TransporteId"),
                        transport.get("IdLegado"),
                        transport.get("_Id"),
                        transport.get("Row Id"),
                        transport.get("NumeroTransporte"),
                        transport.get("Transporte"),
                    )
                    if any(self._normalize_ref(value) == normalized for value in values):
                        return self.service.find_transport(transport)
                    if digits and any(self._digits(value) == digits for value in values):
                        return self.service.find_transport(transport)
        return {}

    def _transport_from_invoice_number(self, row: dict) -> dict:
        invoice_digits = self._digits(
            self._first_value(
                row,
                "Numero",
                "NF",
                "Número NF",
                "Numero NF",
                "NotaFiscal",
                "Documento",
                "NFEVigente",
                "NFE",
            )
        )
        if not invoice_digits:
            return {}
        invoices = self._rows_by_values(
            "Notas Fiscais Transporte",
            ("Numero", "NF", "Número NF", "Documento", "NotaFiscalId"),
            {invoice_digits},
            limit=50,
        )
        if not invoices:
            try:
                invoices = (
                    self.fetch_rows(
                        "Notas Fiscais Transporte",
                        limit=50,
                        search_text=invoice_digits,
                    )
                    or []
                )
            except Exception:
                invoices = []
        for invoice in invoices:
            values = (
                invoice.get("Numero"),
                invoice.get("NF"),
                invoice.get("Número NF"),
                invoice.get("Documento"),
            )
            if not any(self._digits(value) == invoice_digits for value in values):
                continue
            transport = self._transport_from_direct_values(invoice)
            if transport:
                return transport
        lots = []
        for table_name in ("Estoque Atual", "Lotes Operacionais"):
            lots.extend(
                self._rows_by_values(
                    table_name,
                    ("NF", "NFEVigente", "NFE", "SapRef", "Número NF", "Numero NF"),
                    {invoice_digits},
                    limit=50,
                )
            )
        for lot in lots:
            values = (lot.get("NF"), lot.get("NFEVigente"), lot.get("NFE"), lot.get("SapRef"))
            if not any(self._digits(value) == invoice_digits for value in values):
                continue
            transport = self._transport_from_direct_values(lot)
            if transport:
                return transport
        return {}

    def _ensure_sap_lookup_cache(self) -> None:
        for table_name in ("Motoristas", "Carretas", "Veiculos"):
            try:
                if not self.has_local_data(table_name):
                    self.sync_table(table_name)
            except Exception:
                continue

    def _transport_invoices(self, transport: dict) -> list[dict]:
        needles = {
            self._normalize_ref(transport.get(column))
            for column in ("TransporteId", "NumeroTransporte", "Transporte", "_Id", "Row Id")
            if self._normalize_ref(transport.get(column))
        }
        digit_needles = {
            self._digits(transport.get(column))
            for column in ("TransporteId", "NumeroTransporte", "Transporte")
            if self._digits(transport.get(column))
        }
        rows = self._rows_by_values(
            "Notas Fiscais Transporte",
            ("TransporteId", "Transporte", "NumeroTransporte"),
            needles | digit_needles,
            limit=500,
        )
        matches = []
        for row in rows:
            values = (row.get("TransporteId"), row.get("Transporte"), row.get("NumeroTransporte"))
            normalized = {self._normalize_ref(value) for value in values if self._normalize_ref(value)}
            digits = {self._digits(value) for value in values if self._digits(value)}
            if needles.intersection(normalized) or digit_needles.intersection(digits):
                matches.append(row)
        return matches

    def _transport_sap_lots(self, transport: dict) -> list[dict]:
        needles = {
            self._normalize_ref(transport.get(column))
            for column in ("TransporteId", "NumeroTransporte", "Transporte", "_Id", "Row Id")
            if self._normalize_ref(transport.get(column))
        }
        digit_needles = {
            self._digits(transport.get(column))
            for column in ("TransporteId", "NumeroTransporte", "Transporte")
            if self._digits(transport.get(column))
        }
        invoice_digits = {
            self._digits(invoice.get(column))
            for invoice in self._transport_invoices(transport)
            for column in ("Numero", "NF", "Número NF", "Documento")
            if self._digits(invoice.get(column))
        }
        search_needles = needles | digit_needles | invoice_digits
        rows = self._rows_by_values(
            "Base de Lotes",
            (
                "Transporte",
                "Descarga",
                "Carregamento",
                "Número NF",
                "Numero NF",
                "Documento",
                "NF",
            ),
            search_needles,
            limit=500,
        )
        if not rows and search_needles:
            for needle in list(search_needles)[:5]:
                try:
                    rows.extend(
                        self.fetch_rows("Base de Lotes", limit=100, search_text=needle) or []
                    )
                except Exception:
                    continue
        matches = []
        for row in rows:
            transport_values = (row.get("Transporte"), row.get("Descarga"), row.get("Carregamento"))
            normalized = {
                self._normalize_ref(value)
                for value in transport_values
                if self._normalize_ref(value)
            }
            digits = {self._digits(value) for value in transport_values if self._digits(value)}
            row_invoice_digits = {
                self._digits(row.get(column))
                for column in ("Número NF", "Numero NF", "Documento", "NF")
                if self._digits(row.get(column))
            }
            if (
                needles.intersection(normalized)
                or digit_needles.intersection(digits)
                or invoice_digits.intersection(row_invoice_digits)
            ):
                matches.append(row)
        return matches

    def _receipt_payload_from_lot(self, lot: dict, transport: dict) -> dict:
        payload = dict(lot)
        payload.update(
            {
                "invoice_number": self._first_value(lot, "Número NF", "Numero NF", "Documento", "NF"),
                "transport": self._first_value(lot, "Transporte", "Descarga", "Carregamento")
                or self._first_value(transport, "NumeroTransporte", "TransporteId", "Transporte"),
                "plate": self._first_value(lot, "Placa Veículo", "Placa Veiculo", "Placa")
                or self._first_value(transport, "VeiculoCarreta1Id", "Carreta 1", "Carreta"),
                "invoice_date": self._first_value(lot, "Data NF", "DT NF", "DataNotaFiscal"),
                "ag_re": self._first_value(lot, "Tipo NF", "AgRe", "AgReferencia"),
                "material": self._first_value(lot, "Material", "CodMaterial"),
                "batch": self._first_value(lot, "Lote", "Lotes"),
                "quantity": self._first_value(lot, "Quantidade", "Peso Corrigido", "PesoLote"),
                "unit": self._first_value(lot, "UnidadeMedida", "Unidade de Origem") or "KG",
                "gross_weight": self._first_value(lot, "PesoBruto", "Peso Corrigido", "Quantidade"),
                "weight_unit": self._first_value(lot, "UnidadePeso", "Unidade de Peso") or "KG",
            }
        )
        missing = [
            label
            for label, value in (
                ("NF", payload["invoice_number"]),
                ("transporte", payload["transport"]),
                ("placa", payload["plate"]),
                ("data da NF", payload["invoice_date"]),
                ("tipo NF AG/RE", payload["ag_re"]),
                ("material", payload["material"]),
                ("lote", payload["batch"]),
                ("quantidade", payload["quantity"]),
            )
            if not str(value or "").strip()
        ]
        if missing:
            lot_label = self._first_value(lot, "Lote", "Row Id") or "sem identificacao"
            raise ValueError(
                f"Lote {lot_label} sem campos obrigatorios para recebimento SAP: "
                + ", ".join(missing)
            )
        return payload

    @classmethod
    def _sap_response_matches_lot(cls, response: dict, lot: dict) -> bool:
        response_lot = cls._normalize_ref(cls._first_value(response, "Lote", "Lotes"))
        lot_value = cls._normalize_ref(cls._first_value(lot, "Lote", "Lotes", "LoteColetado"))
        if response_lot and lot_value and response_lot == lot_value:
            return True
        response_material = cls._digits(cls._first_value(response, "Material", "CodMaterial"))
        lot_material = cls._digits(cls._first_value(lot, "Material", "CodMaterial"))
        response_invoice = cls._digits(cls._first_value(response, "NotaFiscal", "Numero", "NF"))
        lot_invoice = cls._digits(
            cls._first_value(lot, "Número NF", "Numero NF", "Documento", "NF")
        )
        return bool(
            response_lot
            and lot_value
            and response_material
            and lot_material
            and response_invoice
            and lot_invoice
            and response_lot == lot_value
            and response_material == lot_material
            and response_invoice == lot_invoice
        )

    @staticmethod
    def _normalize_ref(value) -> str:
        return str(value or "").strip().strip('"').casefold()

    @staticmethod
    def _digits(value) -> str:
        return "".join(char for char in str(value or "") if char.isdigit())

    @staticmethod
    def _first_value(row: dict, *keys: str) -> str:
        for key in keys:
            value = row.get(key)
            if value not in (None, ""):
                return str(value).strip()
        return ""

    def add_transport_photo(self, transport: dict, image_path: str, description: str = ""):
        image_url = TransportPhotoService(self.config).upload(image_path)
        current_user = self.config.get("current_user", {}) or {}
        user_id = str(
            current_user.get("CPF")
            or current_user.get("id")
            or current_user.get("username")
            or current_user.get("Usuário")
            or ""
        ).strip()
        row = {
            "TransporteId": str(transport.get("TransporteId") or "").strip(),
            "Imagem": image_url,
            "Tipo": str(transport.get("TipoOperacao") or "").strip(),
            "Descricao": str(description or "").strip(),
            "DataHora": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
            "UsuarioId": user_id,
        }
        return self.add_rows("Fotos Transporte", [row])

    def register_lot_event(self, values: dict) -> dict:
        """Registra Evento do Lote (fonte unica para anomalia/reclassificacao/imagens)."""
        payload = dict(values or {})
        lote = self._first_value(payload, "Lote", "Lotes", "LoteColetado", "LoteRef")
        if lote and not str(payload.get("SapRef") or "").strip():
            base = self._find_base_lote_row(lote)
            if base:
                payload["SapRef"] = self._first_value(base, "Row Id", "Row ID", "_Id", "SapRef")
                payload.setdefault("Lote", lote)
        if not str(payload.get("Data Evento") or "").strip():
            payload["Data Evento"] = datetime.now().strftime("%d/%m/%Y %H:%M:%S")
        if not str(payload.get("Status") or "").strip():
            payload["Status"] = "Registrado"
        if not str(payload.get("Origem") or "").strip():
            payload["Origem"] = "Estoque"
        tipo_display = self._display_event_tipo(payload.get("Tipo Evento") or payload.get("TipoEvento"))
        if tipo_display:
            payload["Tipo Evento"] = tipo_display
        rows = self.add_rows("Eventos do Lote", [payload])
        event = rows[0] if rows else payload
        tipo_key = self._normalize_event_tipo(event.get("Tipo Evento") or event.get("TipoEvento"))
        if tipo_key in {"entrada", "recepcao"} or "entrada" in tipo_key or "recep" in tipo_key:
            lote_key = self._first_value(event, "Lote", "Lotes", "LoteId")
            if lote_key:
                self.refresh_lotes_tem_entrada({str(lote_key)})
        return event

    def add_lot_event_image(
        self,
        event: dict,
        image_path: str,
        *,
        tipo_anomalia: str = "",
        description: str = "",
    ) -> list[dict]:
        """Adiciona imagem filha de Eventos do Lote (Anomalia ou Reclassificacao)."""
        tipo_key = self._normalize_event_tipo(
            event.get("Tipo Evento") or event.get("TipoEvento")
        )
        if tipo_key not in {"anomalia", "avaria", "reclassificacao"}:
            raise ValueError(
                "Imagens so sao geradas para eventos do tipo Anomalia ou Reclassificacao."
            )
        if tipo_key in {"anomalia", "avaria"} and not str(tipo_anomalia or "").strip():
            raise ValueError("Informe o tipo de anomalia para a evidencia.")
        image_url = TransportPhotoService(self.config).upload(image_path)
        lote = self._first_value(event, "Lote", "Lotes", "LoteColetado", "LoteRef")
        evento_id = self._first_value(event, "EventoId")
        tipo_display = self._display_event_tipo(
            event.get("Tipo Evento") or event.get("TipoEvento")
        )
        row = {
            "EventoId": evento_id,
            "SapRef": self._first_value(event, "SapRef", "Row Id"),
            "LoteId": self._lote_id_from_lote(lote),
            "Lote": lote,
            "TipoEvento": tipo_display,
            "TipoAnomalia": str(tipo_anomalia or "").strip()
            if tipo_key in {"anomalia", "avaria"}
            else "",
            "Imagem": image_url,
            "Descricao": str(description or "").strip(),
            "DataHora": datetime.now().strftime("%d/%m/%Y %H:%M:%S"),
            "UsuarioId": self._current_user_value("CPF", "Email", "Nome"),
        }
        return self.add_rows("Imagens", [row])

    def apply_reclassificacao_lote_change(self, event: dict, novo_lote: str) -> dict:
        """Atualiza Lotes Operacionais quando a reclassificacao troca o numero do lote."""
        novo = str(novo_lote or "").strip()
        if not novo:
            raise ValueError("Informe o novo lote.")
        original = self._first_value(event, "Lote", "Lotes", "LoteColetado", "LoteRef")
        if not original:
            raise ValueError("Evento sem lote original.")
        if original == novo:
            return {
                "changed": False,
                "event": dict(event),
                "lote_original": original,
                "lote_novo": novo,
            }

        sap_ref = self._first_value(event, "SapRef", "Lote")
        operational = self._find_lote_operacional(original) or self._find_lote_operacional(sap_ref)
        if operational is None:
            raise ValueError(f"Lote '{original}' nao encontrado em Lotes Operacionais.")

        existing_novo = self._find_lote_operacional(novo)
        if existing_novo and self._first_value(existing_novo, "Lote") != self._first_value(
            operational, "Lote"
        ):
            raise ValueError(f"O lote '{novo}' ja existe em Lotes Operacionais.")

        updated_lot = dict(operational)
        updated_lot["Lote"] = novo
        updated_lot["LoteId"] = novo
        updated_lot["SapRefAtual"] = novo
        if not self._first_value(updated_lot, "LoteOriginal"):
            updated_lot["LoteOriginal"] = original
        self.edit_rows("Lotes Operacionais", [updated_lot])

        # Atualiza vinculos Notas Fiscais do Lote com o novo numero.
        links = self._rows_by_values(
            "Notas Fiscais do Lote",
            ("LoteId", "Lote"),
            {original},
            limit=200,
        )
        link_updates = []
        from app.services.appsheet.lotes_operacionais import make_lote_nota_fiscal_id

        for link in links:
            if self._first_value(link, "LoteId", "Lote") != original:
                continue
            updated_link = dict(link)
            nf = self._first_value(link, "NF", "NotaFiscalId")
            updated_link["LoteId"] = novo
            updated_link["LoteNotaFiscalId"] = make_lote_nota_fiscal_id(novo, nf) or link.get(
                "LoteNotaFiscalId"
            )
            # Remove campos denormalizados legados da juncao.
            for obsolete in (
                "Lote",
                "NF",
                "Serie",
                "ChaveAcesso",
                "TipoNota",
                "TipoVinculo",
                "NaturezaOperacao",
                "DataEmissao",
                "DataRecepcao",
                "Cliente",
                "NomeCliente",
                "Material",
                "Peso",
                "StatusFiscalVinculo",
                "StatusOperacionalVinculo",
                "StatusBloqueioVinculo",
                "SapRef",
                "EhAtual",
                "Origem",
            ):
                updated_link.pop(obsolete, None)
            link_updates.append(updated_link)
        if link_updates:
            self.edit_rows("Notas Fiscais do Lote", link_updates)

        updated_event = dict(event)
        updated_event["Lote"] = novo
        updated_event["SapRef"] = novo
        updated_event["LoteOriginal"] = original
        updated_event["LoteNovo"] = novo
        note = self._first_value(event, "Observacao")
        change_note = f"Reclassificacao de lote: {original} -> {novo}"
        updated_event["Observacao"] = (
            f"{note}\n{change_note}".strip() if note else change_note
        )
        if self.get_table("Eventos do Lote") is not None:
            self.edit_rows("Eventos do Lote", [updated_event])

        return {
            "changed": True,
            "event": updated_event,
            "lote": updated_lot,
            "lote_original": original,
            "lote_novo": novo,
        }

    def _find_lote_operacional(self, lote: str) -> dict | None:
        lote_key = str(lote or "").strip()
        if not lote_key:
            return None
        rows = self._rows_by_values(
            "Lotes Operacionais",
            ("Lote", "LoteId", "SapRefAtual"),
            {lote_key},
            limit=20,
        )
        for row in rows:
            if self._first_value(row, "Lote", "LoteId", "SapRefAtual") == lote_key:
                return row
        return None

    def _find_base_lote_by_sap_ref(self, sap_ref: str) -> dict | None:
        return self._find_lote_operacional(sap_ref)

    def _find_base_lote_row(self, lote: str) -> dict | None:
        return self._find_lote_operacional(lote)

    def _find_row_by_key(self, table_name: str, key_column: str, key_value: str) -> dict | None:
        needle = str(key_value or "").strip()
        if not needle:
            return None
        rows = self._rows_by_values(table_name, (key_column,), {needle}, limit=20)
        for row in rows:
            if str(row.get(key_column) or "").strip() == needle:
                return row
        try:
            rows = self.service.fetch_rows(table_name, limit=20, search_text=needle) or []
        except Exception:
            return None
        for row in rows:
            if str(row.get(key_column) or "").strip() == needle:
                return row
        return None

    @staticmethod
    def _lote_id_from_lote(lote: str | None) -> str:
        return lotes_lote_id_from_lote(lote)

    @staticmethod
    def _normalize_event_tipo(value) -> str:
        text = str(value or "").strip().casefold()
        for source, target in (
            ("ç", "c"),
            ("ã", "a"),
            ("á", "a"),
            ("é", "e"),
            ("í", "i"),
            ("ó", "o"),
            ("ú", "u"),
        ):
            text = text.replace(source, target)
        return " ".join(text.split())

    @classmethod
    def _display_event_tipo(cls, value) -> str:
        key = cls._normalize_event_tipo(value)
        mapping = {
            "anomalia": "Anomalia",
            "avaria": "Anomalia",
            "reclassificacao": "Reclassificação",
            "entrada": "Entrada",
            "saida": "Saida",
            "movimentacao": "Movimentacao",
        }
        return mapping.get(key, str(value or "").strip())

    def delete_transport_photo(self, photo: dict):
        source_table = str(photo.get("__source_table") or "Fotos Transporte")
        table = self.get_table(source_table)
        if table is None:
            raise ValueError("Tabela do registro fotografico nao encontrada.")
        keys = {key: photo.get(key, "") for key in table.key_columns}
        return self.delete_rows(source_table, [keys])

    def export_transport_checklist_pdf(self, transport: dict) -> str:
        from app.services.appsheet.table_views import references_for
        from app.services.checklist_pdf_service import ChecklistPdfService

        invoices: list[dict] = []
        lots: list[dict] = []
        checklists: list[dict] = []
        for reference in references_for("Transportes"):
            if not reference.reverse:
                continue
            rows = self.find_related(reference, transport, limit=500)
            if reference.target_table == "Notas Fiscais Transporte":
                invoices.extend(rows)
            elif reference.target_table in {"Base de Lotes", "Eventos do Lote"}:
                lots.extend(rows)
            elif "CheckList" in reference.target_table or "Checklist" in reference.target_table:
                checklists.extend(rows)

        return ChecklistPdfService(self.config).export_transport_checklist(
            transport,
            invoices=_dedupe_rows(invoices),
            lots=_dedupe_rows(lots),
            checklists=_dedupe_rows(checklists),
        )

    def export_operational_checklist_pdf(self, table_name: str, checklist: dict) -> str:
        from app.services.appsheet.checklists_operacionais import OPERATIONAL_CHECKLIST_BY_TABLE
        from app.services.checklist_pdf_service import ChecklistPdfService

        spec = OPERATIONAL_CHECKLIST_BY_TABLE[table_name]
        transport = self._find_transport_for_checklist(checklist)
        path = ChecklistPdfService(self.config).export_operational_checklist(
            table_name,
            checklist,
            transport=transport,
        )
        updated = dict(checklist)
        updated["PDFArquivo"] = path
        self.edit_rows(table_name, [updated])
        return path

    def _find_transport_for_checklist(self, checklist: dict) -> dict:
        transport_id = str(checklist.get("TransporteId") or "").strip()
        if not transport_id:
            return {}
        rows = self._rows_by_values(
            "Transportes",
            ("TransporteId", "NumeroTransporte", "Transporte", "_Id", "Row Id"),
            {transport_id},
            limit=20,
        )
        for row in rows:
            candidates = (
                row.get("TransporteId"),
                row.get("NumeroTransporte"),
                row.get("Transporte"),
                row.get("_Id"),
                row.get("Row Id"),
            )
            if any(str(candidate or "").strip() == transport_id for candidate in candidates):
                return row
        return {"TransporteId": transport_id}
