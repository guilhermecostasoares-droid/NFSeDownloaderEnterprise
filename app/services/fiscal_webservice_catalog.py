from __future__ import annotations

from dataclasses import dataclass
from typing import Any


class FiscalEndpointError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class FiscalEndpoint:
    document_type: str
    operation: str
    environment: str
    uf: str
    provider: str
    url: str
    soap_action: str
    namespace: str


NFE_NS = "http://www.portalfiscal.inf.br/nfe/wsdl/{service}"
CTE_NS = "http://www.portalfiscal.inf.br/cte/wsdl/{service}"
MDFE_NS = "http://www.portalfiscal.inf.br/mdfe/wsdl/{service}"


OPERATION_SERVICES = {
    "NF-e": {
        "status": "NFeStatusServico4",
        "authorize": "NFeAutorizacao4",
        "ret_authorize": "NFeRetAutorizacao4",
        "query": "NFeConsultaProtocolo4",
        "inutilize": "NFeInutilizacao4",
        "event": "NFeRecepcaoEvento4",
        "cancel": "NFeRecepcaoEvento4",
    },
    "NFC-e": {
        "status": "NFeStatusServico4",
        "authorize": "NFeAutorizacao4",
        "ret_authorize": "NFeRetAutorizacao4",
        "query": "NFeConsultaProtocolo4",
        "inutilize": "NFeInutilizacao4",
        "event": "NFeRecepcaoEvento4",
        "cancel": "NFeRecepcaoEvento4",
    },
    "CT-e": {
        "status": "CTeStatusServicoV4",
        "authorize": "CTeRecepcaoSincV4",
        "query": "CTeConsultaV4",
        "event": "CTeRecepcaoEventoV4",
        "cancel": "CTeRecepcaoEventoV4",
        "inutilize": "CTeInutilizacaoV4",
    },
    "CT-e OS": {
        "status": "CTeStatusServicoV4",
        "authorize": "CTeRecepcaoOSV4",
        "query": "CTeConsultaV4",
        "event": "CTeRecepcaoEventoV4",
        "cancel": "CTeRecepcaoEventoV4",
        "inutilize": "CTeInutilizacaoV4",
    },
    "MDF-e": {
        "status": "MDFeStatusServico",
        "authorize": "MDFeRecepcaoSinc",
        "ret_authorize": "MDFeRetRecepcao",
        "query": "MDFeConsultaProtocolo",
        "event": "MDFeRecepcaoEvento",
        "cancel": "MDFeRecepcaoEvento",
        "close": "MDFeRecepcaoEvento",
        "not_closed": "MDFeConsNaoEnc",
    },
}


