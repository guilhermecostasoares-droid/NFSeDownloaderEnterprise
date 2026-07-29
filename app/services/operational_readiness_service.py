from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from app.services.appsheet.checklists_operacionais import (
    assert_transport_checklists_allow_liberation,
    required_checklists_for_operation,
)


@dataclass(frozen=True, slots=True)
class ReadinessResult:
    entity_type: str
    entity_id: str
    blocked: bool
    blocks: tuple[str, ...] = field(default_factory=tuple)
    warnings: tuple[str, ...] = field(default_factory=tuple)
    approved: tuple[str, ...] = field(default_factory=tuple)

    def as_dict(self) -> dict[str, Any]:
        return {
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "blocked": self.blocked,
            "blocks": list(self.blocks),
            "warnings": list(self.warnings),
            "approved": list(self.approved),
        }


class OperationalReadinessService:
    """Centraliza bloqueios e alertas antes de liberar operacoes ERP."""

    def __init__(self, repository):
        self.repository = repository

    def evaluate_trip(
        self,
        trip_id: int,
        *,
        checklist_rows_by_table: dict[str, list[dict[str, Any]]] | None = None,
    ) -> ReadinessResult:
        trip = self.repository.find_by_id("erp_trips", int(trip_id))
        if not trip:
            return ReadinessResult(
                entity_type="trip",
                entity_id=str(trip_id),
                blocked=True,
                blocks=("Viagem nao encontrada.",),
            )
        return self.evaluate_trip_record(
            trip,
            checklist_rows_by_table=checklist_rows_by_table,
        )

    def evaluate_and_persist_trip(
        self,
        trip_id: int,
        *,
        checklist_rows_by_table: dict[str, list[dict[str, Any]]] | None = None,
    ) -> dict[str, Any]:
        trip = self.repository.find_by_id("erp_trips", int(trip_id))
        if not trip:
            result = ReadinessResult(
                entity_type="trip",
                entity_id=str(trip_id),
                blocked=True,
                blocks=("Viagem nao encontrada.",),
            )
            return {**result.as_dict(), "persisted_items": 0}
        result = self.evaluate_trip_record(
            trip,
            checklist_rows_by_table=checklist_rows_by_table,
        )
        persisted = self._persist_readiness_items(trip, result)
        return {**result.as_dict(), "persisted_items": persisted}

    def prepare_trip_master_data(self, trip_id: int) -> dict[str, Any]:
        """Cria/vincula cadastros basicos a partir dos dados ja informados na viagem."""
        trip = self.repository.find_by_id("erp_trips", int(trip_id))
        if not trip:
            raise ValueError("Viagem nao encontrada.")

        actions: list[str] = []
        updates: dict[str, int] = {}

        vehicle_id = self._ensure_vehicle(trip, actions)
        if vehicle_id and not self._optional_int(trip.get("vehicle_id")):
            updates["vehicle_id"] = vehicle_id

        driver_id = self._ensure_driver(trip, actions)
        if driver_id and not self._optional_int(trip.get("driver_id")):
            updates["driver_id"] = driver_id

        for column_name, value in updates.items():
            self.repository.update_field("erp_trips", int(trip_id), column_name, value)

        refreshed = self.repository.find_by_id("erp_trips", int(trip_id)) or trip
        self._ensure_trip_receivable(refreshed, actions)
        readiness = self.evaluate_trip_record(refreshed)
        persisted = self._persist_readiness_items(refreshed, readiness)
        return {
            "trip_id": int(trip_id),
            "actions": actions,
            "updated_fields": updates,
            "readiness": {**readiness.as_dict(), "persisted_items": persisted},
        }

    def prepare_planned_operations(self, *, limit: int = 200) -> dict[str, Any]:
        """Prepara e avalia viagens planejadas/programadas da filial ativa."""
        candidates = []
        for status in ("Planejada", "Programada"):
            candidates.extend(
                self.repository.list_records(
                    "erp_trips",
                    filters={"status": status},
                    limit=limit,
                )
            )
        seen: set[int] = set()
        processed: list[dict[str, Any]] = []
        for trip in candidates:
            trip_id = int(trip["id"])
            if trip_id in seen or len(processed) >= int(limit):
                continue
            seen.add(trip_id)
            try:
                result = self.prepare_trip_master_data(trip_id)
            except Exception as error:
                readiness = self.evaluate_and_persist_trip(trip_id)
                result = {
                    "trip_id": trip_id,
                    "actions": [f"Preparacao automatica falhou: {error}"],
                    "readiness": readiness,
                }
            processed.append(result)
        blocked = sum(1 for item in processed if (item.get("readiness") or {}).get("blocked"))
        return {
            "processed": len(processed),
            "blocked": blocked,
            "ready": len(processed) - blocked,
            "items": processed,
        }

    def evaluate_trip_record(
        self,
        trip: dict[str, Any],
        *,
        checklist_rows_by_table: dict[str, list[dict[str, Any]]] | None = None,
    ) -> ReadinessResult:
        blocks: list[str] = []
        warnings: list[str] = []
        approved: list[str] = []
        trip_id = str(trip.get("id") or trip.get("trip_number") or "").strip()

        self._evaluate_trip_basics(trip, blocks, approved)
        self._evaluate_vehicle(trip, blocks, warnings, approved)
        self._evaluate_driver(trip, blocks, warnings, approved)
        self._evaluate_contract(trip, blocks, warnings, approved)
        self._evaluate_fiscal_documents(trip, blocks, warnings, approved)
        self._evaluate_checklists(trip, checklist_rows_by_table or {}, blocks, approved)

        return ReadinessResult(
            entity_type="trip",
            entity_id=trip_id,
            blocked=bool(blocks),
            blocks=tuple(blocks),
            warnings=tuple(warnings),
            approved=tuple(approved),
        )

    def _evaluate_trip_basics(
        self,
        trip: dict[str, Any],
        blocks: list[str],
        approved: list[str],
    ) -> None:
        required = {
            "trip_number": "Numero da viagem",
            "origin_address": "Origem",
            "destination_address": "Destino",
            "planned_departure_at": "Saida planejada",
        }
        missing = [label for field, label in required.items() if not self._filled(trip.get(field))]
        if missing:
            blocks.append("Campos obrigatorios da viagem ausentes: " + ", ".join(missing) + ".")
        else:
            approved.append("Dados principais da viagem preenchidos.")

    def _evaluate_vehicle(
        self,
        trip: dict[str, Any],
        blocks: list[str],
        warnings: list[str],
        approved: list[str],
    ) -> None:
        vehicle = self._linked_record("erp_vehicles", trip.get("vehicle_id"))
        if not vehicle:
            if self._filled(trip.get("tractor_plate")):
                warnings.append("Veiculo informado por placa, mas sem vinculo ao cadastro de frota.")
                return
            blocks.append("Veiculo/cavalo nao vinculado a viagem.")
            return
        status = str(vehicle.get("status") or "").strip()
        if status and status != "Ativo":
            blocks.append(f"Veiculo {vehicle.get('plate') or vehicle.get('code')} com status {status}.")
        elif self._expired(vehicle.get("document_expires_at")):
            blocks.append(f"Documento do veiculo {vehicle.get('plate') or vehicle.get('code')} vencido.")
        else:
            approved.append("Veiculo apto.")

    def _evaluate_driver(
        self,
        trip: dict[str, Any],
        blocks: list[str],
        warnings: list[str],
        approved: list[str],
    ) -> None:
        driver = self._linked_record("erp_drivers", trip.get("driver_id"))
        if not driver:
            if self._filled(trip.get("driver_name")) and self._filled(trip.get("driver_document")):
                warnings.append("Motorista informado manualmente, mas sem vinculo ao cadastro de condutores.")
                return
            blocks.append("Motorista nao vinculado a viagem.")
            return
        status = str(driver.get("status") or "").strip()
        if status and status != "Ativo":
            blocks.append(f"Motorista {driver.get('name') or driver.get('code')} com status {status}.")
        elif self._expired(driver.get("cnh_expires_at")):
            blocks.append(f"CNH do motorista {driver.get('name') or driver.get('code')} vencida.")
        else:
            approved.append("Motorista apto.")

    def _evaluate_contract(
        self,
        trip: dict[str, Any],
        blocks: list[str],
        warnings: list[str],
        approved: list[str],
    ) -> None:
        contract_id = trip.get("third_party_contract_id")
        if not contract_id:
            warnings.append("Contrato de terceiro/agregado nao vinculado.")
            return
        contract = self._linked_record("erp_contracts", contract_id)
        if not contract:
            blocks.append("Contrato vinculado nao encontrado.")
            return
        status = str(contract.get("status") or "").strip()
        if status and status != "Ativo":
            blocks.append(f"Contrato {contract.get('contract_number')} com status {status}.")
        elif self._expired(contract.get("ends_at")):
            blocks.append(f"Contrato {contract.get('contract_number')} vencido.")
        else:
            approved.append("Contrato operacional apto.")

    def _evaluate_fiscal_documents(
        self,
        trip: dict[str, Any],
        blocks: list[str],
        warnings: list[str],
        approved: list[str],
    ) -> None:
        ids = self._split_ids(trip.get("cte_document_ids"))
        if not ids:
            warnings.append("Nenhum CT-e vinculado a viagem.")
            return
        invalid: list[str] = []
        for document_id in ids:
            document = self._linked_record("erp_transport_fiscal_documents", document_id)
            if not document:
                invalid.append(f"CT-e {document_id} nao encontrado")
                continue
            status = str(document.get("status") or "").strip()
            protocol = str(document.get("protocol") or "").strip()
            if status != "Emitido" or not protocol:
                invalid.append(
                    f"CT-e {document.get('document_number') or document_id} sem emissao/protocolo valido"
                )
        if invalid:
            blocks.append("; ".join(invalid) + ".")
        else:
            approved.append("Documentos fiscais de transporte aptos.")

    def _evaluate_checklists(
        self,
        trip: dict[str, Any],
        checklist_rows_by_table: dict[str, list[dict[str, Any]]],
        blocks: list[str],
        approved: list[str],
    ) -> None:
        operation = str(trip.get("operation_origin") or trip.get("trip_type") or "").strip()
        if not required_checklists_for_operation(operation):
            return
        try:
            assert_transport_checklists_allow_liberation(
                operation=operation,
                checklist_rows_by_table=checklist_rows_by_table,
            )
        except ValueError as error:
            blocks.append(str(error))
            return
        approved.append("Checklists operacionais aprovados.")

    def _ensure_vehicle(self, trip: dict[str, Any], actions: list[str]) -> int | None:
        existing_id = self._optional_int(trip.get("vehicle_id"))
        if existing_id:
            return existing_id
        plate = self._plate(trip.get("tractor_plate"))
        if not plate:
            return None
        existing = self.repository.find_by_field("erp_vehicles", "plate", plate)
        if existing:
            actions.append(f"Veiculo {plate} vinculado ao cadastro existente.")
            return int(existing["id"])
        vehicle_id = self.repository.create(
            "erp_vehicles",
            {
                "code": plate,
                "plate": plate,
                "vehicle_type": "Cavalo",
                "ownership": "Terceiro" if trip.get("third_party_contract_id") else "Proprio",
                "status": "Ativo",
                "driver_id": self._optional_int(trip.get("driver_id")),
                "third_party_id": self._optional_int(trip.get("carrier_id")),
                "renavam": "",
                "document_expires_at": "",
                "odometer": 0,
                "notes": f"Criado automaticamente pela prontidao da viagem {trip.get('trip_number') or trip.get('id')}.",
            },
        )
        actions.append(f"Veiculo {plate} criado automaticamente.")
        return int(vehicle_id)

    def _ensure_driver(self, trip: dict[str, Any], actions: list[str]) -> int | None:
        existing_id = self._optional_int(trip.get("driver_id"))
        if existing_id:
            return existing_id
        document = self._digits(trip.get("driver_document"))
        name = str(trip.get("driver_name") or "").strip()
        if not document and not name:
            return None
        existing = None
        if document:
            existing = self.repository.find_by_field("erp_drivers", "document", document)
        if existing is None and name:
            existing = self._find_driver_by_name(name)
        if existing:
            actions.append(f"Motorista {existing.get('name') or name} vinculado ao cadastro existente.")
            return int(existing["id"])
        code = document or self._code_from_text(name, prefix="MOT")
        driver_id = self.repository.create(
            "erp_drivers",
            {
                "code": code,
                "name": name or code,
                "document": document,
                "cnh_number": "",
                "cnh_category": "",
                "cnh_expires_at": "",
                "phone": "",
                "status": "Ativo",
                "notes": f"Criado automaticamente pela prontidao da viagem {trip.get('trip_number') or trip.get('id')}.",
            },
        )
        actions.append(f"Motorista {name or code} criado automaticamente.")
        return int(driver_id)

    def _find_driver_by_name(self, name: str) -> dict[str, Any] | None:
        rows = self.repository.list_records("erp_drivers", term=name, limit=25)
        needle = " ".join(str(name or "").strip().casefold().split())
        for row in rows:
            candidate = " ".join(str(row.get("name") or "").strip().casefold().split())
            if candidate == needle:
                return row
        return None

    def _ensure_trip_receivable(self, trip: dict[str, Any], actions: list[str]) -> int | None:
        title_number = self._trip_financial_title(trip)
        if not title_number:
            return None
        existing = self.repository.find_by_field("erp_accounts_receivable", "title_number", title_number)
        if existing:
            actions.append(f"Conta a receber {title_number} ja existia e foi mantida.")
            return int(existing["id"])
        customer_id = self._optional_int(trip.get("recipient_id"))
        amount = self._money(trip.get("freight_value"))
        if (not customer_id or amount <= 0) and trip.get("cte_document_ids"):
            for document_id in self._split_ids(trip.get("cte_document_ids")):
                document = self._linked_record("erp_transport_fiscal_documents", document_id)
                if not document:
                    continue
                customer_id = customer_id or self._optional_int(document.get("customer_id"))
                amount = amount or self._money(document.get("total_amount"))
                if customer_id and amount > 0:
                    break
        if not customer_id:
            actions.append("Financeiro nao gerado: viagem sem cliente/pagador vinculado.")
            return None
        if amount <= 0:
            actions.append("Financeiro nao gerado: viagem sem valor de frete/CT-e.")
            return None
        receivable_id = self.repository.create(
            "erp_accounts_receivable",
            {
                "title_number": title_number,
                "customer_id": customer_id,
                "source_type": "trip",
                "source_id": str(trip.get("id") or ""),
                "cost_center": "",
                "description": f"Receita automatica da viagem {trip.get('trip_number') or trip.get('id')}.",
                "amount": amount,
                "due_date": str(trip.get("planned_arrival_at") or trip.get("planned_departure_at") or "")[:10],
                "received_at": "",
                "status": "Faturado",
            },
        )
        actions.append(f"Conta a receber {title_number} criada automaticamente.")
        return int(receivable_id)

    def _persist_readiness_items(self, trip: dict[str, Any], result: ReadinessResult) -> int:
        trip_id = self._optional_int(trip.get("id"))
        if not trip_id:
            return 0
        self.repository.execute(
            """
            DELETE FROM erp_trip_readiness_items
            WHERE trip_id = ?
              AND company_id = ?
              AND branch_id = ?
            """,
            (trip_id, *self.repository.scope_values()),
        )
        rows = [
            *self._readiness_rows(trip, "Bloqueio", "Critica", "Aberto", result.blocks),
            *self._readiness_rows(trip, "Alerta", "Alta", "Aberto", result.warnings),
            *self._readiness_rows(trip, "Aprovado", "Info", "Aprovado", result.approved),
        ]
        for row in rows:
            self.repository.create("erp_trip_readiness_items", row)
        return len(rows)

    def _readiness_rows(
        self,
        trip: dict[str, Any],
        item_type: str,
        severity: str,
        status: str,
        messages: tuple[str, ...],
    ) -> list[dict[str, Any]]:
        return [
            {
                "trip_id": self._optional_int(trip.get("id")),
                "trip_number": str(trip.get("trip_number") or "").strip(),
                "item_type": item_type,
                "severity": severity,
                "category": self._category_for_message(message),
                "message": str(message),
                "status": status,
                "source": "operational_readiness",
                "resolved_at": "",
            }
            for message in messages
        ]

    @staticmethod
    def _category_for_message(message: Any) -> str:
        text = str(message or "").casefold()
        if any(token in text for token in ("veiculo", "placa", "frota", "cavalo")):
            return "Frota"
        if any(token in text for token in ("motorista", "cnh", "condutor")):
            return "Condutor"
        if "contrato" in text:
            return "Contrato"
        if any(token in text for token in ("ct-e", "fiscal", "protocolo")):
            return "Fiscal"
        if "checklist" in text:
            return "Checklist"
        if any(token in text for token in ("financeiro", "receber", "frete")):
            return "Financeiro"
        return "Operacao"

    def _linked_record(self, table_name: str, record_id: Any) -> dict[str, Any] | None:
        parsed = self._optional_int(record_id)
        if not parsed:
            return None
        return self.repository.find_by_id(table_name, parsed)

    @staticmethod
    def _filled(value: Any) -> bool:
        return bool(str(value or "").strip())

    @staticmethod
    def _split_ids(value: Any) -> list[int]:
        ids: list[int] = []
        for raw in str(value or "").replace(";", ",").split(","):
            try:
                parsed = int(float(raw.strip()))
            except ValueError:
                continue
            if parsed not in ids:
                ids.append(parsed)
        return ids

    @classmethod
    def _plate(cls, value: Any) -> str:
        return cls._clean_code(value).replace("-", "").replace(" ", "")[:10]

    @classmethod
    def _digits(cls, value: Any) -> str:
        return "".join(char for char in str(value or "") if char.isdigit())

    @classmethod
    def _code_from_text(cls, value: Any, *, prefix: str) -> str:
        code = cls._clean_code(value)
        if not code:
            code = "AUTO"
        return f"{prefix}-{code[:24]}"

    @staticmethod
    def _clean_code(value: Any) -> str:
        text = str(value or "").strip().upper()
        result = []
        for char in text:
            if char.isalnum():
                result.append(char)
            elif char in {"-", "_"}:
                result.append(char)
        return "".join(result)

    @staticmethod
    def _optional_int(value: Any) -> int | None:
        text = str(value or "").strip()
        if not text:
            return None
        try:
            return int(float(text))
        except ValueError:
            return None

    @staticmethod
    def _money(value: Any) -> float:
        text = str(value or "0").strip()
        if "," in text:
            text = text.replace(".", "").replace(",", ".")
        try:
            return float(text)
        except ValueError:
            return 0.0

    @classmethod
    def _trip_financial_title(cls, trip: dict[str, Any]) -> str:
        number = cls._clean_code(trip.get("trip_number") or trip.get("id"))
        return f"VIA-{number}" if number else ""

    @staticmethod
    def _expired(value: Any) -> bool:
        text = str(value or "").strip()[:10]
        if not text:
            return False
        try:
            return date.fromisoformat(text) < date.today()
        except ValueError:
            return False
