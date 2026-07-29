"""Consulta de NF-e por chave no Ambiente Nacional da SEFAZ."""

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

PRODUCTION_URL = (
    "https://www1.nfe.fazenda.gov.br/"
    "NFeDistribuicaoDFe/NFeDistribuicaoDFe.asmx"
)
HOMOLOGATION_URL = (
    "https://hom1.nfe.fazenda.gov.br/"
    "NFeDistribuicaoDFe/NFeDistribuicaoDFe.asmx"
)
SOAP_NAMESPACE = "http://www.w3.org/2003/05/soap-envelope"
WSDL_NAMESPACE = "http://www.portalfiscal.inf.br/nfe/wsdl/NFeDistribuicaoDFe"
NFE_NAMESPACE = "http://www.portalfiscal.inf.br/nfe"


class SefazNfeDistributionError(RuntimeError):
    pass


@dataclass(slots=True)
class SefazNfeDocument:
    content: bytes
    schema: str
    nsu: str


def distribution_settings(config: Any) -> dict[str, Any]:
    settings = config.get("sefaz_nfe_distribution", {}) or {}
    return settings if isinstance(settings, dict) else {}


def environment_certificate_password(config: Any) -> str:
    settings = distribution_settings(config)
    variable = str(
        settings.get("certificate_password_env")
        or "EXPEDIRE_NFE_CERTIFICATE_PASSWORD"
    ).strip()
    if variable and os.getenv(variable, ""):
        return os.getenv(variable, "")
    return secret_from_config(config, variable)