PROVIDER_BASES = {
    # Ambiente nacional usado em distribuicao/servicos nacionais NF-e.
    ("NF-e", "AN", "homologacao"): "https://hom1.nfe.fazenda.gov.br/{service}/{service}.asmx",
    ("NF-e", "AN", "producao"): "https://www1.nfe.fazenda.gov.br/{service}/{service}.asmx",
    # SVRS centraliza CT-e/MDF-e para varias UFs e tambem alguns servicos NFC-e.
    ("CT-e", "SVRS", "homologacao"): "https://cte-homologacao.svrs.rs.gov.br/ws/{service}/{service}.asmx",
    ("CT-e", "SVRS", "producao"): "https://cte.svrs.rs.gov.br/ws/{service}/{service}.asmx",
    ("CT-e OS", "SVRS", "homologacao"): "https://cte-homologacao.svrs.rs.gov.br/ws/{service}/{service}.asmx",
    ("CT-e OS", "SVRS", "producao"): "https://cte.svrs.rs.gov.br/ws/{service}/{service}.asmx",
    ("MDF-e", "SVRS", "homologacao"): "https://mdfe-homologacao.svrs.rs.gov.br/ws/{service}/{service}.asmx",
    ("MDF-e", "SVRS", "producao"): "https://mdfe.svrs.rs.gov.br/ws/{service}/{service}.asmx",
    # Overrides conhecidos/operacionais devem ser revisados contra a tabela oficial
    # de webservices antes de liberar producao.
    ("NF-e", "SVRS", "homologacao"): "https://nfe-homologacao.svrs.rs.gov.br/ws/{service}/{service}.asmx",
    ("NF-e", "SVRS", "producao"): "https://nfe.svrs.rs.gov.br/ws/{service}/{service}.asmx",
    ("NFC-e", "SVRS", "homologacao"): "https://nfce-homologacao.svrs.rs.gov.br/ws/{service}/{service}.asmx",
    ("NFC-e", "SVRS", "producao"): "https://nfce.svrs.rs.gov.br/ws/{service}/{service}.asmx",
    ("NF-e", "SP", "homologacao"): "https://homologacao.nfe.fazenda.sp.gov.br/ws/{service}.asmx",
    ("NF-e", "SP", "producao"): "https://nfe.fazenda.sp.gov.br/ws/{service}.asmx",
    ("NFC-e", "SP", "homologacao"): "https://homologacao.nfce.fazenda.sp.gov.br/ws/{service}.asmx",
    ("NFC-e", "SP", "producao"): "https://nfce.fazenda.sp.gov.br/ws/{service}.asmx",
    ("NF-e", "MG", "homologacao"): "https://hnfe.fazenda.mg.gov.br/nfe2/services/{service}",
    ("NF-e", "MG", "producao"): "https://nfe.fazenda.mg.gov.br/nfe2/services/{service}",
    ("NFC-e", "MG", "homologacao"): "https://hnfce.fazenda.mg.gov.br/nfce/services/{service}",
    ("NFC-e", "MG", "producao"): "https://nfce.fazenda.mg.gov.br/nfce/services/{service}",
    ("CT-e", "MG", "homologacao"): "https://hcte.fazenda.mg.gov.br/cte/services/{service}",
    ("CT-e", "MG", "producao"): "https://cte.fazenda.mg.gov.br/cte/services/{service}",
    ("CT-e OS", "MG", "homologacao"): "https://hcte.fazenda.mg.gov.br/cte/services/{service}",
    ("CT-e OS", "MG", "producao"): "https://cte.fazenda.mg.gov.br/cte/services/{service}",
}


DEFAULT_PROVIDER_BY_DOCUMENT = {
    "CT-e": "SVRS",
    "CT-e OS": "SVRS",
    "MDF-e": "SVRS",
    "NF-e": "AN",
    "NFC-e": "SVRS",
}


UF_PROVIDER_DEFAULTS = {
    # Bahia, Espirito Santo, Minas Gerais, Rio de Janeiro, Rio Grande do Sul,
    # Santa Catarina, Sao Paulo e Parana devem ser configurados conforme a
    # tabela oficial vigente quando operarem com autorizador proprio.
    "BA": {"CT-e": "SVRS", "CT-e OS": "SVRS", "MDF-e": "SVRS"},
    "MG": {"NF-e": "MG", "NFC-e": "MG", "CT-e": "MG", "CT-e OS": "MG", "MDF-e": "SVRS"},
    "SP": {"NF-e": "SP", "NFC-e": "SP", "CT-e": "SVRS", "CT-e OS": "SVRS", "MDF-e": "SVRS"},
}


