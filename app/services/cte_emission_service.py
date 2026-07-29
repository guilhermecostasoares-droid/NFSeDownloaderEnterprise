from __future__ import annotations

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Any

from app.services.transport_invoice_xml_service import TransportInvoiceXmlService


class CteEmissionError(RuntimeError):
    pass


class CteEmissionService:
    """Manual and batch CT-e draft creation from NF-e XML/access keys."""

    MODES = {"one_per_invoice", "single_cte"}
    ALLOCATION_METHODS = {"invoice_weight", "weight", "volume"}

    def __init__(
        self,
        repository,
        config: dict[str, Any] | None = None,
        *,
        invoice_service_factory=TransportInvoiceXmlService,
    ):
        self.repository = repository
        self.config = config or {}
        self.invoice_service_factory = invoice_service_factory

    def list_profiles(self, term: str = "") -> list[dict[str, Any]]:
        return self.repository.list_records("erp_cte_profiles", term=term)

    def create_profile(self, values: dict[str, Any]) -> int:
        normalized = self._normalize_profile(values)
        self._validate_profile(normalized)
        return self.repository.create("erp_cte_profiles", normalized)

    def update_profile(self, profile_id: int, values: dict[str, Any]) -> None:
        normalized = self._normalize_profile(values)
        self._validate_profile(normalized)
        self.repository.update("erp_cte_profiles", int(profile_id), normalized)

    def suggest_profile_from_certificate(self, certificate_id: Any = None) -> dict[str, Any]:
        certificate = self._certificate_for_profile(certificate_id)
        holder_document = self._digits(certificate.get("holder_document"))
        label = str(certificate.get("label") or "").strip()
        environment = str(certificate.get("environment") or "homologacao").strip() or "homologacao"
        name_parts = ["CT-e"]
        if label:
            name_parts.append(label)
        elif holder_document:
            name_parts.append(holder_document)
        return self._normalize_profile(
            {
                "name": " - ".join(name_parts),
                "profile_scope": "branch",
                "invoice_reuse_policy": self.config.get("cte_invoice_reuse_policy") or "block_same_branch",
                "environment": environment,
                "uf": self._uf_from_certificate_settings(),
                "issuer_cnpj": holder_document,
                "issuer_state_registration": "",
                "series": "1",
                "cfop": "",
                "cst": "",
                "modal": "01",
                "service_type": "0",
                "cte_type": "0",
                "globalized": "0",
                "service_taker_role": "remetente",
                "active": 1,
                "default_payload_json": json.dumps(
                    {
                        "certificate_id": certificate.get("id"),
                        "certificate_label": label,
                        "certificate_valid_until": certificate.get("valid_until"),
                    },
                    ensure_ascii=False,
                    sort_keys=True,
                ),
            }
        )

    def create_manual_draft(self, values: dict[str, Any]) -> int:
        payload = self._manual_payload(values)
        self._validate_cte_payload(payload)
        document_number = str(values.get("document_number") or "").strip()
        return self.repository.create(
            "erp_transport_fiscal_documents",
            {
                "document_number": document_number,
                "document_type": "CT-e",
                "status": "Rascunho",
                "environment": "homologacao",
                "model": "57",
                "series": payload.get("series", ""),
                "issuer_cnpj": payload.get("issuer_cnpj", ""),
                "customer_id": payload.get("service_taker_id"),
                "carrier_id": payload.get("carrier_id"),
                "vehicle_id": payload.get("vehicle_id"),
                "driver_id": payload.get("driver_id"),
                "source_type": "manual",
                "source_id": "",
                "xml_path": "",
                "pdf_path": "",
                "issue_date": payload.get("issue_date", ""),
                "total_amount": payload.get("freight_value", 0),
                "access_key": "",
                "protocol": "",
                "rejection_code": "",
                "rejection_message": "",
                "payload_json": json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str),
                "validation_status": "Pendente",
                "validation_errors": "",
                "signed_xml_path": "",
                "notes": str(values.get("general_observations") or values.get("notes") or ""),
            },
        )

    def create_batch_from_nfe_keys(
        self,
        access_keys: list[str] | str,
        options: dict[str, Any],
        *,
        certificate_password: str = "",
        row_provider=None,
    ) -> dict[str, Any]:
        keys, mode, allocation_method, total_freight = self._batch_inputs(access_keys, options)
        profile = self._profile(options.get("profile_id"))
        batch_id = self.repository.create(
            "erp_cte_batch_jobs",
            {
                "batch_number": str(options.get("batch_number") or ""),
                "mode": mode,
                "allocation_method": allocation_method,
                "total_freight_value": total_freight,
                "service_taker_id": self._optional_int(options.get("service_taker_id") or profile.get("service_taker_id")),
                "profile_id": self._optional_int(options.get("profile_id")),
                "status": "Processando",
                "requested_keys": "\n".join(keys),
                "created_documents": "",
                "errors": "",
            },
        )

        invoices, errors = self._import_invoices(
            keys,
            transport_id=f"CTE-BATCH-{batch_id}",
            certificate_password=certificate_password,
            row_provider=row_provider,
        )

        if not invoices:
            self.repository.update_field("erp_cte_batch_jobs", batch_id, "status", "Erro")
            self.repository.update_field("erp_cte_batch_jobs", batch_id, "errors", "\n".join(errors))
            details = "\n".join(errors)
            raise CteEmissionError(
                "Nenhuma NF-e valida encontrada para criar CT-e."
                + (f"\n{details}" if details else "")
            )
        try:
            self._validate_batch_invoice_reuse_rules(invoices, options, profile)
        except CteEmissionError as error:
            self.repository.update_field("erp_cte_batch_jobs", batch_id, "status", "Erro")
            self.repository.update_field("erp_cte_batch_jobs", batch_id, "errors", str(error))
            raise

        allocations = self._final_allocations(invoices, total_freight, allocation_method, options)
        if mode == "one_per_invoice":
            total_freight = round(sum(allocations), 2)
            self.repository.update_field("erp_cte_batch_jobs", batch_id, "total_freight_value", total_freight)
        created_documents = []
        if mode == "one_per_invoice":
            for invoice, allocated in zip(invoices, allocations, strict=True):
                document_id = self._create_draft_for_invoices(
                    [invoice],
                    allocated,
                    options,
                    profile,
                    batch_id,
                )
                created_documents.append(document_id)
                self._link_invoice(document_id, batch_id, invoice, allocated, options, profile)
        else:
            document_id = self._create_draft_for_invoices(
                invoices,
                total_freight,
                options,
                profile,
                batch_id,
            )
            created_documents.append(document_id)
            for invoice, allocated in zip(invoices, allocations, strict=True):
                self._link_invoice(document_id, batch_id, invoice, allocated, options, profile)

        status = "Criado" if not errors else "Criado com pendencias"
        self.repository.update_field("erp_cte_batch_jobs", batch_id, "status", status)
        self.repository.update_field(
            "erp_cte_batch_jobs",
            batch_id,
            "created_documents",
            ",".join(str(item) for item in created_documents),
        )
        self.repository.update_field("erp_cte_batch_jobs", batch_id, "errors", "\n".join(errors))
        return {
            "batch_id": batch_id,
            "status": status,
            "created_documents": created_documents,
            "invoice_count": len(invoices),
            "errors": errors,
        }

    def preview_batch_from_nfe_keys(
        self,
        access_keys: list[str] | str,
        options: dict[str, Any],
        *,
        certificate_password: str = "",
        row_provider=None,
    ) -> dict[str, Any]:
        keys, mode, allocation_method, total_freight = self._preview_inputs(access_keys, options)
        profile = self._profile(options.get("profile_id"))
        invoices, errors = self._import_invoices(
            keys,
            transport_id="CTE-PREVIEW",
            certificate_password=certificate_password,
            row_provider=row_provider,
        )
        if not invoices:
            details = "\n".join(errors)
            raise CteEmissionError(
                "Nenhuma NF-e valida encontrada para criar a previa."
                + (f"\n{details}" if details else "")
            )
        if total_freight <= 0:
            total_freight = round(sum(float(item.get("freight_amount") or 0) for item in invoices), 2)
        allocations = self._allocate(invoices, total_freight, allocation_method)
        autofill = self._batch_autofill(invoices, options, profile, total_freight)
        return {
            "mode": mode,
            "allocation_method": allocation_method,
            "total_freight_value": total_freight,
            "invoice_count": len(invoices),
            "cargo_value": round(sum(item["total_amount"] for item in invoices), 2),
            "gross_weight": round(sum(item["gross_weight"] for item in invoices), 3),
            "net_weight": round(sum(item["net_weight"] for item in invoices), 3),
            "volumes": round(sum(item["volumes"] for item in invoices), 3),
            "autofill": autofill,
            "errors": errors,
            "items": [
                {
                    "access_key": invoice["access_key"],
                    "invoice_number": invoice["invoice_number"],
                    "issuer_name": invoice["issuer_name"],
                    "issuer_document": invoice["issuer_document"],
                    "issuer_city": invoice["issuer_city"],
                    "issuer_state": invoice["issuer_state"],
                    "recipient_name": invoice["recipient_name"],
                    "recipient_document": invoice["recipient_document"],
                    "recipient_city": invoice["recipient_city"],
                    "recipient_state": invoice["recipient_state"],
                    "total_amount": invoice["total_amount"],
                    "invoice_weight": invoice["gross_weight"],
                    "net_weight": invoice["net_weight"],
                    "volumes": invoice["volumes"],
                    "suggested_freight": allocated,
                    "xml_status": invoice["xml_status"],
                    "xml_path": invoice["xml_path"],
                }
                for invoice, allocated in zip(invoices, allocations, strict=True)
            ],
        }

    def import_sender_invoice_by_nfe_key(
        self,
        access_key: str,
        options: dict[str, Any] | None = None,
        *,
        certificate_password: str = "",
        row_provider=None,
    ) -> dict[str, Any]:
        options = options or {}
        keys = self._normalize_keys(access_key)
        if len(keys) != 1:
            raise CteEmissionError("Informe uma unica chave NF-e para importar.")
        invoices, errors = self._import_invoices(
            keys,
            transport_id="NFE-REMETENTE",
            certificate_password=certificate_password,
            row_provider=row_provider,
        )
        if not invoices:
            details = "\n".join(errors)
            raise CteEmissionError("Nenhuma NF-e valida encontrada para importar." + (f"\n{details}" if details else ""))

        invoice = invoices[0]
        cte_document_id = self._optional_int(options.get("cte_document_id"))
        batch_id = self._optional_int(options.get("batch_id"))
        allocated_freight = self._money(options.get("allocated_freight") or invoice.get("freight_amount"))
        values = self._linked_invoice_values(
            cte_document_id or None,
            batch_id or None,
            invoice,
            allocated_freight,
            rule_code="nfe_import_key",
            rule_result="imported_waiting_cte_link" if not cte_document_id else "imported_by_key",
        )
        existing = self.repository.find_by_field("erp_cte_linked_invoices", "access_key", invoice["access_key"])
        if existing:
            if cte_document_id:
                self._validate_invoice_reuse_rule(invoice["access_key"], cte_document_id, options, {})
            merged = {
                **existing,
                **values,
                "cte_document_id": cte_document_id or existing.get("cte_document_id"),
                "batch_id": batch_id or existing.get("batch_id"),
            }
            self.repository.update("erp_cte_linked_invoices", int(existing["id"]), merged)
            row = self.repository.find_by_id("erp_cte_linked_invoices", int(existing["id"])) or {}
            row["created"] = False
            return row

        if cte_document_id:
            self._validate_invoice_reuse_rule(invoice["access_key"], cte_document_id, options, {})
        record_id = self.repository.create("erp_cte_linked_invoices", values)
        row = self.repository.find_by_id("erp_cte_linked_invoices", record_id) or {"id": record_id}
        row["created"] = True
        return row

    def _create_draft_for_invoices(
        self,
        invoices: list[dict[str, Any]],
        freight_value: float,
        options: dict[str, Any],
        profile: dict[str, Any],
        batch_id: int,
    ) -> int:
        first = invoices[0]
        payload = self._payload_from_invoices(invoices, freight_value, options, profile)
        document_number = str(options.get("document_number") or "").strip()
        if len(invoices) > 1:
            document_number = ""
        return self.repository.create(
            "erp_transport_fiscal_documents",
            {
                "document_number": document_number,
                "document_type": "CT-e",
                "status": "Rascunho",
                "environment": "homologacao",
                "model": "57",
                "series": payload.get("series", ""),
                "issuer_cnpj": payload.get("issuer_cnpj", ""),
                "customer_id": payload.get("service_taker_id"),
                "carrier_id": payload.get("carrier_id"),
                "vehicle_id": payload.get("vehicle_id"),
                "driver_id": payload.get("driver_id"),
                "source_type": "cte_batch",
                "source_id": str(batch_id),
                "xml_path": "",
                "pdf_path": "",
                "issue_date": payload.get("issue_date", ""),
                "total_amount": freight_value,
                "access_key": "",
                "protocol": "",
                "rejection_code": "",
                "rejection_message": "",
                "payload_json": json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str),
                "validation_status": "Pendente",
                "validation_errors": "",
                "signed_xml_path": "",
                "notes": self._document_notes(payload, first["access_key"], len(invoices)),
            },
        )

    def _payload_from_invoices(
        self,
        invoices: list[dict[str, Any]],
        freight_value: float,
        options: dict[str, Any],
        profile: dict[str, Any],
    ) -> dict[str, Any]:
        first = invoices[0]
        service_taker_id = self._optional_int(options.get("service_taker_id") or profile.get("service_taker_id"))
        service_taker_role = str(options.get("service_taker_role") or profile.get("service_taker_role") or "remetente")
        payload = {
            **self._profile_payload(profile),
            "issue_date": str(options.get("issue_date") or datetime.now().isoformat(timespec="seconds")),
            "cfop": str(options.get("cfop") or profile.get("cfop") or ""),
            "cst": str(options.get("cst") or profile.get("cst") or ""),
            "modal": str(options.get("modal") or profile.get("modal") or "01"),
            "service_type": str(options.get("service_type") or profile.get("service_type") or "0"),
            "cte_type": str(options.get("cte_type") or profile.get("cte_type") or "0"),
            "series": str(options.get("series") or profile.get("series") or "1"),
            "issuer_cnpj": str(options.get("issuer_cnpj") or profile.get("issuer_cnpj") or ""),
            "issuer_state_registration": str(options.get("issuer_state_registration") or profile.get("issuer_state_registration") or ""),
            "uf": str(options.get("uf") or profile.get("uf") or first.get("issuer_state") or "MG"),
            "origin_municipality_code": str(options.get("origin_municipality_code") or profile.get("origin_municipality_code") or ""),
            "destination_municipality_code": str(options.get("destination_municipality_code") or profile.get("destination_municipality_code") or ""),
            "origin_address": str(options.get("origin_address") or first.get("issuer_address") or ""),
            "origin_city": str(options.get("origin_city") or first.get("issuer_city") or ""),
            "origin_state": str(options.get("origin_state") or first.get("issuer_state") or ""),
            "origin_zip": str(options.get("origin_zip") or first.get("issuer_zip") or ""),
            "destination_address": str(options.get("destination_address") or first.get("recipient_address") or ""),
            "destination_city": str(options.get("destination_city") or first.get("recipient_city") or ""),
            "destination_state": str(options.get("destination_state") or first.get("recipient_state") or ""),
            "destination_zip": str(options.get("destination_zip") or first.get("recipient_zip") or ""),
            "service_taker_id": service_taker_id,
            "service_taker_document": str(options.get("service_taker_document") or "").strip(),
            "service_taker_role": service_taker_role,
            "sender_document": first["issuer_document"],
            "sender_name": first["issuer_name"],
            "recipient_document": first["recipient_document"],
            "recipient_name": first["recipient_name"],
            "transport_number": str(options.get("transport_number") or ""),
            "vehicle_plate": str(options.get("vehicle_plate") or first.get("vehicle_plate") or ""),
            "general_observations": str(options.get("general_observations") or options.get("notes") or ""),
            "freight_value": round(float(freight_value), 2),
            "cargo_value": round(sum(item["total_amount"] for item in invoices), 2),
            "gross_weight": round(sum(item["gross_weight"] for item in invoices), 3),
            "net_weight": round(sum(item["net_weight"] for item in invoices), 3),
            "volumes": round(sum(item["volumes"] for item in invoices), 3),
            "linked_documents": [
                {
                    "access_key": item["access_key"],
                    "invoice_number": item["invoice_number"],
                    "invoice_series": item["invoice_series"],
                    "total_amount": item["total_amount"],
                    "gross_weight": item["gross_weight"],
                    "net_weight": item["net_weight"],
                    "volumes": item["volumes"],
                    "allocated_freight": round(float(freight_value), 2) if len(invoices) == 1 else None,
                }
                for item in invoices
            ],
        }
        payload["service_taker_document"] = self._resolve_service_taker_document(payload)
        self._validate_cte_payload(payload)
        return payload

    def _manual_payload(self, values: dict[str, Any]) -> dict[str, Any]:
        profile = self._profile(values.get("profile_id"))
        payload = {**self._profile_payload(profile), **values}
        payload["freight_value"] = self._money(payload.get("freight_value"))
        payload["cargo_value"] = self._money(payload.get("cargo_value"))
        payload["gross_weight"] = self._money(payload.get("gross_weight"))
        payload["volumes"] = self._money(payload.get("volumes"))
        payload["transport_number"] = str(payload.get("transport_number") or "").strip()
        payload["vehicle_plate"] = str(payload.get("vehicle_plate") or "").strip().upper()
        payload["general_observations"] = str(payload.get("general_observations") or payload.get("notes") or "").strip()
        payload["service_taker_id"] = self._optional_int(payload.get("service_taker_id"))
        payload["service_taker_document"] = self._resolve_service_taker_document(payload)
        payload["carrier_id"] = self._optional_int(payload.get("carrier_id"))
        payload["vehicle_id"] = self._optional_int(payload.get("vehicle_id"))
        payload["driver_id"] = self._optional_int(payload.get("driver_id"))
        return payload

    def _validate_cte_payload(self, payload: dict[str, Any]) -> None:
        required = (
            "issuer_cnpj",
            "issuer_state_registration",
            "uf",
            "cfop",
            "cst",
            "modal",
            "service_type",
            "service_taker_document",
            "sender_document",
            "recipient_document",
        )
        errors = [field for field in required if not str(payload.get(field) or "").strip()]
        if self._money(payload.get("freight_value")) <= 0:
            errors.append("freight_value")
        if errors:
            raise CteEmissionError("Campos obrigatorios do CT-e ausentes: " + ", ".join(errors))

    def _validate_batch_invoice_reuse_rules(
        self,
        invoices: list[dict[str, Any]],
        options: dict[str, Any],
        profile: dict[str, Any],
    ) -> None:
        for invoice in invoices:
            self._validate_invoice_reuse_rule(
                invoice["access_key"],
                0,
                options,
                profile,
            )

    def _link_invoice(
        self,
        document_id: int,
        batch_id: int,
        invoice: dict[str, Any],
        allocated_freight: float,
        options: dict[str, Any] | None = None,
        profile: dict[str, Any] | None = None,
    ) -> int:
        rule_code, rule_result = self._validate_invoice_reuse_rule(
            invoice["access_key"],
            document_id,
            options or {},
            profile or {},
        )
        return self.repository.create(
            "erp_cte_linked_invoices",
            self._linked_invoice_values(document_id, batch_id, invoice, allocated_freight, rule_code, rule_result),
        )

    @staticmethod
    def _linked_invoice_values(
        document_id: int | None,
        batch_id: int | None,
        invoice: dict[str, Any],
        allocated_freight: float,
        rule_code: str,
        rule_result: str,
    ) -> dict[str, Any]:
        return {
            "cte_document_id": document_id,
            "batch_id": batch_id,
            "sender_document_source": "terminal_notas_fiscais",
            "sender_document_id": invoice["access_key"],
            "access_key": invoice["access_key"],
            "invoice_number": invoice["invoice_number"],
            "invoice_series": invoice["invoice_series"],
            "invoice_model": invoice["invoice_model"],
            "issuer_document": invoice["issuer_document"],
            "issuer_name": invoice["issuer_name"],
            "recipient_document": invoice["recipient_document"],
            "recipient_name": invoice["recipient_name"],
            "total_amount": invoice["total_amount"],
            "gross_weight": invoice["gross_weight"],
            "net_weight": invoice["net_weight"],
            "volumes": invoice["volumes"],
            "allocated_freight": round(float(allocated_freight or 0), 2),
            "xml_path": invoice["xml_path"],
            "xml_hash": invoice["xml_hash"],
            "payload_json": json.dumps(invoice, ensure_ascii=False, sort_keys=True, default=str),
            "fiscal_rule_code": rule_code,
            "fiscal_rule_result": rule_result,
        }

    def _validate_invoice_reuse_rule(
        self,
        access_key: str,
        document_id: int,
        options: dict[str, Any],
        profile: dict[str, Any],
    ) -> tuple[str, str]:
        policy = self._invoice_reuse_policy(options, profile)
        rule_code = "cte_nfe_same_branch_reuse"
        if policy == "allow_same_branch":
            return rule_code, "allowed_by_policy"
        existing = self.repository.query(
            """
            SELECT id, cte_document_id
            FROM erp_cte_linked_invoices
            WHERE company_id = ?
              AND branch_id = ?
              AND access_key = ?
              AND COALESCE(cte_document_id, 0) <> ?
            LIMIT 1
            """,
            (*self.repository.scope_values(), access_key, int(document_id)),
        )
        if existing:
            linked_cte = existing[0]["cte_document_id"]
            raise CteEmissionError(
                "Esta NF-e ja esta vinculada a outro CT-e nesta filial. "
                "Altere a regra fiscal do perfil CT-e para permitir reutilizacao na mesma filial."
                f" CT-e existente: {linked_cte}."
            )
        return rule_code, "allowed_no_same_branch_reuse"

    def _invoice_reuse_policy(self, options: dict[str, Any], profile: dict[str, Any]) -> str:
        raw_policy = str(
            options.get("invoice_reuse_policy")
            or profile.get("invoice_reuse_policy")
            or self.config.get("cte_invoice_reuse_policy")
            or ""
        ).strip()
        if raw_policy in {"block_same_branch", "allow_same_branch"}:
            return raw_policy
        raw_allow = options.get("allow_same_branch_invoice_reuse")
        if raw_allow is None:
            raw_allow = self.config.get("allow_same_branch_invoice_reuse")
        if self._int_bool(raw_allow):
            return "allow_same_branch"
        return "block_same_branch"

    @staticmethod
    def _document_notes(payload: dict[str, Any], first_key: str, invoice_count: int) -> str:
        parts = [f"CT-e gerado de {invoice_count} NF-e. Primeira chave: {first_key}"]
        if payload.get("transport_number"):
            parts.append(f"Transporte: {payload['transport_number']}")
        if payload.get("vehicle_plate"):
            parts.append(f"Placa: {payload['vehicle_plate']}")
        if payload.get("general_observations"):
            parts.append(str(payload["general_observations"]))
        return " | ".join(parts)

    def _batch_inputs(
        self,
        access_keys: list[str] | str,
        options: dict[str, Any],
    ) -> tuple[list[str], str, str, float]:
        keys = self._normalize_keys(access_keys)
        if not keys:
            raise CteEmissionError("Informe ao menos uma chave de NF-e.")
        mode = str(options.get("mode") or "one_per_invoice").strip()
        if mode not in self.MODES:
            raise CteEmissionError("Modo invalido: use one_per_invoice ou single_cte.")
        allocation_method = str(options.get("allocation_method") or "invoice_weight").strip()
        if allocation_method not in self.ALLOCATION_METHODS:
            raise CteEmissionError("Rateio invalido: use invoice_weight ou volume.")
        allocation_method = "invoice_weight" if allocation_method == "weight" else allocation_method
        total_freight = self._money(options.get("total_freight_value"))
        if total_freight <= 0:
            raise CteEmissionError("Informe o valor total do frete.")
        return keys, mode, allocation_method, total_freight

    def _preview_inputs(
        self,
        access_keys: list[str] | str,
        options: dict[str, Any],
    ) -> tuple[list[str], str, str, float]:
        keys = self._normalize_keys(access_keys)
        if not keys:
            raise CteEmissionError("Informe ao menos uma chave de NF-e.")
        mode = str(options.get("mode") or "one_per_invoice").strip()
        if mode not in self.MODES:
            raise CteEmissionError("Modo invalido: use one_per_invoice ou single_cte.")
        allocation_method = str(options.get("allocation_method") or "invoice_weight").strip()
        if allocation_method not in self.ALLOCATION_METHODS:
            raise CteEmissionError("Rateio invalido: use invoice_weight ou volume.")
        allocation_method = "invoice_weight" if allocation_method == "weight" else allocation_method
        return keys, mode, allocation_method, self._money(options.get("total_freight_value"))

    def _import_invoices(
        self,
        keys: list[str],
        *,
        transport_id: str,
        certificate_password: str = "",
        row_provider=None,
    ) -> tuple[list[dict[str, Any]], list[str]]:
        invoices = []
        errors = []
        invoice_service = self.invoice_service_factory(
            self.config,
            row_provider=row_provider or (lambda _table: []),
            certificate_password=certificate_password,
        )
        for key in keys:
            try:
                values = invoice_service.import_by_access_key(
                    {"TransporteId": transport_id},
                    key,
                )
                invoices.append(self._invoice_from_values(values))
            except Exception as error:
                errors.append(f"{key}: {error}")
        return invoices, errors

    def _invoice_from_values(self, values: dict[str, Any]) -> dict[str, Any]:
        issuer_id = self._upsert_party(
            code=self._digits(values.get("EmitenteCNPJ")),
            name=values.get("EmitenteNome"),
            document=values.get("EmitenteCNPJ"),
            party_type="Cliente",
            address=self._party_address_from_values(values, "Emitente"),
        )
        recipient_id = self._upsert_party(
            code=self._digits(values.get("DestinatarioCNPJ")),
            name=values.get("DestinatarioNome"),
            document=values.get("DestinatarioCNPJ"),
            party_type="Cliente",
            address=self._party_address_from_values(values, "Destinatario"),
        )
        transporter_document = self._digits(values.get("TransportadoraCNPJ"))
        transporter_id = None
        if transporter_document:
            transporter_id = self._upsert_party(
                code=transporter_document,
                name=values.get("TransportadoraNome") or transporter_document,
                document=transporter_document,
                party_type="Transportadora",
            )
        return {
            "access_key": str(values.get("ChaveAcesso") or values.get("NotaFiscalId") or ""),
            "invoice_number": str(values.get("Numero") or ""),
            "invoice_series": str(values.get("Serie") or ""),
            "invoice_model": str(values.get("Modelo") or "55"),
            "issuer_document": self._digits(values.get("EmitenteCNPJ")),
            "issuer_name": str(values.get("EmitenteNome") or ""),
            "issuer_state": str(values.get("EmitenteUF") or ""),
            "issuer_party_id": issuer_id,
            "recipient_document": self._digits(values.get("DestinatarioCNPJ")),
            "recipient_name": str(values.get("DestinatarioNome") or ""),
            "recipient_party_id": recipient_id,
            "transporter_party_id": transporter_id,
            "total_amount": self._money(values.get("ValorTotal")),
            "freight_amount": self._money(values.get("ValorFrete")),
            "gross_weight": self._money(values.get("PesoBruto")),
            "net_weight": self._money(values.get("PesoLiquido")),
            "volumes": self._money(values.get("Volumes")),
            "issuer_address": str(values.get("EmitenteEndereco") or ""),
            "issuer_street": str(values.get("EmitenteLogradouro") or ""),
            "issuer_address_number": str(values.get("EmitenteNumeroEndereco") or ""),
            "issuer_district": str(values.get("EmitenteBairro") or ""),
            "issuer_zip": self._digits(values.get("EmitenteCEP")),
            "issuer_city": str(values.get("EmitenteMunicipio") or ""),
            "issuer_municipality_code": self._digits(values.get("EmitenteMunicipioCodigo")),
            "recipient_address": str(values.get("DestinatarioEndereco") or ""),
            "recipient_street": str(values.get("DestinatarioLogradouro") or ""),
            "recipient_address_number": str(values.get("DestinatarioNumeroEndereco") or ""),
            "recipient_district": str(values.get("DestinatarioBairro") or ""),
            "recipient_zip": self._digits(values.get("DestinatarioCEP")),
            "recipient_city": str(values.get("DestinatarioMunicipio") or ""),
            "recipient_state": str(values.get("DestinatarioUF") or ""),
            "recipient_municipality_code": self._digits(values.get("DestinatarioMunicipioCodigo")),
            "vehicle_plate": str(values.get("PlacaVeiculo") or "").strip().upper().replace("-", ""),
            "xml_status": str(values.get("XMLStatus") or ""),
            "xml_path": str(values.get("XMLArquivo") or ""),
            "xml_hash": str(values.get("XMLHash") or ""),
            "items_json": str(values.get("ItensJSON") or "[]"),
        }

    def _upsert_party(
        self,
        *,
        code: str,
        name: Any,
        document: Any,
        party_type: str,
        address: dict[str, Any] | None = None,
    ) -> int | None:
        clean_code = str(code or "").strip()
        clean_name = str(name or "").strip()
        clean_document = self._digits(document)
        if not clean_code or not clean_name:
            return None
        existing = self.repository.find_by_field("erp_parties", "code", clean_code)
        values = {
            "code": clean_code,
            "name": clean_name,
            "document": clean_document,
            "party_type": party_type,
            "is_customer": 1,
            "is_supplier": 1 if party_type in {"Fornecedor", "Transportadora"} else 0,
            "is_carrier": 1 if party_type == "Transportadora" else 0,
            "is_third_party": 0,
            "is_payer": 0,
            "email": "",
            "phone": "",
            "city": str((address or {}).get("city") or ""),
            "state": str((address or {}).get("state") or "")[:2].upper(),
            "municipal_registration": "",
            "address_street": str((address or {}).get("street") or ""),
            "address_number": str((address or {}).get("number") or ""),
            "address_district": str((address or {}).get("district") or ""),
            "address_zip": self._digits((address or {}).get("zip")),
            "municipality_code": self._digits((address or {}).get("municipality_code")),
            "payment_terms": "",
            "active": 1,
            "notes": "Criado/atualizado automaticamente a partir de NF-e para CT-e.",
        }
        if existing:
            self.repository.update("erp_parties", int(existing["id"]), {**existing, **values})
            return int(existing["id"])
        return self.repository.create("erp_parties", values)

    @staticmethod
    def _party_address_from_values(values: dict[str, Any], prefix: str) -> dict[str, Any]:
        return {
            "street": values.get(f"{prefix}Logradouro"),
            "number": values.get(f"{prefix}NumeroEndereco"),
            "district": values.get(f"{prefix}Bairro"),
            "zip": values.get(f"{prefix}CEP"),
            "city": values.get(f"{prefix}Municipio"),
            "state": values.get(f"{prefix}UF"),
            "municipality_code": values.get(f"{prefix}MunicipioCodigo"),
        }

    def _batch_autofill(
        self,
        invoices: list[dict[str, Any]],
        options: dict[str, Any],
        profile: dict[str, Any],
        total_freight: float,
    ) -> dict[str, Any]:
        first = invoices[0]
        return {
            **self._profile_payload(profile),
            "total_freight_value": total_freight,
            "vehicle_plate": str(options.get("vehicle_plate") or first.get("vehicle_plate") or ""),
            "service_taker_document": str(
                options.get("service_taker_document")
                or self._resolve_service_taker_document(
                    {
                        "service_taker_id": options.get("service_taker_id") or profile.get("service_taker_id"),
                        "service_taker_role": options.get("service_taker_role") or profile.get("service_taker_role") or "remetente",
                        "sender_document": first.get("issuer_document"),
                        "recipient_document": first.get("recipient_document"),
                    }
                )
                or ""
            ),
            "origin_municipality_code": str(
                options.get("origin_municipality_code")
                or profile.get("origin_municipality_code")
                or first.get("issuer_municipality_code")
                or ""
            ),
            "destination_municipality_code": str(
                options.get("destination_municipality_code")
                or profile.get("destination_municipality_code")
                or first.get("recipient_municipality_code")
                or ""
            ),
            "issuer_cnpj": str(options.get("issuer_cnpj") or profile.get("issuer_cnpj") or ""),
            "issuer_state_registration": str(
                options.get("issuer_state_registration") or profile.get("issuer_state_registration") or ""
            ),
            "uf": str(options.get("uf") or profile.get("uf") or first.get("issuer_state") or "MG"),
            "series": str(options.get("series") or profile.get("series") or "1"),
            "cfop": str(options.get("cfop") or profile.get("cfop") or ""),
            "cst": str(options.get("cst") or profile.get("cst") or ""),
        }

    def _allocate(
        self,
        invoices: list[dict[str, Any]],
        total_freight: float,
        method: str,
    ) -> list[float]:
        field = "gross_weight" if method == "invoice_weight" else "volumes"
        total_base = sum(max(0.0, float(item.get(field) or 0)) for item in invoices)
        if total_base <= 0:
            base_values = [1.0 for _item in invoices]
            total_base = float(len(invoices))
        else:
            base_values = [max(0.0, float(item.get(field) or 0)) for item in invoices]
        allocations = [round(total_freight * value / total_base, 2) for value in base_values]
        diff = round(total_freight - sum(allocations), 2)
        if allocations and diff:
            allocations[-1] = round(allocations[-1] + diff, 2)
        return allocations

    def _final_allocations(
        self,
        invoices: list[dict[str, Any]],
        total_freight: float,
        method: str,
        options: dict[str, Any],
    ) -> list[float]:
        overrides = self._freight_overrides(options.get("freight_values_text") or options.get("freight_overrides"))
        if not overrides:
            return self._allocate(invoices, total_freight, method)
        allocations = []
        missing = []
        for invoice in invoices:
            value = overrides.get(invoice["access_key"]) or overrides.get(invoice["invoice_number"])
            if value is None:
                missing.append(invoice["access_key"])
                continue
            if value <= 0:
                raise CteEmissionError(f"Valor de frete invalido para NF-e {invoice['access_key']}.")
            allocations.append(round(value, 2))
        if missing:
            raise CteEmissionError("Informe o valor conferido para todas as NF-e: " + ", ".join(missing))
        return allocations

    def _freight_overrides(self, raw: Any) -> dict[str, float]:
        text = str(raw or "").strip()
        if not text:
            return {}
        overrides = {}
        for line in text.splitlines():
            clean = line.strip()
            if not clean:
                continue
            if "=" in clean:
                key, value = clean.rsplit("=", 1)
            else:
                parts = [part.strip() for part in clean.split("|")]
                if len(parts) < 2:
                    raise CteEmissionError(f"Linha de valor CT-e invalida: {line}")
                key, value = parts[0], parts[-1]
            normalized_key = "".join(char for char in key if char.isdigit())
            if len(normalized_key) != 44:
                normalized_key = str(key or "").strip()
            amount = self._money(value)
            if not normalized_key or amount <= 0:
                raise CteEmissionError(f"Linha de valor CT-e invalida: {line}")
            overrides[normalized_key] = amount
        return overrides

    def _profile(self, profile_id: Any) -> dict[str, Any]:
        resolved_id = self._optional_int(profile_id)
        if not resolved_id:
            return {}
        return self.repository.find_by_id("erp_cte_profiles", resolved_id) or {}

    def _certificate_for_profile(self, certificate_id: Any = None) -> dict[str, Any]:
        resolved_id = self._optional_int(certificate_id)
        if resolved_id:
            certificate = self.repository.find_by_id("erp_fiscal_certificates", resolved_id)
            if certificate:
                return certificate
            raise CteEmissionError("Certificado fiscal informado nao foi encontrado na filial ativa.")
        rows = self.repository.list_records(
            "erp_fiscal_certificates",
            filters={"active": 1},
            limit=20,
        )
        if not rows:
            raise CteEmissionError("Instale um certificado A1 ativo antes de criar o perfil CT-e.")
        cte_environment = str(
            (self.config.get("sefaz_cte_distribution", {}) or {}).get("environment")
            or "homologacao"
        ).strip()
        for row in rows:
            if str(row.get("environment") or "").strip() == cte_environment:
                return row
        return rows[0]

    def _uf_from_certificate_settings(self) -> str:
        code = str(
            (self.config.get("sefaz_cte_distribution", {}) or {}).get("author_uf_code")
            or (self.config.get("sefaz_nfe_distribution", {}) or {}).get("author_uf_code")
            or "31"
        ).strip()
        return {"31": "MG"}.get(code, "MG")

    def _profile_payload(self, profile: dict[str, Any]) -> dict[str, Any]:
        payload = {}
        raw = str(profile.get("default_payload_json") or "").strip()
        if raw:
            try:
                loaded = json.loads(raw)
                if isinstance(loaded, dict):
                    payload.update(loaded)
            except json.JSONDecodeError:
                pass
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
            "globalized",
            "origin_municipality_code",
            "destination_municipality_code",
            "service_taker_id",
            "service_taker_role",
        ):
            if profile.get(key) not in (None, ""):
                payload[key] = profile.get(key)
        return payload

    def _resolve_service_taker_document(self, payload: dict[str, Any]) -> str:
        explicit = self._digits(payload.get("service_taker_document"))
        if explicit:
            return explicit
        service_taker_id = self._optional_int(payload.get("service_taker_id"))
        if service_taker_id:
            party = self.repository.find_by_id("erp_parties", service_taker_id)
            party_document = self._digits((party or {}).get("document"))
            if party_document:
                return party_document
        role = str(payload.get("service_taker_role") or "").strip().casefold()
        if role == "remetente":
            return self._digits(payload.get("sender_document"))
        if role == "destinatario":
            return self._digits(payload.get("recipient_document"))
        return ""

    def _normalize_profile(self, values: dict[str, Any]) -> dict[str, Any]:
        return {
            "name": str(values.get("name") or "").strip(),
            "profile_scope": str(values.get("profile_scope") or "branch").strip(),
            "user_id": str(values.get("user_id") or "").strip(),
            "invoice_reuse_policy": (
                str(values.get("invoice_reuse_policy") or "block_same_branch").strip()
                if str(values.get("invoice_reuse_policy") or "block_same_branch").strip()
                in {"block_same_branch", "allow_same_branch"}
                else "block_same_branch"
            ),
            "environment": str(values.get("environment") or "homologacao").strip(),
            "uf": str(values.get("uf") or "MG").strip().upper(),
            "issuer_cnpj": self._digits(values.get("issuer_cnpj")),
            "issuer_state_registration": self._digits(values.get("issuer_state_registration")),
            "series": str(values.get("series") or "1").strip(),
            "cfop": self._digits(values.get("cfop")),
            "cst": self._digits(values.get("cst")),
            "modal": str(values.get("modal") or "01").strip(),
            "service_type": str(values.get("service_type") or "0").strip(),
            "cte_type": str(values.get("cte_type") or "0").strip(),
            "globalized": str(values.get("globalized") or "0").strip(),
            "origin_municipality_code": self._digits(values.get("origin_municipality_code")),
            "destination_municipality_code": self._digits(values.get("destination_municipality_code")),
            "service_taker_id": self._optional_int(values.get("service_taker_id")),
            "service_taker_role": str(values.get("service_taker_role") or "remetente").strip(),
            "freight_components_json": str(values.get("freight_components_json") or "").strip(),
            "default_payload_json": str(values.get("default_payload_json") or "").strip(),
            "active": self._int_bool(values.get("active", 1)),
        }

    @staticmethod
    def _validate_profile(values: dict[str, Any]) -> None:
        if not values.get("name"):
            raise CteEmissionError("Informe o nome do perfil CT-e.")

    @staticmethod
    def _normalize_keys(access_keys: list[str] | str) -> list[str]:
        if isinstance(access_keys, str):
            raw_items = access_keys.replace(",", "\n").replace(";", "\n").splitlines()
        else:
            raw_items = access_keys
        keys = []
        for item in raw_items:
            key = "".join(char for char in str(item or "") if char.isdigit())
            if key and key not in keys:
                if len(key) != 44:
                    raise CteEmissionError(f"Chave NF-e invalida: {item}")
                keys.append(key)
        return keys

    @staticmethod
    def _draft_number(prefix: str) -> str:
        return f"{prefix}-{datetime.now().strftime('%Y%m%d%H%M%S%f')}"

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
    def _digits(value: Any) -> str:
        return "".join(char for char in str(value or "") if char.isdigit())

    @staticmethod
    def _int_bool(value: Any) -> int:
        if isinstance(value, bool):
            return 1 if value else 0
        return 1 if str(value or "").strip().casefold() in {"1", "true", "sim", "yes", "ativo"} else 0
