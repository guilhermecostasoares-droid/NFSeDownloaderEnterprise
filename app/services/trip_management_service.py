from __future__ import annotations

import json
import math
from datetime import datetime
from typing import Any

import requests


class TripManagementError(RuntimeError):
    pass


class TripManagementService:
    """Routes, trip planning and CT-e to trip assistant."""

    WORKFLOW_SEQUENCE = (
        "Planejada",
        "Programada",
        "Chegada",
        "Em operacao",
        "Liberada",
        "Em transito",
        "Concluida",
    )
    TERMINAL_STATUSES = {"Concluida", "Cancelada"}

    def __init__(self, repository, config: dict[str, Any] | None = None, *, session_factory=requests.Session):
        self.repository = repository
        self.config = config or {}
        self.session_factory = session_factory

    def calculate_distance(self, values: dict[str, Any]) -> dict[str, Any]:
        origin = self._point(values, "origin")
        destination = self._point(values, "destination")
        provider = str(values.get("distance_provider") or self._settings().get("distance_provider") or "haversine")
        if provider == "osrm":
            result = self._osrm_distance(origin, destination)
            if result:
                return result
        if origin["latitude"] and origin["longitude"] and destination["latitude"] and destination["longitude"]:
            km = self._haversine_km(
                origin["latitude"],
                origin["longitude"],
                destination["latitude"],
                destination["longitude"],
            )
            return {"distance_km": round(km, 3), "distance_source": "haversine", "estimated_duration_min": 0}
        manual = self._money(values.get("distance_km"))
        if manual > 0:
            return {"distance_km": manual, "distance_source": "manual", "estimated_duration_min": 0}
        raise TripManagementError("Informe coordenadas ou distancia manual para calcular a rota.")

    def create_route(self, values: dict[str, Any]) -> int:
        route = self._normalize_route(values)
        if route["distance_km"] <= 0:
            route.update(self.calculate_distance(route))
        self._validate_route(route)
        return self.repository.create("erp_routes", route)

    def update_route(self, route_id: int, values: dict[str, Any]) -> None:
        route = self._normalize_route(values)
        if route["distance_km"] <= 0:
            route.update(self.calculate_distance(route))
        self._validate_route(route)
        self.repository.update("erp_routes", int(route_id), route)

    def suggest_trip_from_cte(self, cte_document_id: int) -> dict[str, Any]:
        cte = self.repository.find_by_id("erp_transport_fiscal_documents", int(cte_document_id))
        if not cte:
            raise TripManagementError("CT-e nao encontrado.")
        payload = self._payload(cte)
        values = self._trip_defaults_from_document(cte, payload)
        missing = [
            field
            for field in (
                "trip_number",
                "operation_origin",
                "origin_address",
                "destination_address",
                "tractor_plate",
                "driver_name",
            )
            if not str(values.get(field) or "").strip()
        ]
        return {"cte": cte, "payload": payload, "values": values, "missing_fields": missing}

    def create_trip_from_cte(self, cte_document_id: int, values: dict[str, Any]) -> int:
        suggestion = self.suggest_trip_from_cte(cte_document_id)
        trip_values = {**suggestion["values"], **(values or {})}
        trip_values["cte_document_ids"] = self._merge_ids(trip_values.get("cte_document_ids"), cte_document_id)
        trip_values["fiscal_document_ids"] = self._merge_ids(trip_values.get("fiscal_document_ids"), cte_document_id)
        trip = self._normalize_trip(trip_values)
        if trip["distance_km"] <= 0:
            try:
                trip.update(self.calculate_distance(trip))
            except TripManagementError:
                pass
        self._validate_trip(trip)
        trip_id = self.repository.create("erp_trips", trip)
        cte = suggestion["cte"]
        self.repository.create(
            "erp_trip_cte_links",
            {
                "trip_id": trip_id,
                "cte_document_id": int(cte_document_id),
                "access_key": cte.get("access_key") or "",
                "document_number": cte.get("document_number") or "",
                "series": cte.get("series") or "",
                "total_amount": cte.get("total_amount") or 0,
            },
        )
        self._create_or_keep_trip_document_link(trip_id, cte)
        from app.services.operational_readiness_service import OperationalReadinessService

        OperationalReadinessService(self.repository).prepare_trip_master_data(trip_id)
        return trip_id

    def suggest_trip_from_fiscal_document(self, fiscal_document_id: int) -> dict[str, Any]:
        document = self.repository.find_by_id("erp_transport_fiscal_documents", int(fiscal_document_id))
        if not document:
            raise TripManagementError("Documento fiscal nao encontrado.")
        payload = self._payload(document)
        values = self._trip_defaults_from_document(document, payload)
        missing = [
            field
            for field in (
                "trip_number",
                "operation_origin",
                "origin_address",
                "destination_address",
                "tractor_plate",
                "driver_name",
            )
            if not str(values.get(field) or "").strip()
        ]
        return {"document": document, "payload": payload, "values": values, "missing_fields": missing}

    def create_trip_from_fiscal_document(self, fiscal_document_id: int, values: dict[str, Any]) -> int:
        suggestion = self.suggest_trip_from_fiscal_document(fiscal_document_id)
        document = suggestion["document"]
        trip_values = {**suggestion["values"], **(values or {})}
        trip_values["fiscal_document_ids"] = self._merge_ids(trip_values.get("fiscal_document_ids"), fiscal_document_id)
        if str(document.get("document_type") or "").strip().casefold() == "ct-e":
            trip_values["cte_document_ids"] = self._merge_ids(trip_values.get("cte_document_ids"), fiscal_document_id)
        trip = self._normalize_trip(trip_values)
        if trip["distance_km"] <= 0:
            try:
                trip.update(self.calculate_distance(trip))
            except TripManagementError:
                pass
        self._validate_trip(trip)
        trip_id = self.repository.create("erp_trips", trip)
        self._create_or_keep_trip_document_link(trip_id, document)
        if str(document.get("document_type") or "").strip().casefold() == "ct-e":
            self._create_or_keep_trip_cte_link(trip_id, document)
        from app.services.operational_readiness_service import OperationalReadinessService

        OperationalReadinessService(self.repository).prepare_trip_master_data(trip_id)
        return trip_id

    def link_cte_to_trip(self, trip_id: int, cte_document_id: int) -> int:
        trip = self.repository.find_by_id("erp_trips", int(trip_id))
        cte = self.repository.find_by_id("erp_transport_fiscal_documents", int(cte_document_id))
        if not trip or not cte:
            raise TripManagementError("Viagem ou CT-e nao encontrado.")
        self.repository.update_field(
            "erp_trips",
            int(trip_id),
            "cte_document_ids",
            self._merge_ids(trip.get("cte_document_ids"), cte_document_id),
        )
        self.repository.update_field(
            "erp_trips",
            int(trip_id),
            "fiscal_document_ids",
            self._merge_ids(trip.get("fiscal_document_ids"), cte_document_id),
        )
        self._fill_trip_origin_destination_from_document(int(trip_id), cte)
        self._create_or_keep_trip_document_link(int(trip_id), cte)
        return self._create_or_keep_trip_cte_link(
            int(trip_id),
            cte,
        )

    def link_fiscal_document_to_trip(self, trip_id: int, fiscal_document_id: int) -> int:
        trip = self.repository.find_by_id("erp_trips", int(trip_id))
        document = self.repository.find_by_id("erp_transport_fiscal_documents", int(fiscal_document_id))
        if not trip or not document:
            raise TripManagementError("Viagem ou documento fiscal nao encontrado.")
        self.repository.update_field(
            "erp_trips",
            int(trip_id),
            "fiscal_document_ids",
            self._merge_ids(trip.get("fiscal_document_ids"), fiscal_document_id),
        )
        if str(document.get("document_type") or "").strip().casefold() == "ct-e":
            self.repository.update_field(
                "erp_trips",
                int(trip_id),
                "cte_document_ids",
                self._merge_ids(trip.get("cte_document_ids"), fiscal_document_id),
            )
            self._create_or_keep_trip_cte_link(int(trip_id), document)
        self._fill_trip_origin_destination_from_document(int(trip_id), document)
        return self._create_or_keep_trip_document_link(int(trip_id), document)

    def create_trip_from_loading_transport(self, transport: dict[str, Any], values: dict[str, Any] | None = None) -> int:
        if not transport:
            raise TripManagementError("Transporte de carregamento nao informado.")
        trip_values = {**self._trip_defaults_from_loading_transport(transport), **(values or {})}
        trip = self._normalize_trip(trip_values)
        self._validate_trip(trip)
        trip_id = self.repository.create("erp_trips", trip)
        from app.services.operational_readiness_service import OperationalReadinessService

        OperationalReadinessService(self.repository).prepare_trip_master_data(trip_id)
        return trip_id

    def advance_trip_workflow(
        self,
        trip_id: int,
        to_status: str,
        *,
        event_at: str = "",
        actor: str = "",
        message: str = "",
        source: str = "trip_workflow",
    ) -> dict[str, Any]:
        trip = self.repository.find_by_id("erp_trips", int(trip_id))
        if not trip:
            raise TripManagementError("Viagem nao encontrada.")
        target = self._workflow_status(to_status)
        current = self._workflow_status(trip.get("status") or "Planejada")
        if not self._can_transition(current, target):
            raise TripManagementError(f"Transicao invalida da viagem: {current} -> {target}.")
        timestamp = self._event_timestamp(event_at)
        values = {**trip, "status": target}
        if target == "Em transito" and not str(values.get("actual_departure_at") or "").strip():
            values["actual_departure_at"] = timestamp
        if target == "Concluida" and not str(values.get("actual_arrival_at") or "").strip():
            values["actual_arrival_at"] = timestamp
        self.repository.update("erp_trips", int(trip_id), self._normalize_trip(values))
        event_id = self.repository.create(
            "erp_trip_workflow_events",
            {
                "trip_id": int(trip_id),
                "trip_number": trip.get("trip_number") or "",
                "from_status": current,
                "to_status": target,
                "event_at": timestamp,
                "actor": actor,
                "source": source or "trip_workflow",
                "message": message,
            },
        )
        snapshot = self.evaluate_trip_productivity(int(trip_id), persist=True)
        return {
            "trip_id": int(trip_id),
            "event_id": event_id,
            "from_status": current,
            "to_status": target,
            "event_at": timestamp,
            "productivity": snapshot,
        }

    def next_trip_workflow_step(self, trip_id: int) -> dict[str, Any]:
        trip = self.repository.find_by_id("erp_trips", int(trip_id))
        if not trip:
            raise TripManagementError("Viagem nao encontrada.")
        current = self._workflow_status(trip.get("status") or "Planejada")
        if current in self.TERMINAL_STATUSES:
            return {"trip_id": int(trip_id), "current_status": current, "next_status": ""}
        try:
            next_status = self.WORKFLOW_SEQUENCE[self.WORKFLOW_SEQUENCE.index(current) + 1]
        except (ValueError, IndexError):
            next_status = ""
        return {"trip_id": int(trip_id), "current_status": current, "next_status": next_status}

    def evaluate_trip_productivity(self, trip_id: int, *, persist: bool = True) -> dict[str, Any]:
        trip = self.repository.find_by_id("erp_trips", int(trip_id))
        if not trip:
            raise TripManagementError("Viagem nao encontrada.")
        planned_departure = self._parse_datetime(trip.get("planned_departure_at"))
        planned_arrival = self._parse_datetime(trip.get("planned_arrival_at"))
        actual_departure = self._parse_datetime(trip.get("actual_departure_at"))
        actual_arrival = self._parse_datetime(trip.get("actual_arrival_at"))
        planned_duration = self._minutes_between(planned_departure, planned_arrival)
        actual_duration = self._minutes_between(actual_departure, actual_arrival)
        delay_departure = self._delay_minutes(planned_departure, actual_departure)
        delay_arrival = self._delay_minutes(planned_arrival, actual_arrival)
        efficiency = round(planned_duration / actual_duration, 4) if planned_duration > 0 and actual_duration > 0 else 0.0
        productivity_status, message = self._productivity_status(
            trip,
            planned_departure=planned_departure,
            planned_arrival=planned_arrival,
            actual_departure=actual_departure,
            actual_arrival=actual_arrival,
            delay_departure=delay_departure,
            delay_arrival=delay_arrival,
        )
        snapshot = {
            "trip_id": int(trip_id),
            "trip_number": trip.get("trip_number") or "",
            "status": trip.get("status") or "",
            "planned_departure_at": trip.get("planned_departure_at") or "",
            "planned_arrival_at": trip.get("planned_arrival_at") or "",
            "actual_departure_at": trip.get("actual_departure_at") or "",
            "actual_arrival_at": trip.get("actual_arrival_at") or "",
            "planned_duration_min": planned_duration,
            "actual_duration_min": actual_duration,
            "delay_departure_min": delay_departure,
            "delay_arrival_min": delay_arrival,
            "cycle_efficiency": efficiency,
            "freight_value": self._money(trip.get("freight_value")),
            "distance_km": self._money(trip.get("distance_km")),
            "weight": self._money(trip.get("weight")),
            "productivity_status": productivity_status,
            "message": message,
        }
        if persist:
            snapshot_id = self.repository.create("erp_trip_productivity_snapshots", snapshot)
            snapshot["snapshot_id"] = snapshot_id
        return snapshot

    def productivity_report(self, *, limit: int = 500) -> dict[str, Any]:
        rows = self.repository.list_records("erp_trips", limit=limit)
        snapshots = [self.evaluate_trip_productivity(int(row["id"]), persist=True) for row in rows]
        delayed = [item for item in snapshots if item["productivity_status"] == "Atrasada"]
        on_time = [item for item in snapshots if item["productivity_status"] == "No prazo"]
        pending = [item for item in snapshots if item["productivity_status"] == "Sem plano"]
        return {
            "processed": len(snapshots),
            "delayed": len(delayed),
            "on_time": len(on_time),
            "pending_plan": len(pending),
            "total_freight_value": round(sum(item["freight_value"] for item in snapshots), 2),
            "total_distance_km": round(sum(item["distance_km"] for item in snapshots), 3),
            "items": snapshots,
        }

    def _create_or_keep_trip_cte_link(self, trip_id: int, cte: dict[str, Any]) -> int:
        existing = self._existing_link("erp_trip_cte_links", "cte_document_id", trip_id, cte.get("id"))
        if existing:
            return int(existing["id"])
        return self.repository.create(
            "erp_trip_cte_links",
            {
                "trip_id": int(trip_id),
                "cte_document_id": int(cte.get("id")),
                "access_key": cte.get("access_key") or "",
                "document_number": cte.get("document_number") or "",
                "series": cte.get("series") or "",
                "total_amount": cte.get("total_amount") or 0,
            },
        )

    def _create_or_keep_trip_document_link(self, trip_id: int, document: dict[str, Any]) -> int:
        existing = self._existing_link("erp_trip_document_links", "fiscal_document_id", trip_id, document.get("id"))
        if existing:
            return int(existing["id"])
        return self.repository.create(
            "erp_trip_document_links",
            {
                "trip_id": int(trip_id),
                "fiscal_document_id": int(document.get("id")),
                "document_type": document.get("document_type") or "",
                "access_key": document.get("access_key") or "",
                "document_number": document.get("document_number") or "",
                "series": document.get("series") or "",
                "total_amount": document.get("total_amount") or 0,
            },
        )

    def _trip_defaults_from_document(self, document: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
        linked = payload.get("linked_documents") if isinstance(payload.get("linked_documents"), list) else []
        shipper = self._document_party(payload, "sender", fallback_id=payload.get("sender_party_id"))
        recipient = self._document_party(
            payload,
            "recipient",
            fallback_id=payload.get("recipient_party_id") or document.get("customer_id"),
        )
        document_type = str(document.get("document_type") or "Documento fiscal").strip()
        source_type = self._document_source_type(document_type)
        return {
            "trip_number": str(payload.get("transport_number") or document.get("source_id") or f"VIA-{document_type}-{document.get('id')}").strip(),
            "status": "Planejada",
            "trip_type": "Fiscal",
            "operation_origin": str(payload.get("operation_origin") or document_type),
            "route_id": None,
            "origin_zip": str(payload.get("origin_zip") or shipper.get("address_zip") or ""),
            "origin_address": str(payload.get("origin_address") or self._party_address(shipper) or payload.get("origin_municipality_code") or shipper.get("name") or ""),
            "origin_city": str(payload.get("origin_city") or shipper.get("city") or payload.get("sender_name") or ""),
            "origin_state": str(payload.get("origin_state") or shipper.get("state") or payload.get("uf") or ""),
            "destination_zip": str(payload.get("destination_zip") or recipient.get("address_zip") or ""),
            "destination_address": str(payload.get("destination_address") or self._party_address(recipient) or payload.get("destination_municipality_code") or recipient.get("name") or ""),
            "destination_city": str(payload.get("destination_city") or recipient.get("city") or payload.get("recipient_name") or ""),
            "destination_state": str(payload.get("destination_state") or recipient.get("state") or payload.get("uf") or ""),
            "distance_km": self._money(payload.get("distance_km")),
            "planned_departure_at": "",
            "planned_arrival_at": "",
            "actual_departure_at": "",
            "actual_arrival_at": "",
            "carrier_id": document.get("carrier_id"),
            "vehicle_id": document.get("vehicle_id"),
            "tractor_plate": str(payload.get("vehicle_plate") or ""),
            "trailer_plates": str(payload.get("trailer_plates") or ""),
            "driver_id": document.get("driver_id"),
            "driver_name": str(payload.get("driver_name") or ""),
            "driver_document": str(payload.get("driver_document") or ""),
            "shipper_id": shipper.get("id"),
            "recipient_id": recipient.get("id") or document.get("customer_id"),
            "cte_document_ids": str(document.get("id") or "") if document_type.casefold() == "ct-e" else "",
            "fiscal_document_ids": str(document.get("id") or ""),
            "mdfe_document_id": None,
            "ciot_document_id": None,
            "third_party_contract_id": None,
            "cargo_value": self._money(payload.get("cargo_value")) or sum(self._money(item.get("total_amount")) for item in linked),
            "freight_value": self._money(payload.get("freight_value") or document.get("total_amount")),
            "weight": self._money(payload.get("gross_weight")) or sum(self._money(item.get("gross_weight")) for item in linked),
            "volumes": self._money(payload.get("volumes")) or sum(self._money(item.get("volumes")) for item in linked),
            "source_type": source_type,
            "source_id": str(document.get("id") or ""),
            "notes": str(payload.get("general_observations") or document.get("notes") or ""),
        }

    def _trip_defaults_from_loading_transport(self, transport: dict[str, Any]) -> dict[str, Any]:
        transport_number = self._first_payload(transport, "TransporteId", "NumeroTransporte", "Transporte")
        driver_name = self._first_payload(transport, "Motorista", "Nome Motorista")
        driver_document = self._first_payload(transport, "CPF Motorista", "CPF", "Documento Motorista")
        vehicle_plate = self._first_payload(transport, "Cavalo", "Placa Cavalo", "Veiculo", "VeiculoCavaloId")
        destination = self._first_payload(transport, "Destino", "Cliente", "Destinatario", "Destinatário")
        customer = self._first_payload(transport, "Cliente", "Destinatario", "Destinatário")
        driver = self._find_driver_for_transport(driver_name, driver_document)
        vehicle = self._find_vehicle_for_transport(vehicle_plate)
        recipient = self._find_party_by_name(customer or destination)
        return {
            "trip_number": transport_number or f"VIA-CARGA-{datetime.now().strftime('%Y%m%d%H%M%S')}",
            "status": "Planejada",
            "trip_type": "Carregamento",
            "operation_origin": "terminal",
            "route_id": None,
            "origin_zip": "",
            "origin_address": self._first_payload(transport, "Origem") or "Terminal",
            "origin_city": self._first_payload(transport, "Cidade Origem", "Origem Cidade"),
            "origin_state": self._first_payload(transport, "UF Origem", "Origem UF"),
            "destination_zip": str(recipient.get("address_zip") or ""),
            "destination_address": self._party_address(recipient) or destination,
            "destination_city": str(recipient.get("city") or self._first_payload(transport, "Cidade Destino", "Destino Cidade")),
            "destination_state": str(recipient.get("state") or self._first_payload(transport, "UF Destino", "Destino UF")),
            "distance_km": 0,
            "planned_departure_at": str(self._first_payload(transport, "Data Prevista", "DataPrevista", "DataAgendamento"))[:10],
            "planned_arrival_at": "",
            "actual_departure_at": "",
            "actual_arrival_at": "",
            "carrier_id": None,
            "vehicle_id": vehicle.get("id"),
            "tractor_plate": vehicle.get("plate") or vehicle_plate,
            "trailer_plates": self._first_payload(transport, "Carreta", "Carreta 1"),
            "driver_id": driver.get("id"),
            "driver_name": driver.get("name") or driver_name,
            "driver_document": driver.get("document") or driver_document,
            "shipper_id": None,
            "recipient_id": recipient.get("id"),
            "cte_document_ids": "",
            "fiscal_document_ids": "",
            "mdfe_document_id": None,
            "ciot_document_id": None,
            "third_party_contract_id": None,
            "cargo_value": 0,
            "freight_value": 0,
            "weight": self._money(self._first_payload(transport, "Peso", "Peso Previsto", "PesoPrevisto")),
            "volumes": self._money(self._first_payload(transport, "Volumes")),
            "source_type": "terminal_loading_transport",
            "source_id": transport_number,
            "notes": "Criada automaticamente a partir de carregamento do Terminal Expedire.",
        }

    def _normalize_route(self, values: dict[str, Any]) -> dict[str, Any]:
        return {
            "route_code": self._clean(values.get("route_code")).upper(),
            "name": self._clean(values.get("name")),
            "origin_zip": self._digits(values.get("origin_zip")),
            "origin_address": self._clean(values.get("origin_address")),
            "origin_city": self._clean(values.get("origin_city")),
            "origin_state": self._clean(values.get("origin_state")).upper()[:2],
            "origin_latitude": self._money(values.get("origin_latitude")),
            "origin_longitude": self._money(values.get("origin_longitude")),
            "destination_zip": self._digits(values.get("destination_zip")),
            "destination_address": self._clean(values.get("destination_address")),
            "destination_city": self._clean(values.get("destination_city")),
            "destination_state": self._clean(values.get("destination_state")).upper()[:2],
            "destination_latitude": self._money(values.get("destination_latitude")),
            "destination_longitude": self._money(values.get("destination_longitude")),
            "distance_km": self._money(values.get("distance_km")),
            "distance_source": self._clean(values.get("distance_source")),
            "estimated_duration_min": self._optional_int(values.get("estimated_duration_min")) or 0,
            "toll_estimate": self._money(values.get("toll_estimate")),
            "active": self._int_bool(values.get("active", 1)),
            "notes": self._clean(values.get("notes")),
        }

    def _normalize_trip(self, values: dict[str, Any]) -> dict[str, Any]:
        allowed = set(self.repository.TABLE_FIELDS["erp_trips"])
        normalized = {}
        for key in allowed:
            normalized[key] = values.get(key)
        normalized["trip_number"] = self._clean(normalized.get("trip_number")).upper()
        normalized["status"] = self._clean(normalized.get("status")) or "Planejada"
        normalized["route_id"] = self._optional_int(normalized.get("route_id"))
        normalized["carrier_id"] = self._optional_int(normalized.get("carrier_id"))
        normalized["vehicle_id"] = self._optional_int(normalized.get("vehicle_id"))
        normalized["driver_id"] = self._optional_int(normalized.get("driver_id"))
        normalized["shipper_id"] = self._optional_int(normalized.get("shipper_id"))
        normalized["recipient_id"] = self._optional_int(normalized.get("recipient_id"))
        normalized["mdfe_document_id"] = self._optional_int(normalized.get("mdfe_document_id"))
        normalized["ciot_document_id"] = self._optional_int(normalized.get("ciot_document_id"))
        normalized["third_party_contract_id"] = self._optional_int(normalized.get("third_party_contract_id"))
        for key in ("distance_km", "cargo_value", "freight_value", "weight", "volumes"):
            normalized[key] = self._money(normalized.get(key))
        for key in ("origin_zip", "destination_zip", "driver_document"):
            normalized[key] = self._digits(normalized.get(key))
        for key in ("origin_state", "destination_state", "tractor_plate"):
            normalized[key] = self._clean(normalized.get(key)).upper().replace("-", "")
        for key in allowed - {
            "route_id",
            "carrier_id",
            "vehicle_id",
            "driver_id",
            "shipper_id",
            "recipient_id",
            "mdfe_document_id",
            "ciot_document_id",
            "third_party_contract_id",
            "distance_km",
            "cargo_value",
            "freight_value",
            "weight",
            "volumes",
        }:
            normalized[key] = self._clean(normalized.get(key))
        return normalized

    @staticmethod
    def _validate_route(values: dict[str, Any]) -> None:
        if not values.get("route_code") or not values.get("name"):
            raise TripManagementError("Informe codigo e nome da rota.")

    @staticmethod
    def _validate_trip(values: dict[str, Any]) -> None:
        missing = [field for field in ("trip_number", "origin_address", "destination_address") if not values.get(field)]
        if missing:
            raise TripManagementError("Campos obrigatorios da viagem: " + ", ".join(missing))

    def _fill_trip_origin_destination_from_document(self, trip_id: int, document: dict[str, Any]) -> None:
        trip = self.repository.find_by_id("erp_trips", int(trip_id))
        if not trip:
            return
        values = self._trip_defaults_from_document(document, self._payload(document))
        updates = {}
        for field in (
            "origin_zip",
            "origin_address",
            "origin_city",
            "origin_state",
            "destination_zip",
            "destination_address",
            "destination_city",
            "destination_state",
            "shipper_id",
            "recipient_id",
        ):
            if not str(trip.get(field) or "").strip() and values.get(field):
                updates[field] = values[field]
        for field, value in updates.items():
            self.repository.update_field("erp_trips", int(trip_id), field, value)

    def _document_party(self, payload: dict[str, Any], role: str, *, fallback_id: Any = None) -> dict[str, Any]:
        fallback = self._optional_int(fallback_id)
        if fallback:
            party = self.repository.find_by_id("erp_parties", fallback)
            if party:
                return party
        keys = self._party_payload_keys(role)
        document = self._digits(self._first_payload(payload, *keys["document"]))
        if document:
            existing = self.repository.find_by_field("erp_parties", "document", document)
            if existing:
                return existing
        name = self._first_payload(payload, *keys["name"])
        if not document and not name:
            return {}
        party_type = "Cliente" if role == "recipient" else "Parceiro"
        party_id = self.repository.create(
            "erp_parties",
            {
                "code": document or self._clean_code(name),
                "name": name or document,
                "document": document,
                "party_type": party_type,
                "is_customer": 1 if role == "recipient" else 0,
                "is_supplier": 0,
                "is_carrier": 0,
                "is_third_party": 0,
                "is_payer": 1 if role == "recipient" else 0,
                "city": self._first_payload(payload, *keys["city"]),
                "state": self._first_payload(payload, *keys["state"]).upper()[:2],
                "address_street": self._first_payload(payload, *keys["address"]),
                "address_number": self._first_payload(payload, *keys["number"]),
                "address_district": self._first_payload(payload, *keys["district"]),
                "address_zip": self._digits(self._first_payload(payload, *keys["zip"])),
                "municipality_code": self._digits(self._first_payload(payload, *keys["municipality_code"])),
                "active": 1,
                "notes": "Criado automaticamente a partir de documento fiscal vinculado a viagem.",
            },
        )
        return self.repository.find_by_id("erp_parties", party_id) or {}

    def _find_driver_for_transport(self, name: str, document: str) -> dict[str, Any]:
        digits = self._digits(document)
        if digits:
            found = self.repository.find_by_field("erp_drivers", "document", digits)
            if found:
                return found
        needle = " ".join(str(name or "").casefold().split())
        if not needle:
            return {}
        for row in self.repository.list_records("erp_drivers", term=name, limit=20):
            if " ".join(str(row.get("name") or "").casefold().split()) == needle:
                return row
        return {}

    def _find_vehicle_for_transport(self, plate: str) -> dict[str, Any]:
        normalized = self._clean(plate).upper().replace("-", "").replace(" ", "")
        if not normalized:
            return {}
        found = self.repository.find_by_field("erp_vehicles", "plate", normalized)
        return found or {}

    def _find_party_by_name(self, name: str) -> dict[str, Any]:
        needle = " ".join(str(name or "").casefold().split())
        if not needle:
            return {}
        for row in self.repository.list_records("erp_parties", term=name, limit=20):
            if " ".join(str(row.get("name") or "").casefold().split()) == needle:
                return row
        return {}

    @staticmethod
    def _party_payload_keys(role: str) -> dict[str, tuple[str, ...]]:
        if role == "recipient":
            return {
                "document": ("recipient_document", "receiver_document", "customer_document", "tomador_document", "tomador_cnpj"),
                "name": ("recipient_name", "receiver_name", "customer_name", "tomador_name", "tomador_razao_social"),
                "address": ("recipient_address", "receiver_address", "customer_address", "tomador_address"),
                "number": ("recipient_address_number", "receiver_address_number", "customer_address_number", "tomador_address_number"),
                "district": ("recipient_district", "receiver_district", "customer_district", "tomador_district"),
                "zip": ("recipient_zip", "receiver_zip", "customer_zip", "tomador_zip"),
                "city": ("recipient_city", "receiver_city", "customer_city", "tomador_city"),
                "state": ("recipient_state", "receiver_state", "customer_state", "tomador_state"),
                "municipality_code": ("recipient_municipality_code", "receiver_municipality_code", "customer_municipality_code", "tomador_municipality_code"),
            }
        return {
            "document": ("sender_document", "shipper_document", "provider_document", "prestador_document", "prestador_cnpj"),
            "name": ("sender_name", "shipper_name", "provider_name", "prestador_name", "prestador_razao_social"),
            "address": ("sender_address", "shipper_address", "provider_address", "prestador_address"),
            "number": ("sender_address_number", "shipper_address_number", "provider_address_number", "prestador_address_number"),
            "district": ("sender_district", "shipper_district", "provider_district", "prestador_district"),
            "zip": ("sender_zip", "shipper_zip", "provider_zip", "prestador_zip"),
            "city": ("sender_city", "shipper_city", "provider_city", "prestador_city"),
            "state": ("sender_state", "shipper_state", "provider_state", "prestador_state"),
            "municipality_code": ("sender_municipality_code", "shipper_municipality_code", "provider_municipality_code", "prestador_municipality_code"),
        }

    @classmethod
    def _party_address(cls, party: dict[str, Any]) -> str:
        street = cls._clean(party.get("address_street"))
        if not street:
            return ""
        number = cls._clean(party.get("address_number")) or "S/N"
        district = cls._clean(party.get("address_district"))
        return " - ".join(item for item in (f"{street}, {number}", district) if item)

    def _existing_link(self, table_name: str, document_field: str, trip_id: Any, document_id: Any) -> dict[str, Any] | None:
        rows = self.repository.query(
            f"""
            SELECT *
            FROM {table_name}
            WHERE trip_id = ?
              AND {document_field} = ?
              AND company_id = ?
              AND branch_id = ?
            LIMIT 1
            """,
            (int(trip_id), int(document_id), *self.repository.scope_values()),
        )
        return dict(rows[0]) if rows else None

    @staticmethod
    def _document_source_type(document_type: str) -> str:
        cleaned = document_type.strip().casefold()
        if cleaned == "ct-e":
            return "cte"
        if cleaned == "nfs-e":
            return "nfse"
        return "fiscal_document"

    def _osrm_distance(self, origin: dict[str, float], destination: dict[str, float]) -> dict[str, Any] | None:
        if not (origin["latitude"] and origin["longitude"] and destination["latitude"] and destination["longitude"]):
            return None
        base_url = str(self._settings().get("osrm_url") or "").strip()
        if not base_url:
            return None
        session = self.session_factory()
        try:
            url = (
                f"{base_url.rstrip('/')}/route/v1/driving/"
                f"{origin['longitude']},{origin['latitude']};{destination['longitude']},{destination['latitude']}"
            )
            response = session.get(url, params={"overview": "false"}, timeout=float(self._settings().get("timeout") or 20))
            response.raise_for_status()
            data = response.json()
        finally:
            session.close()
        routes = data.get("routes") if isinstance(data, dict) else None
        if not routes:
            return None
        route = routes[0]
        return {
            "distance_km": round(float(route.get("distance") or 0) / 1000, 3),
            "distance_source": "osrm",
            "estimated_duration_min": int(round(float(route.get("duration") or 0) / 60)),
        }

    @staticmethod
    def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
        radius = 6371.0088
        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)
        delta_phi = math.radians(lat2 - lat1)
        delta_lambda = math.radians(lon2 - lon1)
        a = math.sin(delta_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
        return radius * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    def _point(self, values: dict[str, Any], prefix: str) -> dict[str, float]:
        return {
            "latitude": self._money(values.get(f"{prefix}_latitude")),
            "longitude": self._money(values.get(f"{prefix}_longitude")),
        }

    def _payload(self, record: dict[str, Any]) -> dict[str, Any]:
        raw = str(record.get("payload_json") or "").strip()
        if not raw:
            return {}
        try:
            loaded = json.loads(raw)
            return loaded if isinstance(loaded, dict) else {}
        except json.JSONDecodeError:
            return {}

    def _settings(self) -> dict[str, Any]:
        settings = self.config.get("trip_management", {}) if isinstance(self.config, dict) else {}
        return settings if isinstance(settings, dict) else {}

    @classmethod
    def _workflow_status(cls, value: Any) -> str:
        text = str(value or "").strip()
        aliases = {
            "planejada": "Planejada",
            "programada": "Programada",
            "agendada": "Programada",
            "chegada": "Chegada",
            "em operacao": "Em operacao",
            "em operação": "Em operacao",
            "operando": "Em operacao",
            "liberada": "Liberada",
            "em transito": "Em transito",
            "em trânsito": "Em transito",
            "em andamento": "Em transito",
            "concluida": "Concluida",
            "concluída": "Concluida",
            "cancelada": "Cancelada",
        }
        return aliases.get(text.casefold(), text if text in (*cls.WORKFLOW_SEQUENCE, "Cancelada") else "Planejada")

    @classmethod
    def _can_transition(cls, current: str, target: str) -> bool:
        if current == target:
            return True
        if current in cls.TERMINAL_STATUSES:
            return False
        if target == "Cancelada":
            return True
        if target not in cls.WORKFLOW_SEQUENCE or current not in cls.WORKFLOW_SEQUENCE:
            return False
        return cls.WORKFLOW_SEQUENCE.index(target) == cls.WORKFLOW_SEQUENCE.index(current) + 1

    @staticmethod
    def _event_timestamp(value: Any) -> str:
        text = str(value or "").strip()
        if text:
            return text
        return datetime.now().isoformat(timespec="seconds")

    @staticmethod
    def _parse_datetime(value: Any) -> datetime | None:
        text = str(value or "").strip()
        if not text:
            return None
        candidates = [text, text.replace("Z", "+00:00")]
        if len(text) == 10:
            candidates.append(f"{text}T00:00:00")
        for candidate in candidates:
            try:
                return datetime.fromisoformat(candidate)
            except ValueError:
                pass
        for fmt in ("%d/%m/%Y %H:%M", "%d/%m/%Y"):
            try:
                return datetime.strptime(text, fmt)
            except ValueError:
                pass
        return None

    @staticmethod
    def _minutes_between(start: datetime | None, end: datetime | None) -> int:
        if not start or not end:
            return 0
        return max(0, int(round((end - start).total_seconds() / 60)))

    @staticmethod
    def _delay_minutes(planned: datetime | None, actual: datetime | None) -> int:
        if not planned or not actual:
            return 0
        return max(0, int(round((actual - planned).total_seconds() / 60)))

    @staticmethod
    def _productivity_status(
        trip: dict[str, Any],
        *,
        planned_departure: datetime | None,
        planned_arrival: datetime | None,
        actual_departure: datetime | None,
        actual_arrival: datetime | None,
        delay_departure: int,
        delay_arrival: int,
    ) -> tuple[str, str]:
        if not planned_departure and not planned_arrival:
            return "Sem plano", "Informe saida/chegada planejada para medir produtividade."
        if delay_departure > 0 or delay_arrival > 0:
            return "Atrasada", f"Atraso saida: {delay_departure} min. Atraso chegada: {delay_arrival} min."
        status = str(trip.get("status") or "")
        if status == "Concluida" and actual_departure and actual_arrival:
            return "No prazo", "Viagem concluida dentro do planejado."
        if planned_departure and not actual_departure:
            return "Planejada", "Aguardando saida real."
        if planned_arrival and not actual_arrival:
            return "Em acompanhamento", "Aguardando chegada real."
        return "No prazo", "Sem atraso calculado."

    @staticmethod
    def _first_payload(payload: dict[str, Any], *keys: str) -> str:
        for key in keys:
            text = str(payload.get(key) or "").strip()
            if text:
                return text
        return ""

    @staticmethod
    def _merge_ids(raw: Any, new_id: Any) -> str:
        values = [item for item in str(raw or "").replace(";", ",").split(",") if item.strip()]
        text = str(new_id or "").strip()
        if text and text not in values:
            values.append(text)
        return ",".join(values)

    @staticmethod
    def _clean(value: Any) -> str:
        return str(value or "").strip()

    @classmethod
    def _digits(cls, value: Any) -> str:
        return "".join(char for char in cls._clean(value) if char.isdigit())

    @staticmethod
    def _money(value: Any) -> float:
        text = str(value or "0").strip()
        if "," in text:
            text = text.replace(".", "").replace(",", ".")
        try:
            return float(text)
        except ValueError:
            return 0.0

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
    def _int_bool(value: Any) -> int:
        if isinstance(value, bool):
            return 1 if value else 0
        return 1 if str(value or "").strip().casefold() in {"1", "true", "sim", "yes", "ativo"} else 0

    @staticmethod
    def _clean_code(value: Any) -> str:
        text = str(value or "").strip().upper()
        result = []
        for char in text:
            if char.isalnum():
                result.append(char)
            elif char in {"-", "_"}:
                result.append(char)
        return "".join(result) or "AUTO"
