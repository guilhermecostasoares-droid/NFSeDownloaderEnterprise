"""Cliente SOAP ABRASF (provedor EL / João Monlevade)."""

from __future__ import annotations

import html
import re
import time
from dataclasses import dataclass
from pathlib import Path
from threading import Event
from xml.etree import ElementTree as ET

import requests

from app.services.rps_builder import DEFAULT_MUNICIPAL_WS_URL, build_cabecalho


class AbrasfApiError(RuntimeError):
    pass


@dataclass(slots=True)
class AbrasfIssueResult:
    nfse_number: str = ""
    access_key: str = ""
    verification_code: str = ""
    protocol: str = ""
    xml: bytes = b""
    messages: list[str] | None = None
    raw_response: str = ""


class AbrasfApiClient:
    """Cliente SOAP document/literal wrapped para NfseWSService (EL)."""

    SOAP_NS = "http://schemas.xmlsoap.org/soap/envelope/"
    ABRASF_SOAP_NS = "http://nfse.abrasf.org.br"

    def __init__(
        self,
        cert_files,
        *,
        endpoint: str = DEFAULT_MUNICIPAL_WS_URL,
        timeout: int = 120,
        cancel_event: Event | None = None,
        on_wait=None,
        minimum_interval: float = 1.0,
        debug_folder: str | Path | None = None,
    ):
        self.endpoint = (endpoint or DEFAULT_MUNICIPAL_WS_URL).rstrip("?&")
        if self.endpoint.endswith("?wsdl"):
            self.endpoint = self.endpoint[:-5]
        self.timeout = int(timeout or 120)
        self.cancel_event = cancel_event
        self.on_wait = on_wait
        self.minimum_interval = float(minimum_interval or 0)
        self.debug_folder = Path(debug_folder) if debug_folder else None
        self._last_call: float | None = None
        self.session = requests.Session()
        self.session.cert = cert_files
        self.session.headers.update(
            {
                "Content-Type": "text/xml; charset=utf-8",
                "Accept": "text/xml",
            }
        )

    def close(self):
        self.session.close()

    def gerar_nfse(self, signed_rps_xml: str, *, versao: str = "2.04") -> AbrasfIssueResult:
        cabecalho = build_cabecalho(versao)
        envelope = self._build_envelope("GerarNfse", cabecalho, signed_rps_xml)
        response_xml = self._post(envelope, soap_action="http://nfse.abrasf.org.br/GerarNfse")
        return self._parse_gerar_nfse_response(response_xml)

    def consultar_nfse_por_rps(
        self,
        *,
        number: str,
        series: str,
        rps_type: str = "1",
        cnpj: str,
        municipal_registration: str = "",
        versao: str = "2.04",
    ) -> AbrasfIssueResult:
        dados = (
            f'<?xml version="1.0" encoding="UTF-8"?>'
            f'<ConsultarNfseRpsEnvio xmlns="http://www.abrasf.org.br/nfse.xsd">'
            f"<IdentificacaoRps>"
            f"<Numero>{_xml_escape(number)}</Numero>"
            f"<Serie>{_xml_escape(series)}</Serie>"
            f"<Tipo>{_xml_escape(rps_type)}</Tipo>"
            f"</IdentificacaoRps>"
            f"<Prestador>"
            f"<CpfCnpj><Cnpj>{_xml_escape(cnpj)}</Cnpj></CpfCnpj>"
        )
        if municipal_registration:
            dados += (
                f"<InscricaoMunicipal>"
                f"{_xml_escape(municipal_registration)}"
                f"</InscricaoMunicipal>"
            )
        dados += "</Prestador></ConsultarNfseRpsEnvio>"
        envelope = self._build_envelope(
            "ConsultarNfsePorRps",
            build_cabecalho(versao),
            dados,
        )
        response_xml = self._post(
            envelope,
            soap_action="http://nfse.abrasf.org.br/ConsultarNfsePorRps",
        )
        return self._parse_gerar_nfse_response(response_xml)

    def _build_envelope(self, operation: str, cabecalho: str, dados: str) -> str:
        # EL/ACBr: CDATA + GerarNfse > GerarNfseRequest > nfseCabecMsg/nfseDadosMsg
        cabecalho = _strip_xml_declaration(cabecalho)
        dados = _strip_xml_declaration(dados)
        return (
            '<?xml version="1.0" encoding="UTF-8"?>'
            f'<soapenv:Envelope xmlns:soapenv="{self.SOAP_NS}" '
            f'xmlns:nfse="{self.ABRASF_SOAP_NS}">'
            "<soapenv:Header/>"
            "<soapenv:Body>"
            f"<nfse:{operation}>"
            f"<nfse:{operation}Request>"
            f"<nfseCabecMsg><![CDATA[{cabecalho}]]></nfseCabecMsg>"
            f"<nfseDadosMsg><![CDATA[{dados}]]></nfseDadosMsg>"
            f"</nfse:{operation}Request>"
            f"</nfse:{operation}>"
            "</soapenv:Body>"
            "</soapenv:Envelope>"
        )

    def _post(self, envelope: str, *, soap_action: str) -> str:
        self._throttle()
        if self.cancel_event is not None and self.cancel_event.is_set():
            raise AbrasfApiError("Operação cancelada.")
        self._save_debug("request.xml", envelope)
        try:
            response = self.session.post(
                self.endpoint,
                data=envelope.encode("utf-8"),
                headers={"SOAPAction": f'"{soap_action}"'},
                timeout=self.timeout,
            )
        except requests.Timeout as error:
            raise AbrasfApiError(
                "Timeout na comunicação com o webservice municipal."
            ) from error
        except requests.RequestException as error:
            raise AbrasfApiError(
                f"Falha de comunicação com o webservice municipal: {error}"
            ) from error

        text = response.text or ""
        self._save_debug("response.xml", text)
        if response.status_code >= 400:
            snippet = _compact(text, 500)
            raise AbrasfApiError(
                f"Webservice municipal HTTP {response.status_code}: {snippet}"
            )
        return text

    def _throttle(self):
        if self.minimum_interval <= 0:
            return
        now = time.monotonic()
        if self._last_call is not None:
            wait = self.minimum_interval - (now - self._last_call)
            if wait > 0:
                if self.on_wait is not None:
                    self.on_wait(f"Aguardando {wait:.1f}s entre chamadas ao webservice…")
                time.sleep(wait)
        self._last_call = time.monotonic()

    def _save_debug(self, filename: str, content: str):
        if self.debug_folder is None:
            return
        try:
            self.debug_folder.mkdir(parents=True, exist_ok=True)
            (self.debug_folder / filename).write_text(content or "", encoding="utf-8")
        except Exception:
            pass

    def _parse_gerar_nfse_response(self, response_xml: str) -> AbrasfIssueResult:
        fault = _extract_soap_fault(response_xml)
        if fault:
            raise AbrasfApiError(f"SOAP Fault: {fault}")

        payload = _extract_output_xml(response_xml)
        if not payload:
            if _is_empty_gerar_response(response_xml):
                raise AbrasfApiError(
                    "Webservice municipal retornou GerarNfseResponse vazio "
                    "(sem outputXML). Em geral o RPS/assinatura não foi aceito "
                    "ou o envelope SOAP não foi interpretado. "
                    "Confira downloads/xml/abrasf_debug/request.xml e response.xml."
                )
            snippet = _compact(response_xml, 600)
            raise AbrasfApiError(
                "Resposta SOAP sem outputXML do webservice municipal. "
                f"Trecho: {snippet}"
            )

        messages = _extract_messages(payload)
        nfse_number = _first_text(
            payload,
            (
                ".//{http://www.abrasf.org.br/nfse.xsd}InfNfse/{http://www.abrasf.org.br/nfse.xsd}Numero",
                ".//InfNfse/Numero",
            ),
        )
        if not nfse_number:
            # Evita pegar Numero do RPS; só usa Numero solto se InfNfse não existir
            if "InfNfse" not in payload and "<Numero>" in payload:
                nfse_number = _first_text(
                    payload,
                    (
                        ".//{http://www.abrasf.org.br/nfse.xsd}Numero",
                        ".//Numero",
                    ),
                )
        access_key = _first_text(
            payload,
            (
                ".//{http://www.abrasf.org.br/nfse.xsd}CodigoVerificacao",
                ".//CodigoVerificacao",
            ),
        )
        protocol = _first_text(
            payload,
            (
                ".//{http://www.abrasf.org.br/nfse.xsd}Protocolo",
                ".//Protocolo",
            ),
        )

        if messages and not nfse_number:
            raise AbrasfApiError("; ".join(messages))

        return AbrasfIssueResult(
            nfse_number=str(nfse_number or "").strip(),
            access_key=str(access_key or "").strip(),
            verification_code=str(access_key or "").strip(),
            protocol=str(protocol or "").strip(),
            xml=payload.encode("utf-8"),
            messages=messages,
            raw_response=response_xml,
        )


