from __future__ import annotations

import base64
import gzip
import os
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from xml.etree import ElementTree as ET

import requests
from app.automation.nfse.adn_api_service import PfxCertificate
from app.services.secure_local_secret_store import secret_from_config

CTE_NAMESPACE = "http://www.portalfiscal.inf.br/cte"
SOAP_NAMESPACE = "http://www.w3.org/2003/05/soap-envelope"
WSDL_NAMESPACE = "http://www.portalfiscal.inf.br/cte/wsdl/CTeDistribuicaoDFe"
PRODUCTION_URL = "https://www1.cte.fazenda.gov.br/CTeDistribuicaoDFe/CTeDistribuicaoDFe.asmx"
HOMOLOGATION_URL = "https://hom1.cte.fazenda.gov.br/CTeDistribuicaoDFe/CTeDistribuicaoDFe.asmx"


class SefazCteDistributionError(RuntimeError):
    pass


@dataclass(slots=True)
class SefazCteDistributedDocument:
    content: bytes
    schema: str
    nsu: str


@dataclass(slots=True)
class SefazCteDistributionBatch:
    documents: list[SefazCteDistributedDocument]
    last_nsu: str
    max_nsu: str
    cstat: str
    reason: str


class SefazCteDistributionService:
    """Cliente SOAP do CTeDistribuicaoDFe por ultimo NSU."""

    def __init__(
        self,
        config: dict[str, Any],
        certificate_password: str = "",
        *,
        session: requests.Session | None = None,
        certificate_factory: Callable[..., Any] = PfxCertificate,
    ):
        self.config = config or {}
        self.settings = self._settings(config)
        self.certificate_password = certificate_password or self._environment_password()
        self.session = session or requests.Session()
        self._owns_session = session is None
        self.certificate_factory = certificate_factory

    def fetch_by_last_nsu(
        self,
        *,
        issuer_cnpj: str,
        last_nsu: str = "0",
        environment: str = "homologacao",
        uf_code: str = "31",
    ) -> SefazCteDistributionBatch:
        cnpj = _digits(issuer_cnpj)
        if len(cnpj) != 14:
            raise SefazCteDistributionError("Informe o CNPJ da filial com 14 digitos.")
        certificate_path = str(
            self.settings.get("certificate_path")
            or self.config.get("certificate_path", "")
            or ""
        ).strip()
        if not certificate_path:
            raise SefazCteDistributionError("Configure o certificado digital A1.")
        if not self.certificate_password:
            raise SefazCteDistributionError("Informe a senha do certificado digital A1.")
        try:
            with self.certificate_factory(certificate_path, self.certificate_password) as certificate:
                response = self._post(
                    self._soap_envelope(
                        issuer_cnpj=cnpj,
                        last_nsu=last_nsu,
                        environment=environment,
                        uf_code=uf_code,
                    ),
                    certificate.cert_files,
                    environment=environment,
                )
        except SefazCteDistributionError:
            raise
        except Exception as error:
            raise SefazCteDistributionError(str(error)) from error
        finally:
            self.certificate_password = ""
            if self._owns_session:
                self.session.close()
        return self._parse_response(response.content)

    def _post(self, payload: bytes, cert_files, *, environment: str) -> requests.Response:
        endpoint = str(self.settings.get("endpoint") or "").strip()
        if not endpoint:
            endpoint = HOMOLOGATION_URL if _environment(environment) == "homologacao" else PRODUCTION_URL
        timeout = float(self.settings.get("timeout") or 45)
        try:
            response = self.session.post(
                endpoint,
                data=payload,
                cert=cert_files,
                timeout=timeout,
                headers={
                    "Content-Type": (
                        f'application/soap+xml; charset=utf-8; action="{WSDL_NAMESPACE}/'
                        'cteDistDFeInteresse"'
                    ),
                    "Accept": "application/soap+xml, application/xml, text/xml",
                    "User-Agent": "ExpedireEnterprise/1.0",
                },
            )
        except requests.RequestException as error:
            raise SefazCteDistributionError(f"Falha de comunicacao com a SEFAZ: {error}") from error
        if response.status_code in {401, 403}:
            raise SefazCteDistributionError("A SEFAZ recusou o certificado digital ou o acesso.")
        if not response.ok:
            raise SefazCteDistributionError(f"SEFAZ retornou HTTP {response.status_code}: {response.text[:300]}")
        return response

    def _soap_envelope(
        self,
        *,
        issuer_cnpj: str,
        last_nsu: str,
        environment: str,
        uf_code: str,
    ) -> bytes:
        tp_amb = "1" if _environment(environment) == "producao" else "2"
        cuf = _digits(uf_code) or "31"
        nsu = str(last_nsu or "0").strip() or "0"
        return (
            '<?xml version="1.0" encoding="utf-8"?>'
            f'<soap12:Envelope xmlns:soap12="{SOAP_NAMESPACE}">'
            "<soap12:Body>"
            f'<cteDistDFeInteresse xmlns="{WSDL_NAMESPACE}">'
            "<cteDadosMsg>"
            f'<distDFeInt xmlns="{CTE_NAMESPACE}" versao="1.00">'
            f"<tpAmb>{tp_amb}</tpAmb>"
            f"<cUFAutor>{cuf}</cUFAutor>"
            f"<CNPJ>{issuer_cnpj}</CNPJ>"
            f"<distNSU><ultNSU>{nsu.zfill(15)}</ultNSU></distNSU>"
            "</distDFeInt>"
            "</cteDadosMsg>"
            "</cteDistDFeInteresse>"
            "</soap12:Body>"
            "</soap12:Envelope>"
        ).encode()

    @staticmethod
    def _parse_response(content: bytes) -> SefazCteDistributionBatch:
        try:
            root = ET.fromstring(content)
        except ET.ParseError as error:
            raise SefazCteDistributionError("A SEFAZ retornou XML invalido.") from error
        fault = _first(root, "Fault")
        if fault is not None:
            reason = _text(fault, "Text") or _text(fault, "faultstring")
            raise SefazCteDistributionError(f"Falha SOAP da SEFAZ: {reason or 'sem detalhes'}")

        documents = []
        for item in root.iter():
            if _local_name(item.tag) != "docZip" or not str(item.text or "").strip():
                continue
            try:
                compressed = base64.b64decode(str(item.text).strip(), validate=True)
                document = gzip.decompress(compressed)
            except Exception as error:
                raise SefazCteDistributionError("Nao foi possivel descompactar documento CT-e.") from error
            documents.append(
                SefazCteDistributedDocument(
                    content=document,
                    schema=str(item.attrib.get("schema") or ""),
                    nsu=str(item.attrib.get("NSU") or item.attrib.get("nsu") or ""),
                )
            )
        cstat = _text(root, "cStat")
        reason = _text(root, "xMotivo")
        if cstat and cstat not in {"137", "138"}:
            raise SefazCteDistributionError(f"SEFAZ rejeitou a distribuicao ({cstat}): {reason or 'sem detalhes'}")
        return SefazCteDistributionBatch(
            documents=documents,
            last_nsu=_text(root, "ultNSU"),
            max_nsu=_text(root, "maxNSU"),
            cstat=cstat,
            reason=reason,
        )

    @staticmethod
    def _settings(config: dict[str, Any]) -> dict[str, Any]:
        settings = config.get("sefaz_cte_distribution", {}) if isinstance(config, dict) else {}
        return settings if isinstance(settings, dict) else {}

    def _environment_password(self) -> str:
        variable = str(self.settings.get("certificate_password_env") or "EXPEDIRE_CTE_CERTIFICATE_PASSWORD").strip()
        if variable and os.getenv(variable, ""):
            return os.getenv(variable, "")
        return secret_from_config(self.config, variable)


def _environment(value: Any) -> str:
    return "producao" if str(value or "").strip().casefold() in {"producao", "prod", "1"} else "homologacao"


def _digits(value: Any) -> str:
    return "".join(char for char in str(value or "") if char.isdigit())


def _local_name(tag: str) -> str:
    return str(tag).rsplit("}", 1)[-1]


def _first(parent, name: str):
    if parent is None:
        return None
    return next((item for item in parent.iter() if _local_name(item.tag) == name), None)


def _text(parent, name: str) -> str:
    item = _first(parent, name)
    return str(item.text or "").strip() if item is not None else ""
