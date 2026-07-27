from __future__ import annotations

import hashlib
from collections.abc import Callable
from datetime import date, datetime
from typing import Any

from app.automation.sap.terminal_api_service import (
    SapTerminalApiClient,
    SapTerminalConfig,
    SapTerminalItem,
    SapTerminalResponseRow,
)
from app.core.events import (
    EXPEDIRE_DISCHARGE_ANOTHER_INVOICE_REQUESTED,
    EXPEDIRE_DISCHARGE_SCHEDULE_WINDOW_REQUESTED,
    EXPEDIRE_SAP_BLOCK_REQUESTED,
    EXPEDIRE_SAP_CONSULT_REQUESTED,
    EXPEDIRE_SAP_DISCHARGE_VEHICLE_RESOLVED,
    EXPEDIRE_SAP_EXPEDITION_REQUESTED,
    EXPEDIRE_SAP_RECEIPT_REQUESTED,
    EXPEDIRE_TERMINAL_ROWS_ADDED,
)
from app.services.appsheet.window_schedule_service import WindowScheduleService


class SapTerminalEventService:
    """Orquestra eventos Expedire para a API SAP/Fiori dos Terminais."""

    def __init__(
        self,
        config: dict[str, Any] | Callable[[], dict[str, Any]],
        *,
        event_bus: Any,
        terminal_service: Any | Callable[[], Any],
        api_client: SapTerminalApiClient | None = None,
        logger: Any | None = None,
    ):
        self._config = config
        self.event_bus = event_bus
        self._terminal_service = terminal_service
        self.api_client = api_client
        self._external_api_client = api_client is not None
        self._api_client_signature = None
        self.logger = logger
        self._registered = False

    def register(self) -> None:
        if self._registered:
            return
        self.event_bus.subscribe(EXPEDIRE_TERMINAL_ROWS_ADDED, self._on_terminal_rows_added)
        self.event_bus.subscribe(EXPEDIRE_SAP_RECEIPT_REQUESTED, self.handle_receipt)
        self.event_bus.subscribe(EXPEDIRE_SAP_EXPEDITION_REQUESTED, self.handle_expedition)
        self.event_bus.subscribe(EXPEDIRE_SAP_BLOCK_REQUESTED, self.handle_block)
        self.event_bus.subscribe(EXPEDIRE_SAP_CONSULT_REQUESTED, self.handle_consult)
        self._registered = True

    def handle_receipt(self, payload: dict[str, Any] | None) -> list[SapTerminalResponseRow]:
        return self._submit_operation("R", payload)

    def handle_expedition(self, payload: dict[str, Any] | None) -> list[SapTerminalResponseRow]:
        return self._submit_operation("E", payload)

    def handle_block(self, payload: dict[str, Any] | None) -> list[SapTerminalResponseRow]:
        return self._submit_operation("B", payload)

    def handle_consult(self, payload: dict[str, Any] | None) -> list[SapTerminalResponseRow]:
        if not self._enabled():
            return []
        data = dict(payload or {})
        transport = data.get("transport_record")
        if not isinstance(transport, dict):
            transport = self._transport_for_invoice(data)
            data["transport_record"] = transport
        # Descarga: consulta unica com todas as NFs do transporte.
        if self._is_discharge_transport(transport or {}):
            invoices = self._invoices_for_transport(transport or {})
            if len(invoices) > 1:
                payloads = []
                for invoice in invoices:
                    item = dict(invoice)
                    item["transport_record"] = transport
                    item["run_discharge_flow"] = data.get("run_discharge_flow", True)
                    item["upload_consulted_lots"] = data.get("upload_consulted_lots", True)
                    payloads.append(item)
                return self.handle_consult_many(payloads)
        item = SapTerminalItem(
            operation="C",
            operation_date=data.get("operation_date") or date.today(),
            invoice_number=self._first(data, "invoice_number", "NotaFiscal", "Numero", "NF"),
            transport=self._transport_number_for_payload(data, transport or {}),
            plate=self._consult_plate(data, transport or {}),
        )
        rows = self._client().submit([item])
        if self._settings().get("upload_consulted_lots", True) and data.get(
            "upload_consulted_lots",
            True,
        ):
            self.upload_consulted_lots(rows, invoice_context=data)
        self.update_invoice_from_consult(rows, invoice_context=data)
        run_discharge_flow = data.get("run_discharge_flow", True)
        if run_discharge_flow and self._is_first_invoice_for_discharge(data, transport):
            self._complete_first_discharge_invoice_flow(transport or {}, rows, data)
        if run_discharge_flow:
            self.event_bus.publish(
                EXPEDIRE_DISCHARGE_ANOTHER_INVOICE_REQUESTED,
                {
                    "transport": transport or {},
                    "invoice": data,
                },
            )
        return rows

    def upload_consulted_lots(
        self,
        rows: list[SapTerminalResponseRow],
        *,
        invoice_context: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Persiste consulta SAP em Lotes Operacionais + Notas Fiscais do Lote + Transportes do Lote."""
        from app.services.appsheet.lotes_operacionais import (
            LOTES_NOTAS_FISCAIS_TABLE,
            LOTES_OPERACIONAIS_TABLE,
            LOTES_TRANSPORTES_TABLE,
        )

        context = invoice_context or {}
        operational_payloads: list[dict[str, Any]] = []
        link_payloads: list[dict[str, Any]] = []
        transport_link_payloads: list[dict[str, Any]] = []
        for response in rows:
            if not response.ok:
                continue
            data = response.data or {}
            if not data.get("Lote"):
                continue
            operational = self._consult_row_to_operational(data, context)
            operational_payloads.append(operational)
            link_payloads.append(self._consult_row_to_lote_nota(data, context))
            transport_link = self._consult_row_to_lote_transporte(data, context)
            if transport_link.get("LoteTransporteId"):
                transport_link_payloads.append(transport_link)

        uploaded: list[dict[str, Any]] = []
        if operational_payloads:
            uploaded.extend(
                self._upsert_by_key(
                    LOTES_OPERACIONAIS_TABLE,
                    operational_payloads,
                    key_column="Lote",
                )
            )
        if link_payloads:
            uploaded.extend(
                self._upsert_by_key(
                    LOTES_NOTAS_FISCAIS_TABLE,
                    link_payloads,
                    key_column="LoteNotaFiscalId",
                )
            )
            self._refresh_eh_atual_for_lotes(
                {
                    str(row.get("Lote") or "").strip()
                    for row in link_payloads
                    if str(row.get("Lote") or "").strip()
                }
            )
        if transport_link_payloads:
            uploaded.extend(
                self._upsert_by_key(
                    LOTES_TRANSPORTES_TABLE,
                    transport_link_payloads,
                    key_column="LoteTransporteId",
                )
            )
        return uploaded

    def _upsert_by_key(
        self,
        table_name: str,
        rows: list[dict[str, Any]],
        *,
        key_column: str,
    ) -> list[dict[str, Any]]:
        keys = [str(row.get(key_column) or "").strip() for row in rows]
        existing = self._index_existing_by_column(table_name, key_column, keys)
        to_add: list[dict[str, Any]] = []
        to_edit: list[dict[str, Any]] = []
        for row in rows:
            key = str(row.get(key_column) or "").strip()
            if not key:
                continue
            current = existing.get(key.casefold())
            if current:
                merged = dict(current)
                payload = {k: v for k, v in row.items() if v not in (None, "")}
                # Coluna legada Transportes deixa de ser mantida (vinculo M:N).
                payload.pop("Transportes", None)
                merged.update(payload)
                if current.get("_RowNumber"):
                    merged["_RowNumber"] = current["_RowNumber"]
                to_edit.append(merged)
            else:
                row = dict(row)
                row.pop("Transportes", None)
                to_add.append(row)
        if to_add:
            self.terminal_service.add_rows(table_name, to_add)
        if to_edit:
            self.terminal_service.edit_rows(table_name, to_edit)
        return to_add + to_edit

    def _index_existing_by_column(
        self,
        table_name: str,
        column: str,
        keys: list[str] | tuple[str, ...] | None = None,
    ) -> dict[str, dict[str, Any]]:
        indexed: dict[str, dict[str, Any]] = {}
        rows = self._rows_by_values(table_name, (column,), keys or [], limit=max(len(keys or []), 1))
        for row in rows:
            key = str(row.get(column) or "").strip().casefold()
            if key and key not in indexed:
                indexed[key] = row
        return indexed

    def _refresh_eh_atual_for_lotes(self, lotes: set[str]) -> None:
        """No-op: EhAtual saiu da junção; a NF atual vive em Lotes Operacionais.NFAtual."""
        del lotes
        return

    def _invoices_for_transport(self, transport: dict[str, Any]) -> list[dict[str, Any]]:
        transport_id = self._first(
            transport,
            "TransporteId",
            "NumeroTransporte",
            "Transporte",
            "_Id",
        )
        if not transport_id:
            return []
        rows = self._rows_by_values(
            "Notas Fiscais Transporte",
            ("TransporteId", "Transporte", "NumeroTransporte"),
            [transport_id],
            limit=100,
        )
        needle = transport_id.casefold()
        result = []
        for row in rows:
            candidates = (
                self._first(row, "TransporteId", "Transporte", "NumeroTransporte"),
            )
            if any(value.casefold() == needle for value in candidates if value):
                result.append(row)
        return result

    def _on_terminal_rows_added(self, payload: dict[str, Any] | None) -> None:
        if not self._enabled():
            return
        data = payload or {}
        if data.get("table_name") != "Notas Fiscais Transporte":
            return
        if not self._settings().get("auto_consult_on_invoice_add", True):
            return
        transports: dict[str, dict[str, Any]] = {}
        for row in data.get("rows") or []:
            transport = self._transport_for_invoice(row)
            if not self._is_discharge_transport(transport):
                continue
            transport_id = self._first(
                transport,
                "TransporteId",
                "NumeroTransporte",
                "Transporte",
                "_Id",
            )
            if not transport_id:
                continue
            transports[transport_id] = transport
        for transport in transports.values():
            invoices = self._invoices_for_transport(transport)
            if not invoices:
                continue
            payloads = []
            for invoice in invoices:
                item = dict(invoice)
                item["transport_record"] = transport
                payloads.append(item)
            if len(payloads) == 1:
                self.handle_consult(payloads[0])
            else:
                self.handle_consult_many(payloads)

    @classmethod
    def _consult_row_to_operational(
        cls,
        row: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        from app.services.appsheet.numeric_codes import normalize_numeric_code

        invoice = normalize_numeric_code(
            cls._first(row, "NotaFiscal") or cls._first(context, "Numero", "NF")
        )
        material = normalize_numeric_code(cls._first(row, "Material"))
        lot = cls._first(row, "Lote")
        qty = cls._first(row, "Quantidade")
        blocked = cls._first(row, "Bloqueio")
        transport_record = context.get("transport_record")
        if not isinstance(transport_record, dict):
            transport_record = {}
        return {
            "Lote": lot,
            "LoteId": lot,
            "Material": material,
            "NFAtual": invoice,
            "NotaFiscalAtualId": cls._first(context, "NotaFiscalId", "Row Id", "_Id"),
            "TipoEstoque": cls._first(row, "AgRe", "AgReferencia"),
            "StatusFiscal": cls._first(row, "StatusNotaFiscal", "Status") or "Consultada SAP",
            "StatusOperacional": "OK",
            "StatusBloqueio": "Fiscal" if blocked and str(blocked).strip().casefold() not in {"", "nao", "não", "0", "false"} else "",
            "MotivoBloqueio": cls._first(row, "MotivoBloqueio"),
            "PesoAtual": qty,
            "PesoRecebido": qty,
            "NumeroTransporteSap": cls._digits(
                cls._first(row, "Transporte")
                or cls._transport_number_for_payload(context, transport_record)
            ),
            "TemEntrada": "Nao",
            "MaterialEmTransito": "Sim",
            "DataRecebimento": cls._format_sap_date(cls._first(row, "DataRecebimento")),
            "DataExpedicao": cls._format_sap_date(cls._first(row, "DataExpedicao")),
            "SapRefAtual": lot,
            "Origem": "SAP",
        }

    @classmethod
    def _consult_row_to_lote_transporte(
        cls,
        row: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        from app.services.appsheet.lotes_operacionais import build_lote_transporte_row
        from app.services.appsheet.numeric_codes import normalize_numeric_code

        transport_record = context.get("transport_record")
        if not isinstance(transport_record, dict):
            transport_record = {}
        transport_number = cls._digits(
            cls._first(row, "Transporte")
            or cls._transport_number_for_payload(context, transport_record)
        )
        transport_id = (
            cls._first(transport_record, "TransporteId")
            or cls._first(context, "TransporteId")
            or transport_number
        )
        lot = cls._first(row, "Lote")
        if not lot or not transport_id:
            return {}
        tipo_operacao = (
            cls._first(transport_record, "TipoOperacao")
            or cls._first(context, "TipoOperacao")
            or "Descarga"
        )
        return build_lote_transporte_row(
            lote=lot,
            transporte_id=transport_id,
            tipo_operacao=tipo_operacao,
            tipo_vinculo="Recepcao SAP",
            data_vinculo=cls._format_sap_date(cls._first(row, "DataRecebimento")),
            origem="SAP",
            lote_id=lot,
        )

    @classmethod
    def _consult_row_to_lote_nota(
        cls,
        row: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        from app.services.appsheet.lotes_operacionais import build_lote_nota_fiscal_row
        from app.services.appsheet.numeric_codes import normalize_numeric_code

        invoice = normalize_numeric_code(
            cls._first(row, "NotaFiscal") or cls._first(context, "Numero", "NF")
        )
        lot = cls._first(row, "Lote")
        return build_lote_nota_fiscal_row(
            lote_id=lot,
            nota_fiscal_id=cls._first(context, "NotaFiscalId", "Row Id", "_Id") or invoice,
            lote=lot,
            nf=invoice,
        )

    @classmethod
    def _consult_row_to_lot(
        cls,
        row: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        """Compat: mapeia consulta SAP para Lotes Operacionais (chave = Lote)."""
        return cls._consult_row_to_operational(row, context)

    def handle_consult_many(
        self,
        payloads: list[dict[str, Any]],
    ) -> list[SapTerminalResponseRow]:
        if not self._enabled() or not payloads:
            return []
        contexts = [dict(payload or {}) for payload in payloads]
        items = []
        for data in contexts:
            transport = data.get("transport_record")
            if not isinstance(transport, dict):
                transport = self._transport_for_invoice(data)
                data["transport_record"] = transport
            items.append(
                SapTerminalItem(
                    operation="C",
                    operation_date=data.get("operation_date") or date.today(),
                    invoice_number=self._first(data, "invoice_number", "NotaFiscal", "Numero", "NF"),
                    transport=self._transport_number_for_payload(data, transport or {}),
                    plate=self._consult_plate(data, transport or {}),
                )
            )
        rows = self._client().submit(items)
        rows_by_invoice = self._consult_rows_by_invoice(rows)
        for data in contexts:
            invoice_rows = rows_by_invoice.get(self._invoice_digits(data), [])
            if self._settings().get("upload_consulted_lots", True) and data.get(
                "upload_consulted_lots",
                True,
            ):
                self.upload_consulted_lots(invoice_rows, invoice_context=data)
            self.update_invoice_from_consult(invoice_rows, invoice_context=data)
        first_context = contexts[0]
        first_transport = first_context.get("transport_record")
        if isinstance(first_transport, dict) and self._is_first_invoice_for_discharge(
            first_context,
            first_transport,
        ):
            self._complete_first_discharge_invoice_flow(first_transport, rows, first_context)
        return rows

    def update_invoice_from_consult(
        self,
        rows: list[SapTerminalResponseRow],
        *,
        invoice_context: dict[str, Any] | None = None,
    ) -> dict[str, Any] | None:
        context = invoice_context or {}
        key = self._invoice_key(context)
        if not key:
            return None
        values = self._merged_consult_invoice_data(rows)
        if not values:
            return None
        updated = dict(context)
        updated.update(key)
        updated.update(values)
        self.terminal_service.edit_rows("Notas Fiscais Transporte", [updated])
        return updated

    def _submit_operation(
        self,
        operation: str,
        payload: dict[str, Any] | None,
    ) -> list[SapTerminalResponseRow]:
        if not self._enabled():
            return []
        data = dict(payload or {})
        item = SapTerminalItem(
            operation=operation,
            operation_date=data.get("operation_date") or date.today(),
            invoice_number=self._first(data, "invoice_number", "NotaFiscal", "Numero", "NF"),
            transport=self._first(data, "transport", "Transporte", "TransporteId"),
            plate=self._first(data, "plate", "Placa", "PlacaVeiculo"),
            invoice_date=self._first(data, "invoice_date", "DataNotaFiscal", "DataEmissao"),
            ag_re=self._first(data, "ag_re", "AgRe", "Tipo NF", "TipoNF"),
            material=self._first(data, "material", "Material", "CodMaterial"),
            batch=self._first(data, "batch", "Lote", "Lotes"),
            quantity=self._first(data, "quantity", "Quantidade", "Peso", "PesoLote"),
            unit=self._first(data, "unit", "UnidadeMedida") or "KG",
            gross_weight=self._first(data, "gross_weight", "PesoBruto"),
            weight_unit=self._first(data, "weight_unit", "UnidadePeso"),
            block=operation == "B",
            block_reason=self._first(data, "block_reason", "MotivoBloqueio", "Motivo Bloqueio"),
            observation=self._first(data, "observation", "Observacao", "Observação"),
        )
        return self._client().submit([item])

    def _client(self) -> SapTerminalApiClient:
        if self._external_api_client and self.api_client is not None:
            return self.api_client
        settings = self._settings()
        signature = self._client_signature(settings)
        if self.api_client is not None and self._api_client_signature == signature:
            return self.api_client
        self.api_client = SapTerminalApiClient(
            SapTerminalConfig(
                url=self._settings_url(settings),
                terminal=str(settings.get("terminal") or "TERMINAL"),
                node=str(settings.get("node") or "BMG-TERMINAL"),
                origin=str(settings.get("origin") or "TERMINAL"),
                timeout=int(settings.get("timeout") or 60),
            ),
            headers=self._settings_headers(settings),
        )
        self._api_client_signature = signature
        return self.api_client

    @classmethod
    def _client_signature(cls, settings: dict[str, Any]) -> tuple[Any, ...]:
        headers = cls._settings_headers(settings)
        return (
            cls._settings_url(settings),
            str(settings.get("terminal") or "TERMINAL"),
            str(settings.get("node") or "BMG-TERMINAL"),
            str(settings.get("origin") or "TERMINAL"),
            int(settings.get("timeout") or 60),
            headers.get("Authorization", ""),
        )

    @staticmethod
    def _settings_headers(settings: dict[str, Any]) -> dict[str, str]:
        authorization = str(
            settings.get("authorization_header")
            or settings.get("authorization")
            or ""
        ).strip()
        if not authorization:
            return {}
        if not authorization.casefold().startswith("basic "):
            authorization = f"Basic {authorization}"
        return {"Authorization": authorization}

    @staticmethod
    def _settings_url(settings: dict[str, Any]) -> str:
        default_homologation = (
            "https://integrationqas.arcelormittal.com.br/RESTAdapter/"
            "TERMINAIS/ImportacaoEmMassa"
        )
        environment = str(settings.get("environment") or "homologacao").strip().casefold()
        if environment == "producao":
            url = str(settings.get("production_url") or "").strip()
            if not url:
                raise ValueError("Endpoint de producao SAP/Fiori nao configurado.")
            return url
        return str(
            settings.get("homologation_url")
            or settings.get("url")
            or default_homologation
        ).strip()

    def _complete_first_discharge_invoice_flow(
        self,
        transport: dict[str, Any],
        sap_rows: list[SapTerminalResponseRow],
        invoice: dict[str, Any],
    ) -> None:
        plate = self._plate_from_sap_rows(sap_rows) or self._consult_plate(invoice, transport)
        if not plate:
            return
        assignment = self._vehicle_assignment_for_plate(plate)
        if not assignment:
            self._log("WARNING", f"Nenhum motorista encontrado para a carreta {plate}.")
            return
        updated = self._apply_transport_assignment(transport, assignment)
        self.event_bus.publish(
            EXPEDIRE_SAP_DISCHARGE_VEHICLE_RESOLVED,
            {
                "transport": updated,
                "invoice": invoice,
                "assignment": assignment,
            },
        )
        self.event_bus.publish(
            EXPEDIRE_DISCHARGE_SCHEDULE_WINDOW_REQUESTED,
            {
                "transport": updated,
                "invoice": invoice,
                "assignment": assignment,
                "available_windows": self._available_discharge_windows(),
            },
        )

    def _transport_for_invoice(self, invoice: dict[str, Any]) -> dict[str, Any]:
        transport_id = self._first(invoice, "TransporteId", "transport", "Transporte")
        if not transport_id:
            return {}
        rows = self._rows_by_values(
            "Transportes",
            ("TransporteId", "NumeroTransporte", "Transporte", "_Id", "Row Id"),
            [transport_id],
            limit=20,
        )
        needle = self._normalize(transport_id)
        needle_digits = self._digits(transport_id)
        for row in rows:
            values = (
                row.get("TransporteId"),
                row.get("NumeroTransporte"),
                row.get("Transporte"),
                row.get("_Id"),
                row.get("Row Id"),
            )
            for value in values:
                if self._normalize(value) == needle:
                    return row
                if needle_digits and self._digits(value) == needle_digits:
                    return row
        return {}

    def _is_first_invoice_for_discharge(
        self,
        invoice: dict[str, Any],
        transport: dict[str, Any] | None,
    ) -> bool:
        if not self._is_discharge_transport(transport):
            return False
        transport_id = self._first(transport or {}, "TransporteId", "NumeroTransporte", "Transporte")
        if not transport_id:
            return False
        rows = self._rows_by_values(
            "Notas Fiscais Transporte",
            ("TransporteId", "Transporte", "NumeroTransporte"),
            [transport_id],
            limit=3,
        )
        matches = [
            row
            for row in rows
            if self._same_ref(row.get("TransporteId"), transport_id)
            or self._same_ref(row.get("Transporte"), transport_id)
        ]
        return len(matches) <= 1

    @classmethod
    def _is_discharge_transport(cls, transport: dict[str, Any] | None) -> bool:
        if not transport:
            return False
        operation = cls._first(transport, "TipoOperacao", "Tipo Operacao", "Tipo")
        return operation.casefold() == "descarga"

    @classmethod
    def _plate_from_sap_rows(cls, rows: list[SapTerminalResponseRow]) -> str:
        for response in rows:
            data = response.data or {}
            plate = cls._first(data, "Placa", "PlacaVeiculo", "Placa Veiculo", "Placa Veículo")
            if plate:
                return cls._normalize_plate(plate)
        return ""

    @classmethod
    def _consult_plate(cls, data: dict[str, Any], transport: dict[str, Any]) -> str:
        return cls._normalize_plate(
            cls._first(data, "plate", "Placa", "PlacaVeiculo", "Placa Veiculo", "Placa Veículo")
            or cls._first(
                transport,
                "VeiculoCarreta1Id",
                "Carreta 1",
                "Carreta",
                "PlacaVeiculo",
                "Placa Veículo",
            )
        )

    def _vehicle_assignment_for_plate(self, plate: str) -> dict[str, Any]:
        plate_norm = self._normalize_plate(plate)
        drivers = self._rows_by_values(
            "Motoristas",
            ("Carreta Atual", "Carreta Operante"),
            [plate_norm],
            limit=20,
        )
        driver = {}
        for row in drivers:
            current = self._normalize_plate(row.get("Carreta Atual"))
            future = self._normalize_plate(row.get("Carreta Operante"))
            if plate_norm and plate_norm in {current, future}:
                driver = row
                break
        if not driver:
            return {}
        trailer = self._trailer_for_plate(plate_norm)
        return {
            "plate": plate_norm,
            "driver": driver,
            "driver_id": self._first(driver, "CPF", "Motorista", "Nome"),
            "driver_name": self._first(driver, "Nome"),
            "horse": self._normalize_plate(self._first(driver, "Cavalo Atual")),
            "trailer": plate_norm,
            "trailer2": self._normalize_plate(
                self._first(trailer, "Carreta 2") or self._first(driver, "Carreta 2")
            ),
            "trailer_record": trailer,
        }

    def _trailer_for_plate(self, plate: str) -> dict[str, Any]:
        rows = self._rows_by_values(
            "Veiculos",
            ("Placa", "VeiculoId", "Carreta"),
            [plate],
            limit=20,
        )
        needle = self._normalize_plate(plate)
        for row in rows:
            if self._normalize_plate(
                row.get("Placa") or row.get("VeiculoId") or row.get("Carreta")
            ) == needle:
                return row
        return {}

    def _rows_by_values(
        self,
        table_name: str,
        columns: tuple[str, ...],
        values: list[Any] | tuple[Any, ...] | set[Any],
        *,
        limit: int = 50,
    ) -> list[dict[str, Any]]:
        needles = {self._normalize(value) for value in values if self._normalize(value)}
        if not needles:
            return []
        matcher = getattr(self.terminal_service, "_rows_matching_values", None)
        if callable(matcher):
            try:
                rows = matcher(table_name, columns, needles, limit=limit)
            except Exception:
                rows = []
            if isinstance(rows, list):
                return rows

        result: list[dict[str, Any]] = []
        seen: set[str] = set()
        for value in values:
            text = str(value or "").strip()
            if not text:
                continue
            try:
                rows = self.terminal_service.fetch_rows(
                    table_name,
                    limit=limit,
                    search_text=text,
                ) or []
            except Exception:
                rows = []
            for row in rows:
                row_key = str(
                    row.get("TransporteId")
                    or row.get("NotaFiscalId")
                    or row.get("VeiculoId")
                    or row.get("CPF")
                    or row.get("Row Id")
                    or row.get("_Id")
                    or id(row)
                )
                if row_key in seen:
                    continue
                seen.add(row_key)
                result.append(row)
                if len(result) >= limit:
                    return result
        return result

    def _apply_transport_assignment(
        self,
        transport: dict[str, Any],
        assignment: dict[str, Any],
    ) -> dict[str, Any]:
        updated = dict(transport)
        key = self._transport_key(updated)
        if key:
            updated.update(key)
        driver_id = str(assignment.get("driver_id") or "").strip()
        horse = self._normalize_plate(assignment.get("horse") or "")
        trailer = self._normalize_plate(assignment.get("trailer") or "")
        trailer2 = self._normalize_plate(assignment.get("trailer2") or "")
        driver = assignment.get("driver") if isinstance(assignment.get("driver"), dict) else {}
        updated.update(
            {
                "MotoristaId": driver_id,
                "MotoristaAtualId": driver_id,
                "Nome Motorista": self._first(driver, "Nome") or assignment.get("driver_name", ""),
                "VeiculoCavaloId": horse,
                "VeiculoCavaloAtualId": horse,
                "VeiculoCarreta1Id": trailer,
                "VeiculoCarreta1AtualId": trailer,
                "VeiculoCarreta2Id": trailer2,
                "VeiculoCarreta2AtualId": trailer2,
            }
        )
        if not updated.get("Status"):
            updated["Status"] = "Aguardando Agendamento"
        self.terminal_service.edit_rows("Transportes", [updated])
        self._ensure_transport_fleet_history(updated, assignment)
        return updated

    def _ensure_transport_fleet_history(
        self,
        transport: dict[str, Any],
        assignment: dict[str, Any],
    ) -> None:
        transport_id = self._first(transport, "TransporteId")
        if not transport_id:
            return
        driver_id = str(assignment.get("driver_id") or "").strip()
        driver = assignment.get("driver") if isinstance(assignment.get("driver"), dict) else {}
        now = datetime.now().isoformat(timespec="seconds")

        if driver_id and not self._transport_has_current_motorista(transport_id, driver_id):
            self.terminal_service.add_rows(
                "TransporteMotoristas",
                [
                    {
                        "TransporteId": transport_id,
                        "MotoristaId": driver_id,
                        "NomeMotorista": self._first(driver, "Nome")
                        or assignment.get("driver_name", ""),
                        "DocumentoMotorista": self._first(driver, "CPF") or driver_id,
                        "CNHMotorista": self._first(driver, "CNH"),
                        "TipoVinculo": "Operacional",
                        "InicioVigencia": now,
                        "Status": "Atual",
                        "CriadoEm": now,
                    }
                ],
            )

        vehicles: list[dict[str, Any]] = []
        for position, plate, tipo in (
            ("Cavalo", assignment.get("horse"), "Cavalo"),
            ("Carreta 1", assignment.get("trailer"), "Carreta"),
            ("Carreta 2", assignment.get("trailer2"), "Carreta"),
        ):
            plate_norm = self._normalize_plate(plate or "")
            if not plate_norm:
                continue
            if self._transport_has_current_vehicle(transport_id, position, plate_norm):
                continue
            vehicles.append(
                {
                    "TransporteId": transport_id,
                    "VeiculoId": plate_norm,
                    "Placa": plate_norm,
                    "TipoVeiculo": tipo,
                    "Posicao": position,
                    "InicioVigencia": now,
                    "Status": "Atual",
                    "CriadoEm": now,
                }
            )
        if vehicles:
            self.terminal_service.add_rows("TransporteVeiculos", vehicles)

    def _transport_has_current_motorista(self, transport_id: str, motorista_id: str) -> bool:
        rows = self._rows_by_values(
            "TransporteMotoristas",
            ("TransporteId",),
            [transport_id],
            limit=50,
        )
        needle = self._normalize(transport_id)
        motorista = self._normalize(motorista_id)
        for row in rows:
            if self._normalize(self._first(row, "TransporteId")) != needle:
                continue
            if self._normalize(self._first(row, "MotoristaId", "DocumentoMotorista")) == motorista:
                return True
            if str(row.get("Status") or "").strip().casefold() == "atual":
                return True
        return False

    def _transport_has_current_vehicle(
        self,
        transport_id: str,
        position: str,
        plate: str,
    ) -> bool:
        rows = self._rows_by_values(
            "TransporteVeiculos",
            ("TransporteId",),
            [transport_id],
            limit=50,
        )
        needle = self._normalize(transport_id)
        pos = str(position or "").strip().casefold()
        plate_norm = self._normalize_plate(plate)
        for row in rows:
            if self._normalize(self._first(row, "TransporteId")) != needle:
                continue
            row_pos = str(row.get("Posicao") or "").strip().casefold()
            row_plate = self._normalize_plate(row.get("Placa") or row.get("VeiculoId"))
            if row_pos == pos or (plate_norm and row_plate == plate_norm):
                if str(row.get("Status") or "").strip().casefold() in {"", "atual"}:
                    return True
        return False

    @staticmethod
    def _transport_key(row: dict[str, Any]) -> dict[str, Any]:
        for column in ("TransporteId", "_RowNumber", "NumeroTransporte"):
            value = row.get(column)
            if value not in (None, ""):
                return {column: value}
        return {}

    @classmethod
    def _transport_number_for_payload(
        cls,
        data: dict[str, Any],
        transport: dict[str, Any],
    ) -> str:
        return (
            cls._first(data, "transport", "Transporte", "NumeroTransporte")
            or cls._first(transport, "NumeroTransporte", "Transporte")
            or cls._first(data, "TransporteId")
            or cls._first(transport, "TransporteId")
        )

    @classmethod
    def _consult_rows_by_invoice(
        cls,
        rows: list[SapTerminalResponseRow],
    ) -> dict[str, list[SapTerminalResponseRow]]:
        grouped: dict[str, list[SapTerminalResponseRow]] = {}
        for row in rows:
            invoice = cls._digits(cls._first(row.data or {}, "NotaFiscal", "Numero", "NF"))
            if invoice:
                grouped.setdefault(invoice.lstrip("0") or "0", []).append(row)
        return grouped

    @classmethod
    def _invoice_digits(cls, row: dict[str, Any]) -> str:
        value = cls._first(row, "invoice_number", "NotaFiscal", "Numero", "NF")
        digits = cls._digits(value)
        return digits.lstrip("0") or "0" if digits else ""

    @staticmethod
    def _invoice_key(row: dict[str, Any]) -> dict[str, Any]:
        for column in ("NotaFiscalId", "_RowNumber", "ChaveAcesso", "Row Id"):
            value = row.get(column)
            if value not in (None, ""):
                return {column: value}
        return {}

    def _available_discharge_windows(self) -> list[dict[str, Any]]:
        schedule = WindowScheduleService(
            lambda table_name: self.terminal_service.fetch_rows(table_name, limit=None)
        )
        return schedule.available_slot_rows("Descarga", date.today())

    def _settings(self) -> dict[str, Any]:
        config = self._config() if callable(self._config) else self._config
        settings = config.get("sap_terminal_api") or {}
        return settings if isinstance(settings, dict) else {}

    def _enabled(self) -> bool:
        return bool(self._settings().get("enabled", False))

    @property
    def terminal_service(self) -> Any:
        if callable(self._terminal_service):
            return self._terminal_service()
        return self._terminal_service

    @classmethod
    def _merged_consult_invoice_data(
        cls,
        rows: list[SapTerminalResponseRow],
    ) -> dict[str, Any]:
        merged: dict[str, Any] = {}
        for response in rows:
            if not response.ok:
                continue
            data = response.data or {}
            candidates = {
                "Numero": cls._display_invoice_number(cls._first(data, "NotaFiscal")),
                "DataEmissao": cls._format_sap_date(cls._first(data, "DataNotaFiscal")),
                "PesoBruto": cls._first(data, "PesoBruto"),
                "Volumes": cls._first(data, "Volumes", "Volume"),
                "PlacaVeiculo": cls._first(data, "Placa"),
                "Status": cls._first(data, "StatusNotaFiscal", "Status")
                or "Consultada SAP",
                "XMLStatus": "Dispensado homologacao SAP",
            }
            for key, value in candidates.items():
                if value not in (None, "") and not merged.get(key):
                    merged[key] = value
        return merged

    @staticmethod
    def _display_invoice_number(value: Any) -> str:
        digits = "".join(char for char in str(value or "") if char.isdigit())
        if not digits:
            return ""
        return str(int(digits))

    @staticmethod
    def _stable_id(*parts: Any) -> str:
        raw = "|".join(str(part or "").strip().casefold() for part in parts)
        digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12].upper()
        return f"SAP-{digest}"

    @staticmethod
    def _first(row: dict[str, Any], *keys: str) -> str:
        for key in keys:
            value = row.get(key)
            if value not in (None, ""):
                return str(value).strip()
        return ""

    @staticmethod
    def _digits(value: Any) -> str:
        return "".join(char for char in str(value or "") if char.isdigit())

    @staticmethod
    def _normalize(value: Any) -> str:
        return str(value or "").strip().strip('"').casefold()

    @classmethod
    def _same_ref(cls, left: Any, right: Any) -> bool:
        left_norm = cls._normalize(left)
        right_norm = cls._normalize(right)
        if left_norm and left_norm == right_norm:
            return True
        left_digits = cls._digits(left)
        right_digits = cls._digits(right)
        return bool(left_digits and right_digits and left_digits == right_digits)

    @staticmethod
    def _normalize_plate(value: Any) -> str:
        return (
            str(value or "")
            .strip()
            .upper()
            .replace("-", "")
            .replace(" ", "")
        )

    @staticmethod
    def _format_sap_date(value: Any) -> str:
        text = str(value or "").strip()
        if not text:
            return ""
        if len(text) == 8 and text.isdigit():
            return f"{text[:4]}-{text[4:6]}-{text[6:]}"
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d.%m.%Y"):
            try:
                return datetime.strptime(text, fmt).date().isoformat()
            except ValueError:
                continue
        return text

    def _log(self, level: str, message: str) -> None:
        if self.logger is not None and hasattr(self.logger, level.lower()):
            getattr(self.logger, level.lower())(message)
