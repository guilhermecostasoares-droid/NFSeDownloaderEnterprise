from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from xml.etree import ElementTree as ET

import requests
from app.automation.nfse.adn_api_service import PfxCertificate
from app.services.fiscal_webservice_catalog import FiscalEndpoint

SOAP12_NS = "http://www.w3.org/2003/05/soap-envelope"


class FiscalSoapError(RuntimeError):
    pass


@dataclass(slots=True)
class FiscalSoapResponse:
    status_code: int
    content: bytes
    cstat: str = ""
    reason: str = ""
    protocol: str = ""
    access_key: str = ""


class FiscalSoapClient:
    """SOAP 1.2 client with A1 mTLS for official DF-e webservices."""

    def __init__(
        self,
        *,
        certificate_path: str,
        certificate_password: str,
        timeout: float = 60,
        allow_production: bool = False,
        session: requests.Session | None = None,
        certificate_factory=PfxCertificate,
    ):
        self.certificate_path = certificate_path
        self.certificate_password = certificate_password
        self.timeout = float(timeout or 60)
        self.allow_production = bool(allow_production)
        self.session = session or requests.Session()
        self._owns_session = session is None
        self.certificate_factory = certificate_factory

    def close(self) -> None:
        if self._owns_session:
            self.session.close()

    def call(self, endpoint: FiscalEndpoint, document_xml: str | bytes) -> FiscalSoapResponse:
        if endpoint.environment != "homologacao" and not self.allow_production:
            raise FiscalSoapError(
                "Chamadas fiscais em producao estao bloqueadas ate a homologacao ser aprovada e a liberacao ser ativada."
            )
        if not self.certificate_password:
            raise FiscalSoapError("Informe a senha do certificado A1.")
        try:
            with self.certificate_factory(self.certificate_path, self.certificate_password) as certificate:
                response = self.session.post(
                    endpoint.url,
                    data=self._envelope(endpoint, document_xml),
                    cert=certificate.cert_files,
                    timeout=self.timeout,
                    headers={
                        "Content-Type": f'application/soap+xml; charset=utf-8; action="{endpoint.soap_action}"',
                        "Accept": "application/soap+xml, application/xml, text/xml",
                        "User-Agent": "ExpedireEnterprise/1.0",
                    },
                )
        except FiscalSoapError:
            raise
        except requests.RequestException as error:
            raise FiscalSoapError(f"Falha de comunicacao fiscal: {error}") from error
        except Exception as error:
            raise FiscalSoapError(str(error)) from error
        finally:
            self.certificate_password = ""
            self.close()

        if response.status_code in {401, 403}:
            raise FiscalSoapError("Autorizador recusou o certificado A1.")
        if not response.ok:
            raise FiscalSoapError(
                f"Autorizador retornou HTTP {response.status_code}: {response.text[:500]}"
            )
        return self._parse_response(response.status_code, response.content)

    @staticmethod
    def _envelope(endpoint: FiscalEndpoint, document_xml: str | bytes) -> bytes:
        raw = document_xml.decode("utf-8") if isinstance(document_xml, bytes) else str(document_xml)
        return (
            '<?xml version="1.0" encoding="utf-8"?>'
            f'<soap12:Envelope xmlns:soap12="{SOAP12_NS}">'
            "<soap12:Body>"
            f'<{_method_name(endpoint)} xmlns="{endpoint.namespace}">'
            f"<{_message_name(endpoint)}>"
            f"{raw}"
            f"</{_message_name(endpoint)}>"
            f"</{_method_name(endpoint)}>"
            "</soap12:Body>"
            "</soap12:Envelope>"
        ).encode()

    @staticmethod
    def _parse_response(status_code: int, content: bytes) -> FiscalSoapResponse:
        try:
            root = ET.fromstring(content)
        except ET.ParseError:
            return FiscalSoapResponse(status_code=status_code, content=content)
        fault = _first(root, "Fault")
        if fault is not None:
            reason = _text(fault, "Text") or _text(fault, "faultstring")
            raise FiscalSoapError(f"Falha SOAP fiscal: {reason or 'sem detalhes'}")
        return FiscalSoapResponse(
            status_code=status_code,
            content=content,
            cstat=_text(root, "cStat"),
            reason=_text(root, "xMotivo"),
            protocol=_text(root, "nProt"),
            access_key=_text(root, "chNFe") or _text(root, "chCTe") or _text(root, "chMDFe"),
        )


def _method_name(endpoint: FiscalEndpoint) -> str:
    return endpoint.soap_action.rsplit("/", 1)[-1]


def _message_name(endpoint: FiscalEndpoint) -> str:
    if endpoint.document_type in {"NF-e", "NFC-e"}:
        return "nfeDadosMsg"
    if endpoint.document_type in {"CT-e", "CT-e OS"}:
        return "cteDadosMsg"
    if endpoint.document_type == "MDF-e":
        return "mdfeDadosMsg"
    return "dadosMsg"


def _local_name(tag: str) -> str:
    return str(tag).rsplit("}", 1)[-1]


def _first(parent: Any, name: str):
    if parent is None:
        return None
    return next((item for item in parent.iter() if _local_name(item.tag) == name), None)


def _text(parent: Any, name: str) -> str:
    item = _first(parent, name)
    return str(item.text or "").strip() if item is not None else ""