def resolve_fiscal_endpoint(
    *,
    document_type: str,
    operation: str,
    uf: str,
    environment: str = "homologacao",
    provider: str = "",
    overrides: dict[str, Any] | None = None,
) -> FiscalEndpoint:
    doc = _document_type(document_type)
    op = _operation(operation)
    env = _environment(environment)
    uf = str(uf or "").strip().upper()
    if doc in {"CIOT", "SOT"}:
        raise FiscalEndpointError(
            f"{doc} exige provedor externo configurado; nao existe autorizador SEFAZ nacional unico no Expedire."
        )
    service = OPERATION_SERVICES.get(doc, {}).get(op)
    if not service:
        raise FiscalEndpointError(f"Operacao {op} nao suportada para {doc}.")

    override_url = _override_url(overrides or {}, doc, op, uf, env, provider)
    resolved_provider = (
        str(provider or "").strip().upper()
        or UF_PROVIDER_DEFAULTS.get(uf, {}).get(doc)
        or DEFAULT_PROVIDER_BY_DOCUMENT.get(doc, "")
    )
    if not resolved_provider:
        raise FiscalEndpointError(f"Informe o provedor fiscal para {doc}/{uf}.")

    base = override_url or PROVIDER_BASES.get((doc, resolved_provider, env))
    if not base:
        raise FiscalEndpointError(
            f"Endpoint nao catalogado para {doc}/{op}/{uf}/{resolved_provider}/{env}. Configure override."
        )
    url = base.format(service=service)
    namespace = _namespace_for(doc, service)
    return FiscalEndpoint(
        document_type=doc,
        operation=op,
        environment=env,
        uf=uf,
        provider=resolved_provider,
        url=url,
        soap_action=f"{namespace}/{_method_for(service)}",
        namespace=namespace,
    )


def _override_url(
    overrides: dict[str, Any],
    document_type: str,
    operation: str,
    uf: str,
    environment: str,
    provider: str,
) -> str:
    keys = (
        f"{document_type}.{operation}.{uf}.{environment}.{provider}".strip("."),
        f"{document_type}.{operation}.{uf}.{environment}",
        f"{document_type}.{operation}.{provider}.{environment}".strip("."),
        f"{document_type}.{operation}.{environment}",
    )
    for key in keys:
        value = overrides.get(key)
        if value:
            return str(value).strip()
    return ""


def _document_type(value: str) -> str:
    text = str(value or "").strip()
    aliases = {
        "NFE": "NF-e",
        "NF-e": "NF-e",
        "NFCE": "NFC-e",
        "NFC-e": "NFC-e",
        "CTE": "CT-e",
        "CT-e": "CT-e",
        "CTEOS": "CT-e OS",
        "CT-e OS": "CT-e OS",
        "MDFE": "MDF-e",
        "MDF-e": "MDF-e",
        "CIOT": "CIOT",
        "SOT": "SOT",
    }
    result = aliases.get(text.upper()) or aliases.get(text)
    if not result:
        raise FiscalEndpointError(f"Documento fiscal nao suportado: {value}")
    return result


def _operation(value: str) -> str:
    text = str(value or "").strip().lower()
    aliases = {
        "autorizar": "authorize",
        "autorizacao": "authorize",
        "authorize": "authorize",
        "retorno": "ret_authorize",
        "ret_authorize": "ret_authorize",
        "consultar": "query",
        "consulta": "query",
        "query": "query",
        "status": "status",
        "cancelar": "cancel",
        "cancel": "cancel",
        "evento": "event",
        "event": "event",
        "inutilizar": "inutilize",
        "inutilize": "inutilize",
        "encerrar": "close",
        "close": "close",
        "nao_encerrados": "not_closed",
        "not_closed": "not_closed",
    }
    return aliases.get(text, text)


def _environment(value: str) -> str:
    text = str(value or "homologacao").strip().lower()
    return "producao" if text in {"producao", "prod", "1"} else "homologacao"


def _namespace_for(document_type: str, service: str) -> str:
    if document_type in {"NF-e", "NFC-e"}:
        return NFE_NS.format(service=service)
    if document_type in {"CT-e", "CT-e OS"}:
        return CTE_NS.format(service=service)
    if document_type == "MDF-e":
        return MDFE_NS.format(service=service)
    raise FiscalEndpointError(f"Sem namespace para {document_type}.")


def _method_for(service: str) -> str:
    if service.startswith("NFe"):
        return service[0].lower() + service[1:]
    if service.startswith("CTe"):
        return service[0].lower() + service[1:]
    if service.startswith("MDFe"):
        return service[0].lower() + service[1:]
    return service
