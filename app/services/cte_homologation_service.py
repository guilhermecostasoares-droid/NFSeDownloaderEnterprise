from __future__ import annotations

import json
from typing import Any

from app.services.fiscal_emission_service import FiscalEmissionError, FiscalEmissionService


class CteHomologationError(RuntimeError):
    pass


class CteHomologationService:
    """CT-e homologation workflow: profile validation, fiscal numbering and rejection retry."""

    ACCEPTED_CSTAT = {"100", "101", "110", "135"}
    REQUIRED_PROFILE_FIELDS = (
        "name",
        "environment",
        "uf",
        "issuer_cnpj",
        "issuer_state_registration",
        "series",
        "cfop",
        "cst",
        "modal",
        "service_type",
        "cte_type",
        "origin_municipality_code",
        "destination_municipality_code",
    )

    def __init__(
        self,
        repository,
        fiscal_emission_service: FiscalEmissionService,
    ):
        self.repository = repository
        self.fiscal_emission_service = fiscal_emission_service

    def validate_profile(self, profile_id: int) -> dict[str, Any]:
        profile = self._profile(profile_id)
        errors = self._profile_errors(profile)
        warnings = []
        if not profile.get("service_taker_id") and str(profile.get("service_taker_role") or "") not in {
            "remetente",
            "destinatario",
        }:
            warnings.append("Tomador sera resolvido pelo payload do CT-e ou precisara ser informado.")
        return {
            "profile_id": int(profile_id),
            "valid": not errors,
            "errors": errors,
            "warnings": warnings,
            "environment": profile.get("environment") or "homologacao",
            "series": profile.get("series") or "1",
        }

    def prepare_homologation_document(
        self,
        fiscal_document_id: int,
        *,
        profile_id: int | None = None,
        certificate_password: str = "",
    ) -> dict[str, Any]:
        document = self._cte_document(fiscal_document_id)
        profile = self._resolve_profile(profile_id, document)
        validation = self.validate_profile(int(profile["id"]))
        if validation["errors"]:
            self._mark_document_validation(fiscal_document_id, "Inconsistente", validation["errors"])
            return {
                "status": "Inconsistente",
                "document_id": int(fiscal_document_id),
                "profile_id": int(profile["id"]),
                "errors": validation["errors"],
                "warnings": validation["warnings"],
            }

        document = self._ensure_numbered(document, profile)
        payload = self._payload(document, profile)
        payload_errors = self.fiscal_emission_service.validate_document_payload("CT-e", payload)
        if payload_errors:
            self._mark_document_validation(fiscal_document_id, "Inconsistente", payload_errors)
            return {
                "status": "Inconsistente",
                "document_id": int(fiscal_document_id),
                "profile_id": int(profile["id"]),
                "errors": payload_errors,
                "warnings": validation["warnings"],
            }

        try:
            result = self.fiscal_emission_service.prepare_homologation_document(
                fiscal_document_id,
                payload,
                certificate_password=certificate_password,
            )
        except FiscalEmissionError as error:
            raise CteHomologationError(str(error)) from error
        self.repository.update_field(
            "erp_transport_fiscal_documents",
            int(fiscal_document_id),
            "status",
            "Preparado",
        )
        self.repository.update_field(
            "erp_transport_fiscal_documents",
            int(fiscal_document_id),
            "xml_path",
            result.get("request_xml_path") or "",
        )
        return {
            **result,
            "document_id": int(fiscal_document_id),
            "profile_id": int(profile["id"]),
            "document_number": document.get("document_number"),
            "series": document.get("series"),
            "warnings": validation["warnings"],
        }

    def register_homologation_response(
        self,
        fiscal_document_id: int,
        response: dict[str, Any],
    ) -> dict[str, Any]:
        document = self._cte_document(fiscal_document_id)
        payload = response or {}
        cstat = str(payload.get("cstat") or payload.get("rejection_code") or "").strip()
        protocol = str(payload.get("protocol") or payload.get("nProt") or "").strip()
        access_key = str(payload.get("access_key") or payload.get("chCTe") or "").strip()
        reason = str(payload.get("reason") or payload.get("xMotivo") or payload.get("rejection_message") or "").strip()
        accepted = bool(protocol) or cstat in self.ACCEPTED_CSTAT
        status = "Autorizado" if accepted else "Rejeitado"
        document_status = "Emitido" if accepted else "Rejeitado"
        self.repository.create(
            "erp_fiscal_emission_attempts",
            {
                "fiscal_document_id": int(fiscal_document_id),
                "document_type": "CT-e",
                "environment": document.get("environment") or "homologacao",
                "status": status,
                "request_xml_path": document.get("xml_path") or "",
                "signed_xml_path": document.get("signed_xml_path") or "",
                "response_payload": json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str),
                "protocol": protocol,
                "access_key": access_key,
                "rejection_code": cstat,
                "rejection_message": reason,
            },
        )
        updates = {
            "status": document_status,
            "validation_status": status,
            "validation_errors": "",
            "protocol": protocol,
            "access_key": access_key,
            "rejection_code": "" if accepted else cstat,
            "rejection_message": "" if accepted else reason,
        }
        for field, value in updates.items():
            self.repository.update_field("erp_transport_fiscal_documents", int(fiscal_document_id), field, value)
        return {
            "document_id": int(fiscal_document_id),
            "status": document_status,
            "validation_status": status,
            "accepted": accepted,
            "protocol": protocol,
            "access_key": access_key,
            "rejection_code": "" if accepted else cstat,
            "rejection_message": "" if accepted else reason,
        }

    def reprocess_rejected_document(
        self,
        fiscal_document_id: int,
        *,
        profile_id: int | None = None,
        certificate_password: str = "",
    ) -> dict[str, Any]:
        document = self._cte_document(fiscal_document_id)
        if not self._is_rejected(document):
            raise CteHomologationError("Reprocessamento permitido apenas para CT-e rejeitado.")
        for field in ("protocol", "rejection_code", "rejection_message", "validation_errors"):
            self.repository.update_field("erp_transport_fiscal_documents", int(fiscal_document_id), field, "")
        self.repository.update_field("erp_transport_fiscal_documents", int(fiscal_document_id), "status", "Rascunho")
        self.repository.update_field("erp_transport_fiscal_documents", int(fiscal_document_id), "validation_status", "Reprocessando")
        return self.prepare_homologation_document(
            int(fiscal_document_id),
            profile_id=profile_id,
            certificate_password=certificate_password,
        )

    def _ensure_numbered(self, document: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
        current_number = str(document.get("document_number") or "").strip()
        if current_number and not current_number.upper().startswith(("CTE-", "CTE-MAN", "CTE-LOT")):
            self._sync_reserved_number(profile, current_number)
            return document
        number = self._reserve_number(profile)
        values = {**document}
        values.update(
            {
                "document_number": str(number),
                "document_type": "CT-e",
                "environment": "homologacao",
                "model": "57",
                "series": str(profile.get("series") or "1"),
                "issuer_cnpj": self._digits(profile.get("issuer_cnpj")),
            }
        )
        self.repository.update("erp_transport_fiscal_documents", int(document["id"]), values)
        return self.repository.find_by_id("erp_transport_fiscal_documents", int(document["id"])) or values

    def _reserve_number(self, profile: dict[str, Any]) -> int:
        series = str(profile.get("series") or "1").strip()
        rows = self.repository.query(
            """
            SELECT *
            FROM erp_fiscal_series
            WHERE company_id = ?
              AND branch_id = ?
              AND document_type = 'CT-e'
              AND series = ?
              AND environment = 'homologacao'
            LIMIT 1
            """,
            (*self.repository.scope_values(), series),
        )
        if rows:
            record = dict(rows[0])
        else:
            series_id = self.repository.create(
                "erp_fiscal_series",
                {
                    "document_type": "CT-e",
                    "model": "57",
                    "series": series,
                    "next_number": 1,
                    "environment": "homologacao",
                    "active": 1,
                },
            )
            record = self.repository.find_by_id("erp_fiscal_series", series_id) or {}
        number = max(1, int(record.get("next_number") or 1))
        self.repository.update(
            "erp_fiscal_series",
            int(record["id"]),
            {**record, "next_number": number + 1, "active": 1},
        )
        return number

    def _sync_reserved_number(self, profile: dict[str, Any], current_number: str) -> None:
        try:
            number = int(current_number)
        except ValueError:
            return
        series = str(profile.get("series") or "1").strip()
        rows = self.repository.query(
            """
            SELECT *
            FROM erp_fiscal_series
            WHERE company_id = ?
              AND branch_id = ?
              AND document_type = 'CT-e'
              AND series = ?
              AND environment = 'homologacao'
            LIMIT 1
            """,
            (*self.repository.scope_values(), series),
        )
        if rows:
            record = dict(rows[0])
            next_number = max(int(record.get("next_number") or 1), number + 1)
            self.repository.update(
                "erp_fiscal_series",
                int(record["id"]),
                {**record, "next_number": next_number, "active": 1},
            )
            return
        self.repository.create(
            "erp_fiscal_series",
            {
                "document_type": "CT-e",
                "model": "57",
                "series": series,
                "next_number": number + 1,
                "environment": "homologacao",
                "active": 1,
            },
        )

    def _payload(self, document: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
        payload = self._json_dict(profile.get("default_payload_json"))
        payload.update(self._json_dict(document.get("payload_json")))
        for key in (
            "environment",
            "uf",
            "issuer_cnpj",
            "issuer_state_registration",
            "series",
            "cfop",
            "cst",
            "modal",
            "service_type",
            "cte_type",
            "origin_municipality_code",
            "destination_municipality_code",
            "service_taker_id",
            "service_taker_role",
        ):
            if profile.get(key) not in (None, ""):
                payload[key] = profile.get(key)
        payload["document_type"] = "CT-e"
        payload["document_number"] = document.get("document_number")
        payload["series"] = document.get("series") or payload.get("series") or profile.get("series") or "1"
        payload["issuer_cnpj"] = self._digits(payload.get("issuer_cnpj") or document.get("issuer_cnpj"))
        payload["service_taker_document"] = self._resolve_service_taker_document(payload)
        payload["freight_value"] = payload.get("freight_value") or document.get("total_amount") or 0
        payload.setdefault("municipality_code", payload.get("origin_municipality_code") or "")
        return payload

    def _resolve_profile(self, profile_id: int | None, document: dict[str, Any]) -> dict[str, Any]:
        if profile_id:
            return self._profile(int(profile_id))
        rows = self.repository.query(
            """
            SELECT *
            FROM erp_cte_profiles
            WHERE company_id = ?
              AND branch_id = ?
              AND active = 1
              AND environment = 'homologacao'
              AND (? = '' OR series = ?)
            ORDER BY profile_scope DESC, id DESC
            LIMIT 1
            """,
            (*self.repository.scope_values(), str(document.get("series") or ""), str(document.get("series") or "")),
        )
        if not rows:
            raise CteHomologationError("Cadastre um perfil CT-e ativo para a filial antes da homologacao.")
        return dict(rows[0])

    def _profile(self, profile_id: int) -> dict[str, Any]:
        profile = self.repository.find_by_id("erp_cte_profiles", int(profile_id))
        if not profile:
            raise CteHomologationError("Perfil CT-e nao encontrado.")
        return profile

    def _cte_document(self, fiscal_document_id: int) -> dict[str, Any]:
        document = self.repository.find_by_id("erp_transport_fiscal_documents", int(fiscal_document_id))
        if not document:
            raise CteHomologationError("Documento fiscal nao encontrado.")
        if str(document.get("document_type") or "") != "CT-e":
            raise CteHomologationError("Sprint 3 homologa apenas documentos CT-e.")
        if str(document.get("environment") or "homologacao") != "homologacao":
            raise CteHomologationError("Homologacao CT-e bloqueia documentos em producao.")
        return document

    def _profile_errors(self, profile: dict[str, Any]) -> list[str]:
        errors = [f"{field}: obrigatorio no perfil CT-e." for field in self.REQUIRED_PROFILE_FIELDS if not str(profile.get(field) or "").strip()]
        if len(self._digits(profile.get("issuer_cnpj"))) != 14:
            errors.append("issuer_cnpj: informe CNPJ emitente com 14 digitos.")
        uf = str(profile.get("uf") or "").strip()
        if len(uf) != 2:
            errors.append("uf: informe UF com 2 letras.")
        for field in ("origin_municipality_code", "destination_municipality_code"):
            value = self._digits(profile.get(field))
            if value and len(value) != 7:
                errors.append(f"{field}: informe codigo IBGE com 7 digitos.")
        if str(profile.get("environment") or "homologacao") != "homologacao":
            errors.append("environment: Sprint 3 esta liberado apenas para homologacao.")
        return errors

    def _mark_document_validation(self, fiscal_document_id: int, status: str, errors: list[str]) -> None:
        self.repository.update_field("erp_transport_fiscal_documents", int(fiscal_document_id), "validation_status", status)
        self.repository.update_field("erp_transport_fiscal_documents", int(fiscal_document_id), "validation_errors", "\n".join(errors))

    def _resolve_service_taker_document(self, payload: dict[str, Any]) -> str:
        explicit = self._digits(payload.get("service_taker_document"))
        if explicit:
            return explicit
        service_taker_id = self._optional_int(payload.get("service_taker_id"))
        if service_taker_id:
            party = self.repository.find_by_id("erp_parties", service_taker_id) or {}
            party_document = self._digits(party.get("document"))
            if party_document:
                return party_document
        role = str(payload.get("service_taker_role") or "").strip().casefold()
        if role == "destinatario":
            return self._digits(payload.get("recipient_document"))
        return self._digits(payload.get("sender_document"))

    @staticmethod
    def _json_dict(raw: Any) -> dict[str, Any]:
        text = str(raw or "").strip()
        if not text:
            return {}
        try:
            loaded = json.loads(text)
        except json.JSONDecodeError:
            return {}
        return loaded if isinstance(loaded, dict) else {}

    @staticmethod
    def _is_rejected(document: dict[str, Any]) -> bool:
        return str(document.get("status") or "").casefold() == "rejeitado" or bool(
            str(document.get("rejection_code") or document.get("rejection_message") or "").strip()
        )

    @staticmethod
    def _digits(value: Any) -> str:
        return "".join(char for char in str(value or "") if char.isdigit())

    @staticmethod
    def _optional_int(value: Any) -> int | None:
        text = str(value or "").strip()
        if not text:
            return None
        try:
            return int(float(text))
        except ValueError:
            return None