def _extract_output_xml(response_xml: str) -> str:
    """Extrai o XML ABRASF de dentro do SOAP (outputXML aninhado no EL)."""
    text = (response_xml or "").strip()
    if not text:
        return ""

    # 1) Parse DOM — cobre CDATA e texto escapado
    try:
        root = ET.fromstring(text)
        for node in root.iter():
            local = node.tag.split("}")[-1] if "}" in str(node.tag) else str(node.tag)
            if local != "outputXML":
                continue
            value = "".join(node.itertext()).strip()
            if value:
                return html.unescape(value)
    except ET.ParseError:
        pass

    # 2) Regex CDATA
    match = re.search(
        r"<(?:[\w.]+:)?outputXML[^>]*>\s*<!\[CDATA\[(.*?)\]\]>\s*</(?:[\w.]+:)?outputXML>",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if match:
        return match.group(1).strip()

    # 3) Regex texto escapado
    match = re.search(
        r"<(?:[\w.]+:)?outputXML[^>]*>(.*?)</(?:[\w.]+:)?outputXML>",
        text,
        flags=re.IGNORECASE | re.DOTALL,
    )
    if match:
        inner = html.unescape(match.group(1)).strip()
        if inner and not inner.startswith("<!["):
            return inner

    # 4) Resposta já é o XML ABRASF
    if "GerarNfseResposta" in text or "CompNfse" in text:
        return text
    return ""


def _extract_soap_fault(response_xml: str) -> str:
    text = response_xml or ""
    if "Fault" not in text and "faultstring" not in text.lower():
        return ""
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        match = re.search(
            r"<faultstring[^>]*>(.*?)</faultstring>",
            text,
            flags=re.IGNORECASE | re.DOTALL,
        )
        return html.unescape(match.group(1)).strip() if match else _compact(text, 400)

    parts: list[str] = []
    for node in root.iter():
        local = node.tag.split("}")[-1] if "}" in str(node.tag) else str(node.tag)
        if local.lower() in {"faultstring", "faultcode", "faultactor", "text", "reason"}:
            value = "".join(node.itertext()).strip()
            if value:
                parts.append(value)
    return " — ".join(dict.fromkeys(parts)) if parts else _compact(text, 400)


def _extract_messages(payload: str) -> list[str]:
    messages: list[str] = []
    try:
        root = ET.fromstring(payload)
    except ET.ParseError:
        return messages
    for node in root.iter():
        local = node.tag.split("}")[-1] if "}" in node.tag else node.tag
        if local != "MensagemRetorno":
            continue
        code = ""
        message = ""
        correction = ""
        for child in list(node):
            child_local = child.tag.split("}")[-1] if "}" in child.tag else child.tag
            if child_local == "Codigo":
                code = (child.text or "").strip()
            elif child_local == "Mensagem":
                message = (child.text or "").strip()
            elif child_local == "Correcao":
                correction = (child.text or "").strip()
        parts = [p for p in (code, message, correction) if p]
        if parts:
            messages.append(" — ".join(parts))
    return messages


def _first_text(payload: str, paths: tuple[str, ...]) -> str:
    try:
        root = ET.fromstring(payload)
    except ET.ParseError:
        return ""
    for path in paths:
        node = root.find(path)
        if node is not None and (node.text or "").strip():
            return (node.text or "").strip()
    return ""


def _is_empty_gerar_response(response_xml: str) -> bool:
    text = response_xml or ""
    if "GerarNfseResponse" not in text:
        return False
    if "outputXML" in text:
        return False
    return bool(
        re.search(
            r"<[\w.]+:?GerarNfseResponse\b[^>]*/\s*>",
            text,
        )
        or re.search(
            r"<[\w.]+:?GerarNfseResponse\b[^>]*>\s*</[\w.]+:?GerarNfseResponse>",
            text,
        )
    )


def _strip_xml_declaration(value: str) -> str:
    return re.sub(
        r"^\s*<\?xml[^>]*\?>\s*",
        "",
        value or "",
        count=1,
        flags=re.IGNORECASE,
    ).strip()


def _compact(value: str, limit: int = 400) -> str:
    text = re.sub(r"\s+", " ", value or "").strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1] + "…"


def _xml_escape(value: str) -> str:
    return (
        str(value or "")
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )
