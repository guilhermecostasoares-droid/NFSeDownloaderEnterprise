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
            if self._settings().get("upload_consulted_lots", True):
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

    def upload_consulted_lots(
        self,
        rows: list[SapTerminalResponseRow],
        *,
        invoice_context: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        target_table = str(self._settings().get("sap_lots_table") or "Base de Lotes").strip()
        payload_rows = [
            self._consult_row_to_lot(row.data or {}, invoice_context or {})
            for row in rows
            if row.ok and (row.data or {}).get("Lote")
        ]
        if not payload_rows:
            return []
        existing = self._index_existing_lots(target_table)
        to_add: list[dict[str, Any]] = []
        to_edit: list[dict[str, Any]] = []
        for row in payload_rows:
            current = existing.get(str(row.get("Row Id") or "").strip().casefold())
            if current:
                merged = dict(current)
                merged.update(row)
                if current.get("_RowNumber"):
                    merged["_RowNumber"] = current["_RowNumber"]
                to_edit.append(merged)
            else:
                to_add.append(row)
        if to_add:
            self.terminal_service.add_rows(target_table, to_add)
        if to_edit:
            self.terminal_service.edit_rows(target_table, to_edit)
        return to_add + to_edit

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

    def _on_terminal_rows_added(self, payload: dict[str, Any] | None) -> None:
        if not self._enabled():
            return
        data = payload or {}
        if data.get("table_name") != "Notas Fiscais Transporte":
            return
        if not self._settings().get("auto_consult_on_invoice_add", True):
            return
        for row in data.get("rows") or []:
            transport = self._transport_for_invoice(row)
            if not self._is_discharge_transport(transport):
                continue
            payload = dict(row)
            payload["transport_record"] = transport
            self.handle_consult(payload)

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
        try:
            rows = self.terminal_service.fetch_rows("Transportes", limit=None)
        except Exception:
            return {}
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
        try:
            rows = self.terminal_service.fetch_rows("Notas Fiscais Transporte", limit=None)
        except Exception:
            return True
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
        try:
            drivers = self.terminal_service.fetch_rows("Motoristas", limit=None)
        except Exception:
            drivers = []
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
        try:
            rows = self.terminal_service.fetch_rows("Carretas", limit=None)
        except Exception:
            return {}
        needle = self._normalize_plate(plate)
        for row in rows:
            if self._normalize_plate(row.get("Carreta")) == needle:
                return row
        return {}

    def _apply_transport_assignment(
        self,
        transport: dict[str, Any],
        assignment: dict[str, Any],
    ) -> dict[str, Any]:
        updated = dict(transport)
        key = self._transport_key(updated)
        if key:
            updated.update(key)
        updated.update(
            {
                "MotoristaId": assignment.get("driver_id", ""),
                "VeiculoCavaloId": assignment.get("horse", ""),
                "VeiculoCarreta1Id": assignment.get("trailer", ""),
                "VeiculoCarreta2Id": assignment.get("trailer2", ""),
            }
        )
        if not updated.get("Status"):
            updated["Status"] = "Aguardando Agendamento"
        self.terminal_service.edit_rows("Transportes", [updated])
        return updated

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

    def _index_existing_lots(self, table_name: str) -> dict[str, dict[str, Any]]:
        try:
            rows = self.terminal_service.fetch_rows(table_name, limit=None)
        except Exception as error:
            self._log("WARNING", f"Nao foi possivel carregar lotes SAP existentes: {error}")
            return {}
        indexed = {}
        for row in rows:
            row_id = str(row.get("Row Id") or "").strip().casefold()
            if row_id:
                indexed[row_id] = row
        return indexed

    @property
    def terminal_service(self) -> Any:
        if callable(self._terminal_service):
            return self._terminal_service()
        return self._terminal_service

    @classmethod
    def _consult_row_to_lot(
        cls,
        row: dict[str, Any],
        context: dict[str, Any],
    ) -> dict[str, Any]:
        invoice = cls._digits(cls._first(row, "NotaFiscal") or cls._first(context, "Numero", "NF"))
        transport_record = context.get("transport_record")
        if not isinstance(transport_record, dict):
            transport_record = {}
        transport = cls._digits(
            cls._first(row, "Transporte")
            or cls._transport_number_for_payload(context, transport_record)
        )
        material = cls._digits(cls._first(row, "Material"))
        lot = cls._first(row, "Lote")
        row_id = cls._stable_id(invoice, transport, material, lot)
        return {
            "Row Id": row_id,
            "Row Id NF": cls._first(context, "NotaFiscalId", "Row Id", "_Id"),
            "Número NF": invoice,
            "Documento": invoice,
            "Transporte": transport,
            "Descarga": transport,
            "Remessa": cls._first(row, "Remessa"),
            "Tipo NF": cls._first(row, "AgRe", "AgReferencia"),
            "Material": material,
            "Lote": lot,
            "Quantidade": cls._first(row, "Quantidade"),
            "Peso Corrigido": cls._first(row, "Quantidade"),
            "Data NF": cls._format_sap_date(cls._first(row, "DataNotaFiscal")),
            "DT NF": cls._format_sap_date(cls._first(row, "DataNotaFiscal")),
            "Data Recebimento": cls._format_sap_date(cls._first(row, "DataRecebimento")),
            "Data Expedição": cls._format_sap_date(cls._first(row, "DataExpedicao")),
            "Bloqueado": cls._first(row, "Bloqueio"),
            "Motivo Bloqueio": cls._first(row, "MotivoBloqueio"),
            "Status Nf": cls._first(row, "StatusNotaFiscal"),
            "Placa Veículo": cls._first(row, "Placa"),
        }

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
