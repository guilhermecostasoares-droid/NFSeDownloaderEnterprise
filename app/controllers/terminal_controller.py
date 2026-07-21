from datetime import datetime

from app.controllers.base_controller import BaseController
from app.repositories.appsheet_cache_repository import AppSheetCacheRepository
from app.services.appsheet.appsheet_manifest import get_manifest
from app.services.appsheet.formula_engine import FormulaEngine
from app.services.appsheet.schedule_service import SCHEDULE_SOURCES, ScheduleService
from app.services.appsheet.terminal_backend import (
    build_terminal_client,
    is_terminal_configured,
    resolve_backend_name,
)
from app.services.appsheet.terminal_service import TerminalService
from app.services.appsheet.window_schedule_service import (
    WindowScheduleService,
    parse_window_datetime,
)
from app.services.transport_photo_service import TransportPhotoService

SCHEDULE_TABLES = [source.table for source in SCHEDULE_SOURCES]


def _dedupe_rows(rows: list[dict]) -> list[dict]:
    seen: set[str] = set()
    result: list[dict] = []
    for row in rows:
        key = str(
            row.get("NotaFiscalId")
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


class TerminalController(BaseController):
    """Controller do módulo Terminal sobre SQLite local."""

    def __init__(self, container):
        super().__init__(container)
        self._service = None
        self._cache = None
        self._client = None
        self._formula_engine = None

    @property
    def manifest(self):
        return get_manifest()

    @property
    def cache(self) -> AppSheetCacheRepository:
        if self._cache is None:
            self._cache = AppSheetCacheRepository(self.container.database)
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
            )
        return self._service

    @property
    def formula_engine(self) -> FormulaEngine:
        if self._formula_engine is None:
            self._formula_engine = FormulaEngine(
                lambda table_name: self.service.fetch_rows(table_name, limit=None)
            )
        return self._formula_engine

    def backend_name(self) -> str:
        return resolve_backend_name(self.config)

    def _build_client(self):
        if self._client is not None:
            return self._client
        self._client = build_terminal_client(
            self.config,
            database=self.container.database,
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
        search_text: str = "",
        column_filters=None,
        force_remote: bool = False,
    ):
        return self.service.fetch_rows(
            table_name,
            limit=limit,
            search_text=search_text,
            column_filters=column_filters,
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

    def ensure_related_tables(self, table_name: str):
        """Garante cache das tabelas filhas usadas nas abas Related do detalhe."""
        return self.service.ensure_related_tables(table_name)

    def sync_transport_detail(self, transport: dict):
        self.service.sync_transport_detail(transport)
        return self.service.find_transport(transport)

    def find_related(self, reference, source_record, *, limit: int = 1000):
        return self.service.find_related(reference, source_record, limit=limit)

    def display_record(self, table_name: str, record: dict):
        return self.service.enrich_record(table_name, record)

    def references_for(self, table_name: str):
        return self.service.references_for(table_name)

    def filter_columns_for(self, table_name: str):
        return self.service.filter_columns_for(table_name)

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
        rows = self.service.fetch_rows(target_table, limit=None)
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
        return options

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
                "VeiculoCarreta1Id": trailer,
                "VeiculoCarreta2Id": trailer2,
                "Status": "Aguardando NF-e",
                "Destino": "25284506000443",
            },
        )
        result = self.add_rows("Transportes", [row])
        return (result or [row])[0]

    @staticmethod
    def _normalize_plate(value: str) -> str:
        return str(value or "").strip().upper().replace("-", "").replace(" ", "")

    def edit_rows(self, table_name: str, rows):
        return self.service.edit_rows(table_name, rows)

    def available_windows(self, operation: str, day, *, transport: dict | None = None):
        schedule = WindowScheduleService(
            lambda table_name: self.service.fetch_rows(table_name, limit=None)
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
        schedule = WindowScheduleService(
            lambda table_name: self.service.fetch_rows(table_name, limit=None)
        )
        if not schedule.is_available(operation, starts_at, ignore_transport=transport):
            raise ValueError("Esta janela nao esta mais disponivel.")
        date_time = starts_at.strftime("%d/%m/%Y %H:%M:%S")
        updated = dict(transport)
        updated.update(
            {
                "DataAgendamento": date_time,
                "DataPrevista": date_time,
                "Status": "Aguardando Motorista",
            }
        )
        return self.edit_rows("Transportes", [updated])

    def delete_rows(self, table_name: str, keys):
        return self.service.delete_rows(table_name, keys)

    def delete_transport(self, transport: dict):
        table = self.get_table("Transportes")
        if table is None:
            raise ValueError("Tabela Transportes nao encontrada.")
        keys = {key: transport.get(key, "") for key in table.key_columns}
        if not any(str(value or "").strip() for value in keys.values()):
            keys = dict(transport)
        return self.delete_rows("Transportes", [keys])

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
        for row in self.fetch_rows("Notas Fiscais Transporte", limit=None):
            if (
                str(row.get("TransporteId") or "").strip() == transport_id
                and "".join(char for char in str(row.get("ChaveAcesso") or "") if char.isdigit())
                == normalized_key
            ):
                raise ValueError("Esta NF-e ja esta vinculada ao transporte.")

        importer = TransportInvoiceXmlService(
            self.config,
            row_provider=lambda table: self.service.fetch_rows(table, limit=None),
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
        for row in self.fetch_rows("Notas Fiscais Transporte", limit=None):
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

    def refresh_transport_invoice(self, transport: dict, invoice: dict) -> dict:
        """Atualiza uma NF do transporte via SAP e XML quando houver chave."""
        sap_rows = []
        xml_updated = False
        sap_settings = self.config.get("sap_terminal_api", {}) or {}
        service = None
        if sap_settings.get("enabled", False):
            service = self.container.sap_terminal_event_service
            service.register()
            payload = dict(invoice)
            payload["transport_record"] = transport
            payload["run_discharge_flow"] = False
            sap_rows = service.handle_consult(payload)

        access_key = self._digits(invoice.get("ChaveAcesso"))
        if len(access_key) == 44:
            from app.services.transport_invoice_xml_service import TransportInvoiceXmlService

            importer = TransportInvoiceXmlService(
                self.config,
                row_provider=lambda table: self.service.fetch_rows(table, limit=None),
            )
            values = importer.import_by_access_key(transport, access_key)
            updated = dict(invoice)
            updated.update(values)
            if self.get_table("Notas Fiscais Transporte") is not None:
                self.edit_rows("Notas Fiscais Transporte", [updated])
                xml_updated = True

        if not sap_rows and not xml_updated:
            raise ValueError(
                "Esta NF nao possui chave XML e a integracao SAP/Fiori esta desativada."
            )
        return {
            "transport": self.service.find_transport(transport),
            "invoices": [invoice],
            "sap_rows": sap_rows,
            "xml_updated": xml_updated,
            "sap_errors": [],
            "sap_action": "Atualizacao NF",
        }

    def refresh_invoice_from_table(self, table_name: str, invoice: dict) -> dict:
        """Atualiza NF exibida em qualquer view do Expedire/AppSheet."""
        transport = self._transport_for_operational_row(invoice)
        normalized = self._normalize_invoice_row(table_name, invoice, transport)
        return self.refresh_transport_invoice(transport, normalized)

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
            "NÃºmero NF",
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
        if table_name == "Entradas":
            row.setdefault(
                "NotaFiscalId",
                self._first_value(invoice, "NotaFiscalId", "Row Id", "_Id", "Chave", "NF"),
            )
            row.setdefault("Numero", self._first_value(invoice, "Numero", "NF", "NotaFiscal"))
            row.setdefault(
                "ChaveAcesso",
                self._first_value(invoice, "ChaveAcesso", "Chave", "Chave NF-e"),
            )
            row.setdefault(
                "DataEmissao",
                self._first_value(invoice, "DataEmissao", "Data Emissao", "Data EmissÃ£o"),
            )
            row.setdefault(
                "PesoBruto",
                self._first_value(invoice, "PesoBruto", "Peso Nf-e", "Peso NF-e"),
            )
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
        value_columns = (
            "TransporteId",
            "Transporte",
            "TransporteEntrada",
            "Transporte de Entrada",
            "Carregamento",
            "Descarga",
            "NumeroTransporte",
        )
        candidates = [
            str(row.get(column) or "").strip()
            for column in value_columns
            if str(row.get(column) or "").strip()
        ]
        if not candidates:
            return {}
        transports = []
        for table_name in ("Transportes", "Agendamentos", "Descarga"):
            try:
                transports.extend(self.fetch_rows(table_name, limit=None))
            except Exception:
                continue
        for candidate in candidates:
            normalized = self._normalize_ref(candidate)
            digits = self._digits(candidate)
            for transport in transports:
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
                "NÃºmero NF",
                "Numero NF",
                "NotaFiscal",
                "Documento",
                "NFEVigente",
                "NFE",
            )
        )
        if not invoice_digits:
            return {}
        invoices = self.fetch_rows("Notas Fiscais Transporte", limit=None)
        for invoice in invoices:
            values = (
                invoice.get("Numero"),
                invoice.get("NF"),
                invoice.get("NÃºmero NF"),
                invoice.get("Documento"),
            )
            if not any(self._digits(value) == invoice_digits for value in values):
                continue
            transport = self._transport_from_direct_values(invoice)
            if transport:
                return transport
        lots = self.fetch_rows("Entrada de lotes", limit=None)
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
        rows = self.fetch_rows("Notas Fiscais Transporte", limit=None)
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
        rows = self.fetch_rows("Base de Lotes", limit=None)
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
            cls._first_value(lot, "NÃºmero NF", "Numero NF", "Documento", "NF")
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
            elif reference.target_table in {"Base de Lotes", "Coletas", "Entrada de lotes"}:
                lots.extend(rows)
            elif "CheckList" in reference.target_table or "Checklist" in reference.target_table:
                checklists.extend(rows)

        legacy_table = "Agendamentos" if str(transport.get("TipoOperacao") or "").casefold() == "carregamento" else "Descarga"
        for reference in references_for(legacy_table):
            rows = self.find_related(reference, transport, limit=500)
            if reference.target_table == "Entradas":
                invoices.extend(rows)
            elif reference.target_table in {"Base de Lotes", "Entrada de lotes", "Coleta SaÃ­da"}:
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
        for row in self.fetch_rows("Transportes", limit=None):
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

    def fetch_schedule(self, mode: str, current_day, *, sync_remote: bool = False):
        from datetime import timedelta

        if sync_remote:
            self.sync_schedule_tables()

        def row_provider(table_name: str):
            return self.service.fetch_rows(table_name, limit=None)

        schedule = ScheduleService(row_provider=row_provider)
        events_by_source = {}
        if mode == "week":
            week_start = current_day - timedelta(days=current_day.weekday())
            week_days = [week_start + timedelta(days=offset) for offset in range(7)]
            for source in SCHEDULE_SOURCES:
                events_by_source[source.operation_type or source.table] = schedule.fetch_week_events(
                    source,
                    week_start,
                )
            return {
                "mode": "week",
                "day": current_day,
                "week_start": week_start,
                "week_days": week_days,
                "events_by_source": events_by_source,
                "from_cache": True,
            }

        if mode == "month":
            month_start = current_day.replace(day=1)
            for source in SCHEDULE_SOURCES:
                events_by_source[source.operation_type or source.table] = schedule.fetch_month_events(
                    source,
                    month_start,
                )
            return {
                "mode": "month",
                "day": current_day,
                "month_start": month_start,
                "events_by_source": events_by_source,
                "from_cache": True,
            }

        for source in SCHEDULE_SOURCES:
            events_by_source[source.operation_type or source.table] = schedule.fetch_day_events(
                source,
                current_day,
            )
        return {
            "mode": "day",
            "day": current_day,
            "events_by_source": events_by_source,
            "from_cache": True,
        }

    def fetch_programacoes_schedule(self, mode: str, current_day, *, sync_remote: bool = False):
        from datetime import timedelta

        from app.services.appsheet.programacao_schedule import ProgramacaoScheduleService

        if sync_remote:
            self.service.sync_tables(["Programações"])

        schedule = ProgramacaoScheduleService(
            row_provider=lambda table: self.service.fetch_rows(table, limit=None)
        )
        if mode == "week":
            week_start = current_day - timedelta(days=current_day.weekday())
            week_days = [week_start + timedelta(days=offset) for offset in range(7)]
            return {
                "mode": "week",
                "day": current_day,
                "week_start": week_start,
                "week_days": week_days,
                "events": schedule.fetch_week(week_start),
            }
        if mode == "month":
            month_start = current_day.replace(day=1)
            return {
                "mode": "month",
                "day": current_day,
                "month_start": month_start,
                "events": schedule.fetch_month(month_start),
            }
        return {
            "mode": "day",
            "day": current_day,
            "events": schedule.fetch_day(current_day),
        }
