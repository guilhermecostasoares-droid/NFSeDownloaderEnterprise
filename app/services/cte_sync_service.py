from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

from app.services.fiscal_soap_client import FiscalSoapClient
from app.services.fiscal_webservice_catalog import resolve_fiscal_endpoint
from app.services.sefaz_cte_distribution_service import SefazCteDistributionService


class CteSyncError(RuntimeError):
    pass


class CteSyncService:
    """Sincroniza CT-e ja emitidos por XML, consulta por chave e distribuicao DF-e."""

    def __init__(
        self,
        repository,
        config: dict[str, Any] | None = None,
        *,
        distribution_factory=SefazCteDistributionService,
        soap_client_factory=FiscalSoapClient,
    ):
        self.repository = repository
        self.config = config or {}
        self.distribution_factory = distribution_factory
        self.soap_client_factory = soap_client_factory

    def sync_issued_ctes(
        self,
        options: dict[str, Any],
        *,
        certificate_password: str = "",
    ) -> dict[str, Any]:
        filters = self._filters(options)
        imported = []
        errors = []

        for xml_path in self._xml_paths(filters["xml_folder"], filters["xml_scan_limit"]):
            try:
                imported.append(self._upsert_xml(xml_path.read_bytes(), filters, source_path=str(xml_path)))
            except Exception as error:
                errors.append(f"{xml_path}: {error}")

        if filters["distribution_enabled"]:
            try:
                imported.extend(self._sync_distribution(filters, certificate_password))
            except Exception as error:
                errors.append(f"Distribuicao DF-e: {error}")

        for access_key in filters["access_keys"]:
            try:
                imported.append(self._sync_key(access_key, filters, certificate_password))
            except Exception as error:
                errors.append(f"{access_key}: {error}")

        imported = [item for item in imported if item]
        state_id = self._update_state(filters, imported, errors)
        sync_settings = self._sync_settings()
        return {
            "state_id": state_id,
            "imported_count": len(imported),
            "documents": imported,
            "errors": errors,
        }

    def _sync_distribution(self, filters: dict[str, Any], certificate_password: str) -> list[dict[str, Any]]:
        state = self._state(filters)
        service = self.distribution_factory(self.config, certificate_password)
        max_batches = int(filters["max_batches"] or 1)
        last_nsu = str((state or {}).get("last_nsu") or filters.get("last_nsu") or "0")
        imported = []
        for _index in range(max(1, max_batches)):
            batch = service.fetch_by_last_nsu(
                issuer_cnpj=filters["issuer_cnpj"],
                last_nsu=last_nsu,
                environment=filters["environment"],
                uf_code=filters["uf_code"],
            )
            for document in batch.documents:
                imported.append(self._upsert_xml(document.content, filters, nsu=document.nsu))
            last_nsu = str(batch.last_nsu or last_nsu or "0")
            filters["last_nsu"] = last_nsu
            filters["max_nsu"] = str(batch.max_nsu or "")
            if not batch.documents or (batch.max_nsu and batch.last_nsu == batch.max_nsu):
                break
        return imported

    def _sync_key(self, access_key: str, filters: dict[str, Any], certificate_password: str) -> dict[str, Any]:
        existing = self._find_document(access_key=access_key)
        if existing:
            document_id = int(existing["id"])
        else:
            document_id = self._create_placeholder(access_key, filters)
        if filters["query_enabled"]:
            self._query_key(document_id, access_key, filters, certificate_password)
        return self.repository.find_by_id("erp_transport_fiscal_documents", document_id) or {"id": document_id}

    def _query_key(
        self,
        document_id: int,
        access_key: str,
        filters: dict[str, Any],
        certificate_password: str,
    ) -> None:
        if not certificate_password:
            raise CteSyncError("Informe a senha do certificado para consultar chaves na SEFAZ.")
        certificate_path = self._certificate_path(filters["environment"])
        if not certificate_path:
            raise CteSyncError("Configure um certificado A1 para consultar CT-e.")
        endpoint = resolve_fiscal_endpoint(
            document_type="CT-e",
            operation="query",
            uf=filters["uf"],
            environment=filters["environment"],
            provider=filters["provider"],
            overrides=self._endpoint_overrides(),
        )
        xml = self._query_xml(access_key, filters["environment"])
        response = self.soap_client_factory(
            certificate_path=certificate_path,
            certificate_password=certificate_password,
            timeout=float(self._fiscal_settings().get("timeout") or 60),
            allow_production=self._bool(self._fiscal_settings().get("allow_production")),
        ).call(endpoint, xml)
        self.repository.create(
            "erp_fiscal_emission_attempts",
            {
                "fiscal_document_id": document_id,
                "document_type": "CT-e",
                "environment": filters["environment"],
                "status": "Consulta",
                "request_xml_path": "",
                "signed_xml_path": "",
                "response_payload": response.content.decode("utf-8", errors="replace"),
                "protocol": response.protocol,
                "access_key": response.access_key or access_key,
                "rejection_code": response.cstat,
                "rejection_message": response.reason,
            },
        )
        if response.protocol:
            self.repository.update_field("erp_transport_fiscal_documents", document_id, "protocol", response.protocol)
        if response.cstat in {"100", "101", "110", "135"}:
            self.repository.update_field("erp_transport_fiscal_documents", document_id, "status", "Emitido")
            self.repository.update_field("erp_transport_fiscal_documents", document_id, "validation_status", "Consultado")
        if response.reason:
            self.repository.update_field("erp_transport_fiscal_documents", document_id, "rejection_message", response.reason)

    def _upsert_xml(
        self,
        content: bytes,
        filters: dict[str, Any],
        *,
        source_path: str = "",
        nsu: str = "",
    ) -> dict[str, Any] | None:
        parsed = self._parse_cte_xml(content)
        if not parsed:
            return None
        if not self._matches_filters(parsed, filters):
            return None
        xml_path = source_path or self._write_xml(parsed["access_key"], content)
        payload = {**parsed, "xml_source": xml_path, "nsu": nsu}
        existing = self._find_document(access_key=parsed["access_key"])
        values = {
            "document_number": parsed["document_number"],
            "document_type": "CT-e",
            "status": parsed["status"],
            "environment": filters["environment"],
            "model": "57",
            "series": parsed["series"],
            "issuer_cnpj": parsed["issuer_cnpj"],
            "customer_id": None,
            "carrier_id": None,
            "vehicle_id": None,
            "driver_id": None,
            "source_type": "cte_sync",
            "source_id": nsu,
            "xml_path": xml_path,
            "pdf_path": "",
            "issue_date": parsed["issue_date"],
            "total_amount": parsed["total_amount"],
            "access_key": parsed["access_key"],
            "protocol": parsed["protocol"],
            "rejection_code": parsed["cstat"],
            "rejection_message": parsed["reason"],
            "payload_json": json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str),
            "validation_status": "Sincronizado",
            "validation_errors": "",
            "signed_xml_path": "",
            "notes": "Sincronizado de CT-e emitido.",
        }
        if existing:
            self.repository.update("erp_transport_fiscal_documents", int(existing["id"]), values)
            return self.repository.find_by_id("erp_transport_fiscal_documents", int(existing["id"]))
        existing_by_number = self._find_document(
            document_number=parsed["document_number"],
            series=parsed["series"],
            environment=filters["environment"],
        )
        if existing_by_number:
            self.repository.update("erp_transport_fiscal_documents", int(existing_by_number["id"]), values)
            return self.repository.find_by_id("erp_transport_fiscal_documents", int(existing_by_number["id"]))
        document_id = self.repository.create("erp_transport_fiscal_documents", values)
        return self.repository.find_by_id("erp_transport_fiscal_documents", document_id)

    def _create_placeholder(self, access_key: str, filters: dict[str, Any]) -> int:
        number = str(int(access_key[25:34])) if len(access_key) == 44 else access_key[-9:]
        series = str(int(access_key[22:25])) if len(access_key) == 44 else filters["series"]
        return self.repository.create(
            "erp_transport_fiscal_documents",
            {
                "document_number": number,
                "document_type": "CT-e",
                "status": "Pendente consulta",
                "environment": filters["environment"],
                "model": "57",
                "series": series,
                "issuer_cnpj": filters["issuer_cnpj"],
                "customer_id": None,
                "carrier_id": None,
                "vehicle_id": None,
                "driver_id": None,
                "source_type": "cte_query",
                "source_id": "",
                "xml_path": "",
                "pdf_path": "",
                "issue_date": "",
                "total_amount": 0,
                "access_key": access_key,
                "protocol": "",
                "rejection_code": "",
                "rejection_message": "",
                "payload_json": json.dumps({"access_key": access_key}, ensure_ascii=False),
                "validation_status": "Pendente",
                "validation_errors": "",
                "signed_xml_path": "",
                "notes": "Criado para consulta de CT-e emitido.",
            },
        )

    def _update_state(
        self,
        filters: dict[str, Any],
        imported: list[dict[str, Any]],
        errors: list[str],
    ) -> int:
        now = datetime.now().isoformat(timespec="seconds")
        values = {
            "issuer_cnpj": filters["issuer_cnpj"],
            "environment": filters["environment"],
            "series": filters["series"],
            "last_nsu": str(filters.get("last_nsu") or "0"),
            "max_nsu": str(filters.get("max_nsu") or ""),
            "last_sync_at": now,
            "status": "Concluido com pendencias" if errors else "Concluido",
            "message": "\n".join(errors) if errors else f"{len(imported)} CT-e sincronizado(s).",
        }
        existing = self._state(filters)
        if existing:
            self.repository.update("erp_cte_sync_states", int(existing["id"]), values)
            return int(existing["id"])
        return self.repository.create("erp_cte_sync_states", values)

    def _state(self, filters: dict[str, Any]) -> dict[str, Any] | None:
        rows = self.repository.query(
            """
            SELECT *
            FROM erp_cte_sync_states
            WHERE company_id = ?
              AND branch_id = ?
              AND issuer_cnpj = ?
              AND environment = ?
              AND series = ?
            LIMIT 1
            """,
            (*self.repository.scope_values(), filters["issuer_cnpj"], filters["environment"], filters["series"]),
        )
        return dict(rows[0]) if rows else None

    def _find_document(
        self,
        *,
        access_key: str = "",
        document_number: str = "",
        series: str = "",
        environment: str = "",
    ) -> dict[str, Any] | None:
        if access_key:
            return self.repository.find_by_field("erp_transport_fiscal_documents", "access_key", access_key)
        rows = self.repository.query(
            """
            SELECT *
            FROM erp_transport_fiscal_documents
            WHERE company_id = ?
              AND branch_id = ?
              AND document_type = 'CT-e'
              AND document_number = ?
              AND series = ?
              AND environment = ?
            LIMIT 1
            """,
            (*self.repository.scope_values(), document_number, series, environment),
        )
        return dict(rows[0]) if rows else None

    def _filters(self, options: dict[str, Any]) -> dict[str, Any]:
        issuer_cnpj = self._digits(options.get("issuer_cnpj"))
        if len(issuer_cnpj) != 14:
            raise CteSyncError("Informe o CNPJ da filial com 14 digitos.")
        environment = "producao" if str(options.get("environment") or "").casefold() in {"producao", "prod", "1"} else "homologacao"
        sync_settings = self._sync_settings()
        return {
            "issuer_cnpj": issuer_cnpj,
            "environment": environment,
            "series": str(options.get("series") or "").strip(),
            "date_from": str(options.get("date_from") or "").strip(),
            "date_to": str(options.get("date_to") or "").strip(),
            "xml_folder": str(options.get("xml_folder") or "").strip(),
            "xml_scan_limit": self._positive_int(
                options.get("xml_scan_limit") or sync_settings.get("xml_scan_limit"),
                default=2000,
            ),
            "access_keys": self._keys(options.get("access_keys") or ""),
            "distribution_enabled": self._bool(options.get("distribution_enabled")),
            "query_enabled": self._bool(options.get("query_enabled", True)),
            "max_batches": int(float(str(options.get("max_batches") or "1"))),
            "last_nsu": str(options.get("last_nsu") or "").strip(),
            "max_nsu": "",
            "uf": str(options.get("uf") or "MG").strip().upper(),
            "uf_code": self._uf_code(options.get("uf") or "MG"),
            "provider": str(options.get("provider") or "").strip().upper(),
        }

    def _matches_filters(self, parsed: dict[str, Any], filters: dict[str, Any]) -> bool:
        if parsed["issuer_cnpj"] != filters["issuer_cnpj"]:
            return False
        if filters["series"] and parsed["series"] != filters["series"]:
            return False
        issue_date = str(parsed.get("issue_date") or "")[:10]
        if filters["date_from"] and issue_date and issue_date < filters["date_from"]:
            return False
        if filters["date_to"] and issue_date and issue_date > filters["date_to"]:
            return False
        return True

    def _xml_paths(self, xml_folder: str, limit: int) -> list[Path]:
        if not xml_folder:
            return []
        root = Path(xml_folder)
        if not root.exists():
            raise CteSyncError("Pasta de XML nao encontrada.")
        paths = []
        for path in root.rglob("*.xml"):
            if not path.is_file():
                continue
            paths.append(path)
            if len(paths) > limit:
                raise CteSyncError(
                    f"Pasta XML excede o limite de {limit} arquivo(s). "
                    "Use filtros mais restritos ou aumente o limite da sincronizacao."
                )
        return sorted(paths)

    def _write_xml(self, access_key: str, content: bytes) -> str:
        root = Path(self.config.get("cte_sync_xml_folder") or "outputs/fiscal/cte_sync")
        root.mkdir(parents=True, exist_ok=True)
        path = root / f"{access_key}.xml"
        path.write_bytes(content)
        return str(path)

    @classmethod
    def _parse_cte_xml(cls, content: bytes) -> dict[str, Any] | None:
        try:
            root = ET.fromstring(content)
        except ET.ParseError as error:
            raise CteSyncError(f"XML CT-e invalido: {error}") from error
        inf = _first(root, "infCte")
        if inf is None:
            return None
        ide = _first(inf, "ide")
        emit = _first(inf, "emit")
        vprest = _first(inf, "vPrest")
        prot = _first(root, "infProt")
        access_key = str(inf.attrib.get("Id") or "").removeprefix("CTe")
        if not access_key:
            access_key = _text(prot, "chCTe")
        return {
            "access_key": access_key,
            "document_number": _text(ide, "nCT"),
            "series": _text(ide, "serie"),
            "issue_date": _text(ide, "dhEmi") or _text(ide, "dEmi"),
            "issuer_cnpj": cls._digits(_text(emit, "CNPJ") or _text(emit, "CPF")),
            "issuer_name": _text(emit, "xNome"),
            "total_amount": cls._money(_text(vprest, "vTPrest")),
            "protocol": _text(prot, "nProt"),
            "cstat": _text(prot, "cStat"),
            "reason": _text(prot, "xMotivo"),
            "status": "Emitido" if _text(prot, "nProt") else "Importado",
        }

    @staticmethod
    def _query_xml(access_key: str, environment: str) -> str:
        tp_amb = "1" if environment == "producao" else "2"
        return (
            f'<consSitCTe xmlns="http://www.portalfiscal.inf.br/cte" versao="4.00">'
            f"<tpAmb>{tp_amb}</tpAmb><xServ>CONSULTAR</xServ><chCTe>{access_key}</chCTe>"
            "</consSitCTe>"
        )

    def _certificate_path(self, environment: str) -> str:
        rows = self.repository.list_records(
            "erp_fiscal_certificates",
            filters={"environment": environment, "active": 1},
            limit=1,
        )
        if rows:
            return str(rows[0].get("certificate_path") or "")
        return str(self.config.get("certificate_path") or "")

    def _fiscal_settings(self) -> dict[str, Any]:
        settings = self.config.get("fiscal_webservices", {}) if isinstance(self.config, dict) else {}
        return settings if isinstance(settings, dict) else {}

    def _endpoint_overrides(self) -> dict[str, Any]:
        overrides = self._fiscal_settings().get("endpoint_overrides", {})
        return overrides if isinstance(overrides, dict) else {}

    def _sync_settings(self) -> dict[str, Any]:
        settings = self.config.get("cte_sync", {}) if isinstance(self.config, dict) else {}
        return settings if isinstance(settings, dict) else {}

    @classmethod
    def _keys(cls, raw: Any) -> list[str]:
        keys = []
        for item in str(raw or "").replace(",", "\n").replace(";", "\n").splitlines():
            key = cls._digits(item)
            if key and key not in keys:
                if len(key) != 44:
                    raise CteSyncError(f"Chave CT-e invalida: {item}")
                keys.append(key)
        return keys

    @staticmethod
    def _bool(value: Any) -> bool:
        if isinstance(value, bool):
            return value
        return str(value or "").strip().casefold() in {"1", "true", "sim", "yes", "ativo"}

    @staticmethod
    def _positive_int(value: Any, *, default: int) -> int:
        try:
            parsed = int(float(str(value or default)))
        except (TypeError, ValueError):
            return default
        return parsed if parsed > 0 else default

    @staticmethod
    def _digits(value: Any) -> str:
        return "".join(char for char in str(value or "") if char.isdigit())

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
    def _uf_code(uf: Any) -> str:
        codes = {"MG": "31", "SP": "35", "RJ": "33", "ES": "32", "BA": "29"}
        text = str(uf or "").strip().upper()
        return codes.get(text, re.sub(r"\D+", "", text) or "31")


def _local_name(tag: str) -> str:
    return str(tag).rsplit("}", 1)[-1]


def _first(parent, name: str):
    if parent is None:
        return None
    return next((item for item in parent.iter() if _local_name(item.tag) == name), None)


def _text(parent, name: str) -> str:
    item = _first(parent, name)
    return str(item.text or "").strip() if item is not None else ""
