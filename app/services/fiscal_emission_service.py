from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.services.fiscal_official_xml_builder import (
    FiscalXmlBuilderError,
    build_official_operation_xml,
)
from app.services.fiscal_soap_client import FiscalSoapClient, FiscalSoapError
from app.services.fiscal_webservice_catalog import (
    FiscalEndpointError,
    resolve_fiscal_endpoint,
)
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.serialization import pkcs12
from lxml import etree
from signxml import XMLSigner, methods


class FiscalEmissionError(RuntimeError):
    pass


@dataclass(slots=True)
class FiscalCertificateInfo:
    subject: str
    issuer: str
    serial_number: str
    holder_document: str
    valid_from: str
    valid_until: str
    fingerprint_sha256: str


class FiscalEmissionService:
    """Fiscal homologation preparation: certificate, validation and signed XML draft."""

    DOCUMENT_MODELS = {
        "CT-e": "57",
        "CT-e OS": "67",
        "MDF-e": "58",
        "NF-e": "55",
        "NFC-e": "65",
        "CIOT": "CIOT",
        "SOT": "SOT",
        "NFS-e": "NFS-e",
    }

    REQUIRED_FIELDS = {
        "CT-e": (
            "issuer_cnpj",
            "issuer_state_registration",
            "uf",
            "municipality_code",
            "cfop",
            "service_taker_document",
            "sender_document",
            "recipient_document",
            "origin_municipality_code",
            "destination_municipality_code",
            "freight_value",
        ),
        "CT-e OS": (
            "issuer_cnpj",
            "issuer_state_registration",
            "uf",
            "municipality_code",
            "cfop",
            "service_taker_document",
            "freight_value",
        ),
        "MDF-e": (
            "issuer_cnpj",
            "issuer_state_registration",
            "uf",
            "origin_uf",
            "destination_uf",
            "vehicle_plate",
            "driver_document",
            "linked_documents",
        ),
        "NF-e": (
            "issuer_cnpj",
            "issuer_state_registration",
            "uf",
            "recipient_document",
            "operation_nature",
            "items",
            "total_amount",
        ),
        "NFC-e": (
            "issuer_cnpj",
            "issuer_state_registration",
            "uf",
            "operation_nature",
            "items",
            "payment_method",
            "total_amount",
        ),
        "CIOT": (
            "contractor_document",
            "carrier_document",
            "driver_document",
            "vehicle_plate",
            "freight_value",
            "payment_method",
        ),
        "SOT": (
            "issuer_cnpj",
            "operation_number",
            "service_taker_document",
            "origin_municipality_code",
            "destination_municipality_code",
            "freight_value",
        ),
        "NFS-e": (
            "provider_document",
            "service_taker_document",
            "municipality_code",
            "service_code",
            "service_value",
        ),
    }

    def __init__(
        self,
        repository,
        output_root: str | Path | None = None,
        config: dict[str, Any] | None = None,
        soap_client_factory=FiscalSoapClient,
    ):
        self.repository = repository
        self.output_root = Path(output_root or "outputs/fiscal/homologacao")
        self.config = config or {}
        self.soap_client_factory = soap_client_factory

    def inspect_certificate(self, certificate_path: str | Path, password: str) -> FiscalCertificateInfo:
        path = Path(certificate_path)
        if not path.is_file():
            raise FiscalEmissionError("Arquivo de certificado A1 nao encontrado.")
        if path.suffix.lower() not in {".pfx", ".p12"}:
            raise FiscalEmissionError("Use um certificado A1 em arquivo .pfx ou .p12.")
        try:
            _private_key, certificate, _chain = pkcs12.load_key_and_certificates(
                path.read_bytes(),
                password.encode("utf-8") if password else None,
            )
        except Exception as error:
            raise FiscalEmissionError("Nao foi possivel abrir o certificado A1.") from error
        if certificate is None or _private_key is None:
            raise FiscalEmissionError("O A1 precisa conter certificado e chave privada.")
        now = datetime.now(UTC)
        if certificate.not_valid_before_utc > now:
            raise FiscalEmissionError("O certificado ainda nao esta valido.")
        if certificate.not_valid_after_utc < now:
            raise FiscalEmissionError("O certificado esta vencido.")
        fingerprint = certificate.fingerprint(hashes.SHA256()).hex()
        subject = certificate.subject.rfc4514_string()
        return FiscalCertificateInfo(
            subject=subject,
            issuer=certificate.issuer.rfc4514_string(),
            serial_number=str(certificate.serial_number),
            holder_document=self._extract_document(subject),
            valid_from=certificate.not_valid_before_utc.isoformat(),
            valid_until=certificate.not_valid_after_utc.isoformat(),
            fingerprint_sha256=fingerprint,
        )

    def install_certificate(
        self,
        *,
        label: str,
        certificate_path: str | Path,
        password: str,
        password_env: str = "",
        environment: str = "homologacao",
    ) -> int:
        environment = self._environment(environment)
        if environment != "homologacao" and not self._production_enabled():
            raise FiscalEmissionError(
                "Instalacao fiscal de producao bloqueada ate a homologacao ser aprovada e a liberacao ser ativada."
            )
        info = self.inspect_certificate(certificate_path, password)
        if password_env:
            os.environ.setdefault(password_env, password)
        return self.repository.create(
            "erp_fiscal_certificates",
            {
                "label": str(label or "").strip() or "Certificado A1 homologacao",
                "certificate_path": str(Path(certificate_path).resolve()),
                "password_env": str(password_env or "").strip(),
                "subject": info.subject,
                "issuer": info.issuer,
                "serial_number": info.serial_number,
                "holder_document": info.holder_document,
                "valid_from": info.valid_from,
                "valid_until": info.valid_until,
                "environment": environment,
                "active": 1,
            },
        )

    def validate_document_payload(self, document_type: str, payload: dict[str, Any]) -> list[str]:
        normalized_type = self._document_type(document_type)
        data = payload or {}
        errors = []
        for field in self.REQUIRED_FIELDS[normalized_type]:
            value = data.get(field)
            if value in (None, "", [], {}):
                errors.append(f"{field}: obrigatorio para {normalized_type}.")

        for key in (
            "issuer_cnpj",
            "service_taker_document",
            "sender_document",
            "recipient_document",
            "provider_document",
            "contractor_document",
            "carrier_document",
            "driver_document",
        ):
            if key in data and data.get(key):
                digits = self._digits(data.get(key))
                if len(digits) not in (11, 14):
                    errors.append(f"{key}: informe CPF/CNPJ com 11 ou 14 digitos.")

        for key in ("uf", "origin_uf", "destination_uf"):
            if key in data and data.get(key) and len(str(data[key]).strip()) != 2:
                errors.append(f"{key}: UF deve ter 2 letras.")

        for key in ("items", "linked_documents"):
            if key in data and not isinstance(data.get(key), list):
                errors.append(f"{key}: deve ser uma lista.")
        return errors

    def prepare_homologation_document(
        self,
        fiscal_document_id: int,
        payload: dict[str, Any],
        *,
        certificate_password: str = "",
    ) -> dict[str, Any]:
        record = self.repository.find_by_id(
            "erp_transport_fiscal_documents",
            int(fiscal_document_id),
        )
        if not record:
            raise FiscalEmissionError("Documento fiscal nao encontrado.")
        document_type = self._document_type(record.get("document_type") or payload.get("document_type"))
        environment = self._environment(record.get("environment") or payload.get("environment"))
        if environment != "homologacao" and not self._production_enabled():
            raise FiscalEmissionError(
                "Emissao real em producao esta bloqueada ate a homologacao ser aprovada e a liberacao ser ativada."
            )
        validation_errors = self.validate_document_payload(document_type, payload)
        status = "Validado" if not validation_errors else "Inconsistente"
        self.repository.update_field(
            "erp_transport_fiscal_documents",
            int(fiscal_document_id),
            "payload_json",
            json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str),
        )
        self.repository.update_field(
            "erp_transport_fiscal_documents",
            int(fiscal_document_id),
            "validation_status",
            status,
        )
        self.repository.update_field(
            "erp_transport_fiscal_documents",
            int(fiscal_document_id),
            "validation_errors",
            "\n".join(validation_errors),
        )
        if validation_errors:
            return {"status": status, "errors": validation_errors}

        xml = self.build_draft_xml(document_type, record, payload)
        request_path = self._write_xml(
            document_type,
            record.get("document_number"),
            "request",
            xml,
        )
        signed_path = ""
        if certificate_password:
            signed_xml = self.sign_draft_xml(
                xml,
                certificate_password=certificate_password,
                environment=environment,
            )
            signed_path = self._write_xml(
                document_type,
                record.get("document_number"),
                "signed",
                signed_xml,
            )
            self.repository.update_field(
                "erp_transport_fiscal_documents",
                int(fiscal_document_id),
                "signed_xml_path",
                signed_path,
            )

        attempt_id = self.repository.create(
            "erp_fiscal_emission_attempts",
            {
                "fiscal_document_id": fiscal_document_id,
                "document_type": document_type,
                "environment": environment,
                "status": "Preparado",
                "request_xml_path": request_path,
                "signed_xml_path": signed_path,
                "response_payload": "",
                "protocol": "",
                "access_key": "",
                "rejection_code": "",
                "rejection_message": "",
            },
        )
        return {
            "status": "Preparado",
            "errors": [],
            "attempt_id": attempt_id,
            "request_xml_path": request_path,
            "signed_xml_path": signed_path,
        }

    def call_official_webservice(
        self,
        fiscal_document_id: int,
        operation: str,
        *,
        uf: str,
        certificate_password: str,
        provider: str = "",
        xml_path: str = "",
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        record = self.repository.find_by_id(
            "erp_transport_fiscal_documents",
            int(fiscal_document_id),
        )
        if not record:
            raise FiscalEmissionError("Documento fiscal nao encontrado.")
        environment = self._environment(record.get("environment"))
        allow_production = self._production_enabled()
        if environment != "homologacao" and not allow_production:
            raise FiscalEmissionError(
                "Webservice fiscal em producao esta bloqueado ate a homologacao ser aprovada e a liberacao ser ativada."
            )
        document_type = self._document_type(record.get("document_type"))
        try:
            endpoint = resolve_fiscal_endpoint(
                document_type=document_type,
                operation=operation,
                uf=uf,
                environment=environment,
                provider=provider,
                overrides=self._endpoint_overrides(),
            )
        except FiscalEndpointError as error:
            self._record_attempt_error(record, operation, str(error))
            raise FiscalEmissionError(str(error)) from error

        source_xml_path = (
            str(xml_path or "").strip()
            or str(record.get("signed_xml_path") or "").strip()
            or str(record.get("xml_path") or "").strip()
        )
        if source_xml_path:
            xml = Path(source_xml_path).read_bytes()
        else:
            xml_payload = self._operation_payload(record, payload or {}, uf)
            try:
                xml_text = build_official_operation_xml(
                    document_type=document_type,
                    operation=operation,
                    payload=xml_payload,
                )
            except FiscalXmlBuilderError as error:
                raise FiscalEmissionError(str(error)) from error
            source_xml_path = self._write_xml(
                document_type,
                record.get("document_number"),
                f"official_{operation}",
                xml_text,
            )
            xml = xml_text.encode("utf-8")
        cert = self._active_certificate(environment)
        attempt_id = self.repository.create(
            "erp_fiscal_emission_attempts",
            {
                "fiscal_document_id": fiscal_document_id,
                "document_type": document_type,
                "environment": environment,
                "status": f"Enviando:{operation}",
                "request_xml_path": source_xml_path,
                "signed_xml_path": source_xml_path,
                "response_payload": "",
                "protocol": "",
                "access_key": "",
                "rejection_code": "",
                "rejection_message": "",
            },
        )
        try:
            client = self.soap_client_factory(
                certificate_path=cert["certificate_path"],
                certificate_password=certificate_password,
                timeout=float(self._fiscal_settings().get("timeout") or 60),
                allow_production=allow_production,
            )
            response = client.call(endpoint, xml)
        except (FiscalSoapError, Exception) as error:
            self.repository.update_field(
                "erp_fiscal_emission_attempts",
                attempt_id,
                "status",
                "Erro",
            )
            self.repository.update_field(
                "erp_fiscal_emission_attempts",
                attempt_id,
                "rejection_message",
                str(error),
            )
            raise FiscalEmissionError(str(error)) from error

        response_path = self._write_xml(
            document_type,
            record.get("document_number"),
            f"response_{operation}",
            response.content.decode("utf-8", errors="replace"),
        )
        self.repository.update_field(
            "erp_fiscal_emission_attempts",
            attempt_id,
            "status",
            "Retornado",
        )
        self.repository.update_field(
            "erp_fiscal_emission_attempts",
            attempt_id,
            "response_payload",
            response_path,
        )
        self.repository.update_field(
            "erp_fiscal_emission_attempts",
            attempt_id,
            "protocol",
            response.protocol,
        )
        self.repository.update_field(
            "erp_fiscal_emission_attempts",
            attempt_id,
            "access_key",
            response.access_key,
        )
        if response.protocol:
            self.repository.update_field(
                "erp_transport_fiscal_documents",
                int(fiscal_document_id),
                "protocol",
                response.protocol,
            )
        if response.access_key:
            self.repository.update_field(
                "erp_transport_fiscal_documents",
                int(fiscal_document_id),
                "access_key",
                response.access_key,
            )
        return {
            "attempt_id": attempt_id,
            "endpoint": endpoint.url,
            "provider": endpoint.provider,
            "status_code": response.status_code,
            "cstat": response.cstat,
            "reason": response.reason,
            "protocol": response.protocol,
            "access_key": response.access_key,
            "response_path": response_path,
        }

    def build_official_operation_xml(
        self,
        fiscal_document_id: int,
        operation: str,
        *,
        uf: str,
        payload: dict[str, Any] | None = None,
    ) -> str:
        record = self.repository.find_by_id(
            "erp_transport_fiscal_documents",
            int(fiscal_document_id),
        )
        if not record:
            raise FiscalEmissionError("Documento fiscal nao encontrado.")
        return build_official_operation_xml(
            document_type=self._document_type(record.get("document_type")),
            operation=operation,
            payload=self._operation_payload(record, payload or {}, uf),
        )

    def build_draft_xml(
        self,
        document_type: str,
        record: dict[str, Any],
        payload: dict[str, Any],
    ) -> str:
        root = etree.Element(
            "ExpedireFiscalHomologacao",
            versao="0.1",
            tipo=self._document_type(document_type),
            modelo=self.DOCUMENT_MODELS[self._document_type(document_type)],
            ambiente="homologacao",
        )
        info = etree.SubElement(root, "infDocumento", Id=self._draft_id(document_type, record))
        etree.SubElement(info, "numero").text = str(record.get("document_number") or "")
        etree.SubElement(info, "serie").text = str(record.get("series") or payload.get("series") or "")
        etree.SubElement(info, "emitenteCnpj").text = self._digits(
            payload.get("issuer_cnpj") or record.get("issuer_cnpj") or ""
        )
        data_node = etree.SubElement(info, "payload")
        for key in sorted(payload):
            value = payload[key]
            item = etree.SubElement(data_node, self._xml_name(key))
            if isinstance(value, (dict, list)):
                item.text = json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
            else:
                item.text = "" if value is None else str(value)
        return etree.tostring(
            root,
            encoding="utf-8",
            xml_declaration=True,
            pretty_print=True,
        ).decode("utf-8")

    def sign_draft_xml(
        self,
        xml: str,
        *,
        certificate_password: str,
        environment: str = "homologacao",
    ) -> str:
        cert = self._active_certificate(environment)
        info = self.inspect_certificate(cert["certificate_path"], certificate_password)
        _ = info
        private_key, certificate, chain = pkcs12.load_key_and_certificates(
            Path(cert["certificate_path"]).read_bytes(),
            certificate_password.encode("utf-8") if certificate_password else None,
        )
        cert_data = certificate.public_bytes(serialization.Encoding.PEM)
        for item in chain or ():
            cert_data += item.public_bytes(serialization.Encoding.PEM)
        key_data = private_key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
        root = etree.fromstring(xml.encode("utf-8"))
        inf = root.find("infDocumento")
        if inf is None or not inf.get("Id"):
            raise FiscalEmissionError("XML fiscal sem infDocumento/Id para assinatura.")
        signed = XMLSigner(
            method=methods.enveloped,
            signature_algorithm="rsa-sha256",
            digest_algorithm="sha256",
            c14n_algorithm="http://www.w3.org/2001/10/xml-exc-c14n#",
        ).sign(root, key=key_data, cert=cert_data, reference_uri=f"#{inf.get('Id')}")
        return etree.tostring(
            signed,
            encoding="utf-8",
            xml_declaration=True,
            pretty_print=True,
        ).decode("utf-8")

    def _active_certificate(self, environment: str = "homologacao") -> dict[str, Any]:
        environment = self._environment(environment)
        rows = self.repository.list_records(
            "erp_fiscal_certificates",
            filters={"environment": environment, "active": 1},
            limit=1,
        )
        if not rows:
            raise FiscalEmissionError(f"Instale um certificado A1 de {environment}.")
        return rows[0]

    def _record_attempt_error(self, record: dict[str, Any], operation: str, message: str) -> None:
        self.repository.create(
            "erp_fiscal_emission_attempts",
            {
                "fiscal_document_id": record.get("id"),
                "document_type": record.get("document_type") or "",
                "environment": self._environment(record.get("environment")),
                "status": f"Erro:{operation}",
                "request_xml_path": "",
                "signed_xml_path": "",
                "response_payload": "",
                "protocol": "",
                "access_key": "",
                "rejection_code": "",
                "rejection_message": message,
            },
        )

    def _operation_payload(
        self,
        record: dict[str, Any],
        payload: dict[str, Any],
        uf: str,
    ) -> dict[str, Any]:
        merged = {}
        raw_payload = str(record.get("payload_json") or "").strip()
        if raw_payload:
            try:
                loaded = json.loads(raw_payload)
                if isinstance(loaded, dict):
                    merged.update(loaded)
            except json.JSONDecodeError:
                pass
        merged.update(payload or {})
        merged.setdefault("environment", record.get("environment") or "homologacao")
        merged.setdefault("access_key", record.get("access_key") or "")
        merged.setdefault("protocol", record.get("protocol") or "")
        merged.setdefault("issuer_cnpj", record.get("issuer_cnpj") or "")
        merged.setdefault("series", record.get("series") or "")
        merged.setdefault("model", record.get("model") or "")
        merged.setdefault("cuf", self._uf_code(uf))
        return merged

    def _fiscal_settings(self) -> dict[str, Any]:
        settings = self.config.get("fiscal_webservices", {}) if isinstance(self.config, dict) else {}
        return settings if isinstance(settings, dict) else {}

    def _endpoint_overrides(self) -> dict[str, Any]:
        overrides = self._fiscal_settings().get("endpoint_overrides", {})
        return overrides if isinstance(overrides, dict) else {}

    def _production_enabled(self) -> bool:
        return self._bool(self._fiscal_settings().get("allow_production"))

    @staticmethod
    def _bool(value: Any) -> bool:
        if isinstance(value, bool):
            return value
        return str(value or "").strip().casefold() in {"1", "true", "sim", "yes", "ativo"}

    @staticmethod
    def _uf_code(uf: str) -> str:
        codes = {
            "AC": "12",
            "AL": "27",
            "AP": "16",
            "AM": "13",
            "BA": "29",
            "CE": "23",
            "DF": "53",
            "ES": "32",
            "GO": "52",
            "MA": "21",
            "MT": "51",
            "MS": "50",
            "MG": "31",
            "PA": "15",
            "PB": "25",
            "PR": "41",
            "PE": "26",
            "PI": "22",
            "RJ": "33",
            "RN": "24",
            "RS": "43",
            "RO": "11",
            "RR": "14",
            "SC": "42",
            "SP": "35",
            "SE": "28",
            "TO": "17",
        }
        text = str(uf or "").strip().upper()
        return codes.get(text, "".join(char for char in text if char.isdigit()))

    def _write_xml(self, document_type: str, number: Any, suffix: str, xml: str) -> str:
        folder = self.output_root / self._safe_name(document_type)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{self._safe_name(number or 'documento')}_{suffix}.xml"
        path.write_text(xml, encoding="utf-8")
        return str(path)

    @classmethod
    def _document_type(cls, value: Any) -> str:
        text = str(value or "").strip()
        aliases = {
            "CTE": "CT-e",
            "CT-e": "CT-e",
            "CTEOS": "CT-e OS",
            "CT-e OS": "CT-e OS",
            "MDFE": "MDF-e",
            "MDF-e": "MDF-e",
            "NFE": "NF-e",
            "NF-e": "NF-e",
            "NFCE": "NFC-e",
            "NFC-e": "NFC-e",
            "CIOT": "CIOT",
            "SOT": "SOT",
            "NFSE": "NFS-e",
            "NFS-e": "NFS-e",
        }
        normalized = aliases.get(text.upper()) or aliases.get(text)
        if normalized not in cls.DOCUMENT_MODELS:
            raise FiscalEmissionError(f"Tipo fiscal nao suportado: {value}")
        return normalized

    @staticmethod
    def _environment(value: Any) -> str:
        text = str(value or "homologacao").strip().lower()
        if text in {"homologacao", "homolog", "producao_restrita", "2"}:
            return "homologacao"
        if text in {"producao", "prod", "1"}:
            return "producao"
        return "homologacao"

    @staticmethod
    def _extract_document(subject: str) -> str:
        matches = re.findall(r"(?<!\d)(\d{14}|\d{11})(?!\d)", str(subject or ""))
        return matches[0] if matches else ""

    @staticmethod
    def _digits(value: Any) -> str:
        return "".join(char for char in str(value or "") if char.isdigit())

    @staticmethod
    def _xml_name(value: Any) -> str:
        text = re.sub(r"[^A-Za-z0-9_]", "_", str(value or "campo"))
        if not text or text[0].isdigit():
            text = f"campo_{text}"
        return text

    @classmethod
    def _safe_name(cls, value: Any) -> str:
        text = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(value or "documento")).strip("_")
        return text or "documento"

    @classmethod
    def _draft_id(cls, document_type: str, record: dict[str, Any]) -> str:
        raw = f"{document_type}-{record.get('id')}-{record.get('document_number')}"
        return "EXP" + re.sub(r"[^A-Za-z0-9]", "", raw)