class SefazNfeDistributionService:
    """Cliente SOAP do NFeDistribuicaoDFe na modalidade consChNFe."""

    def __init__(
        self,
        config: Any,
        certificate_password: str = "",
        *,
        session: requests.Session | None = None,
        certificate_factory: Callable[..., Any] = PfxCertificate,
    ):
        self.config = config
        self.settings = distribution_settings(config)
        self.certificate_password = (
            certificate_password or environment_certificate_password(config)
        )
        self.session = session or requests.Session()
        self._owns_session = session is None
        self.certificate_factory = certificate_factory

    @property
    def enabled(self) -> bool:
        return bool(self.settings.get("enabled", True))

    def fetch_by_access_key(self, access_key: str) -> SefazNfeDocument:
        key = "".join(char for char in str(access_key or "") if char.isdigit())
        if len(key) != 44:
            raise SefazNfeDistributionError("A chave da NF-e deve conter 44 digitos.")
        certificate_path = str(
            self.settings.get("certificate_path")
            or self.config.get("certificate_path", "")
            or ""
        ).strip()
        if not certificate_path:
            raise SefazNfeDistributionError(
                "Configure o certificado digital A1 para consultar a NF-e na SEFAZ."
            )
        if not self.certificate_password:
            raise SefazNfeDistributionError(
                "Informe a senha do certificado digital A1."
            )

        try:
            with self.certificate_factory(
                certificate_path, self.certificate_password
            ) as certificate:
                actor_cnpj = "".join(
                    char
                    for char in str(
                        self.settings.get("actor_cnpj") or certificate.cnpj or ""
                    )
                    if char.isdigit()
                )
                if len(actor_cnpj) != 14:
                    raise SefazNfeDistributionError(
                        "Nao foi possivel identificar o CNPJ do certificado A1."
                    )
                response = self._post(
                    self._soap_envelope(key, actor_cnpj), certificate.cert_files
                )
        except SefazNfeDistributionError:
            raise
        except Exception as exc:
            raise SefazNfeDistributionError(str(exc)) from exc
        finally:
            self.certificate_password = ""
            if self._owns_session:
                self.session.close()

        return self._parse_response(response.content)

    def _post(self, payload: bytes, cert_files) -> requests.Response:
        environment = str(self.settings.get("environment") or "producao").casefold()
        default_url = HOMOLOGATION_URL if environment.startswith("homolog") else PRODUCTION_URL
        endpoint = str(self.settings.get("endpoint") or default_url).strip()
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
                        'nfeDistDFeInteresse"'
                    ),
                    "Accept": "application/soap+xml, application/xml, text/xml",
                    "User-Agent": "ExpedireEnterprise/1.0",
                },
            )
        except requests.RequestException as exc:
            raise SefazNfeDistributionError(
                f"Falha de comunicacao com a SEFAZ: {exc}"
            ) from exc
        if response.status_code in {401, 403}:
            raise SefazNfeDistributionError(
                "A SEFAZ recusou o certificado digital ou o acesso ao documento."
            )
        if not response.ok:
            raise SefazNfeDistributionError(
                f"SEFAZ retornou HTTP {response.status_code}: {response.text[:300]}"
            )
        return response

    def _soap_envelope(self, key: str, actor_cnpj: str) -> bytes:
        tp_amb = "2" if str(self.settings.get("environment") or "").casefold().startswith(
            "homolog"
        ) else "1"
        author_uf = "".join(
            char for char in str(self.settings.get("author_uf_code") or "31") if char.isdigit()
        )
        if len(author_uf) != 2:
            raise SefazNfeDistributionError(
                "Configure o codigo IBGE da UF do autor da consulta (cUFAutor)."
            )

        # A SEFAZ rejeita a area fiscal quando o serializador cria prefixos
        # automaticos como ns1/ns2. Somente o envelope SOAP usa prefixo; os
        # elementos de distDFeInt usam obrigatoriamente o namespace padrao.
        return (
            '<?xml version="1.0" encoding="utf-8"?>'
            f'<soap12:Envelope xmlns:soap12="{SOAP_NAMESPACE}">'
            "<soap12:Body>"
            f'<nfeDistDFeInteresse xmlns="{WSDL_NAMESPACE}">'
            "<nfeDadosMsg>"
            f'<distDFeInt xmlns="{NFE_NAMESPACE}" versao="1.01">'
            f"<tpAmb>{tp_amb}</tpAmb>"
            f"<cUFAutor>{author_uf}</cUFAutor>"
            f"<CNPJ>{actor_cnpj}</CNPJ>"
            f"<consChNFe><chNFe>{key}</chNFe></consChNFe>"
            "</distDFeInt>"
            "</nfeDadosMsg>"
            "</nfeDistDFeInteresse>"
            "</soap12:Body>"
            "</soap12:Envelope>"
        ).encode()

    @staticmethod
    def _parse_response(content: bytes) -> SefazNfeDocument:
        try:
            root = ET.fromstring(content)
        except ET.ParseError as exc:
            raise SefazNfeDistributionError(
                "A SEFAZ retornou uma resposta XML invalida."
            ) from exc

        fault = _first(root, "Fault")
        if fault is not None:
            reason = _text(fault, "Text") or _text(fault, "faultstring")
            raise SefazNfeDistributionError(f"Falha SOAP da SEFAZ: {reason or 'sem detalhes'}")

        status = _text(root, "cStat")
        reason = _text(root, "xMotivo")
        documents = []
        summaries = []
        for item in root.iter():
            if _local_name(item.tag) != "docZip" or not str(item.text or "").strip():
                continue
            try:
                compressed = base64.b64decode(str(item.text).strip(), validate=True)
                document = gzip.decompress(compressed)
            except Exception as exc:
                raise SefazNfeDistributionError(
                    "Nao foi possivel descompactar o documento retornado pela SEFAZ."
                ) from exc
            schema = str(item.attrib.get("schema") or "")
            result = SefazNfeDocument(document, schema, str(item.attrib.get("NSU") or ""))
            try:
                document_root = ET.fromstring(document)
            except ET.ParseError:
                continue
            if _first(document_root, "infNFe") is not None:
                documents.append(result)
            elif _first(document_root, "resNFe") is not None:
                summaries.append(result)

        if documents:
            return documents[0]
        if summaries:
            raise SefazNfeDistributionError(
                "A SEFAZ disponibilizou somente o resumo da NF-e. O certificado ainda nao "
                "possui autorizacao para baixar o XML completo."
            )
        if status == "137":
            raise SefazNfeDistributionError(
                "A NF-e nao foi localizada para o CNPJ do certificado informado."
            )
        if status:
            raise SefazNfeDistributionError(
                f"SEFAZ rejeitou a consulta ({status}): {reason or 'sem detalhes'}"
            )
        raise SefazNfeDistributionError("A SEFAZ nao retornou o XML da NF-e.")


def _local_name(tag: str) -> str:
    return str(tag).rsplit("}", 1)[-1]


def _first(parent, name: str):
    if parent is None:
        return None
    return next((item for item in parent.iter() if _local_name(item.tag) == name), None)


def _text(parent, name: str) -> str:
    item = _first(parent, name)
    return str(item.text or "").strip() if item is not None else ""
