"""Montagem do XML RPS ABRASF 2.04 (GerarNfseEnvio) — webservice municipal."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from xml.etree import ElementTree as ET

from app.services.dps_builder import (
    ProviderConfig,
    digits_only,
    format_money,
    pad_left,
    sao_paulo_now,
)

ABRASF_NS = "http://www.abrasf.org.br/nfse.xsd"
ET.register_namespace("", ABRASF_NS)

DEFAULT_MUNICIPAL_WS_URL = (
    "https://mg-joaomonlevade-pm-nfs-backend.cloud.el.com.br/nfse/NfseWSService"
)


@dataclass(slots=True)
class BuiltRps:
    xml: str
    id_attr: str
    number: str
    series: str
    competence: date


def next_rps_number(last_number: int) -> str:
    return str(max(int(last_number or 0) + 1, 1))


def abrasf_optante_simples(regime_simples: str) -> str:
    """ABRASF: 1=Sim, 2=Não. ProviderConfig: 1=Não, 2=MEI, 3=ME/EPP."""
    return "1" if str(regime_simples or "") in {"2", "3"} else "2"


def format_item_lista_servico(value: str) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    if "." in text:
        return text
    digits = digits_only(text)
    if len(digits) == 4:
        return f"{digits[:2]}.{digits[2:]}"
    if len(digits) == 3:
        return f"0{digits[0]}.{digits[1:]}"
    return text


def build_cabecalho(versao: str = "2.04") -> str:
    # ACBr/EL: atributo versao no cabecalho + versaoDados
    return (
        f'<cabecalho versao="{versao}" xmlns="{ABRASF_NS}">'
        f"<versaoDados>{versao}</versaoDados>"
        f"</cabecalho>"
    )


def build_gerar_nfse_xml(
    request,
    provider: ProviderConfig,
    *,
    n_rps: str,
    recipient=None,
    competence: date | None = None,
) -> BuiltRps:
    """Build unsigned GerarNfseEnvio XML for a ServiceInvoiceIssueRequest."""
    cnpj = digits_only(provider.cnpj)
    if len(cnpj) != 14:
        raise ValueError("CNPJ do prestador inválido para montagem do RPS.")

    municipality = digits_only(provider.municipality_code) or "3136207"
    series = digits_only(provider.series) or "1"
    number = digits_only(n_rps) or next_rps_number(0)
    competence = competence or sao_paulo_now().date()
    id_attr = f"rps{pad_left(number, 15)}"

    item_lista = format_item_lista_servico(request.municipal_service)
    if not item_lista:
        raise ValueError(
            f"Serviço municipal ausente para NF {request.customer_invoice}."
        )
    description = str(request.description or "").strip()
    if not description:
        raise ValueError(
            f"Descrição do serviço ausente para NF {request.customer_invoice}."
        )

    root = ET.Element(f"{{{ABRASF_NS}}}GerarNfseEnvio")
    rps = ET.SubElement(root, f"{{{ABRASF_NS}}}Rps")
    inf = ET.SubElement(
        rps,
        f"{{{ABRASF_NS}}}InfDeclaracaoPrestacaoServico",
        {"Id": id_attr},
    )

    # Id único só em InfDeclaracaoPrestacaoServico (elemento assinado).
    rps_info = ET.SubElement(inf, f"{{{ABRASF_NS}}}Rps")
    ident = ET.SubElement(rps_info, f"{{{ABRASF_NS}}}IdentificacaoRps")
    _text(ident, "Numero", number)
    _text(ident, "Serie", series)
    _text(ident, "Tipo", "1")
    _text(rps_info, "DataEmissao", competence.isoformat())
    _text(rps_info, "Status", "1")

    _text(inf, "Competencia", competence.isoformat())

    servico = ET.SubElement(inf, f"{{{ABRASF_NS}}}Servico")
    valores = ET.SubElement(servico, f"{{{ABRASF_NS}}}Valores")
    _text(valores, "ValorServicos", format_money(request.service_value))
    aliquota = format_money(provider.aliquota_iss)
    if float(aliquota or 0) > 0:
        valor_iss = format_money(float(request.service_value or 0) * float(aliquota) / 100.0)
        _text(valores, "ValorIss", valor_iss)
        _text(valores, "Aliquota", aliquota)
    _text(servico, "IssRetido", "2")
    _text(servico, "ItemListaServico", item_lista)
    # João Monlevade: código tributário municipal = item da lista
    _text(servico, "CodigoTributacaoMunicipio", item_lista)
    _text(servico, "Discriminacao", description[:2000])
    _text(servico, "CodigoMunicipio", pad_left(municipality, 7))
    _text(servico, "ExigibilidadeISS", "1")
    _text(servico, "MunicipioIncidencia", pad_left(municipality, 7))

    prestador = ET.SubElement(inf, f"{{{ABRASF_NS}}}Prestador")
    cpf_cnpj = ET.SubElement(prestador, f"{{{ABRASF_NS}}}CpfCnpj")
    _text(cpf_cnpj, "Cnpj", cnpj)
    im = digits_only(provider.municipal_registration)
    if im:
        _text(prestador, "InscricaoMunicipal", im)

    tomador = ET.SubElement(inf, f"{{{ABRASF_NS}}}TomadorServico")
    toma_doc = digits_only(request.customer_document)
    ident_toma = ET.SubElement(tomador, f"{{{ABRASF_NS}}}IdentificacaoTomador")
    toma_cpf_cnpj = ET.SubElement(ident_toma, f"{{{ABRASF_NS}}}CpfCnpj")
    if len(toma_doc) == 11:
        _text(toma_cpf_cnpj, "Cpf", toma_doc)
    elif len(toma_doc) == 14:
        _text(toma_cpf_cnpj, "Cnpj", toma_doc)
    else:
        raise ValueError(
            f"Documento do tomador inválido para NF {request.customer_invoice}."
        )

    toma_im = ""
    toma_name = ""
    if recipient is not None:
        toma_im = digits_only(getattr(recipient, "municipal_registration", ""))
        toma_name = str(getattr(recipient, "name", "") or "").strip()
    if toma_im:
        _text(ident_toma, "InscricaoMunicipal", toma_im)
    if toma_name:
        _text(tomador, "RazaoSocial", toma_name[:150])
    else:
        _text(tomador, "RazaoSocial", f"TOMADOR {toma_doc}")

    if recipient is not None:
        end = _build_address(recipient, municipality)
        if end is not None:
            tomador.append(end)

    regime = str(provider.regime_especial or "0").strip()
    if regime and regime != "0":
        _text(inf, "RegimeEspecialTributacao", regime)
    _text(inf, "OptanteSimplesNacional", abrasf_optante_simples(provider.regime_simples))
    _text(inf, "IncentivoFiscal", "2")

    xml = ET.tostring(root, encoding="utf-8", xml_declaration=True).decode("utf-8")
    return BuiltRps(
        xml=xml,
        id_attr=id_attr,
        number=number,
        series=series,
        competence=competence,
    )


def _build_address(recipient, fallback_municipality: str):
    street = str(getattr(recipient, "address_street", "") or "").strip()
    if not street:
        return None
    end = ET.Element(f"{{{ABRASF_NS}}}Endereco")
    _text(end, "Endereco", street[:125])
    number = str(getattr(recipient, "address_number", "") or "S/N").strip() or "S/N"
    _text(end, "Numero", number[:10])
    complement = str(getattr(recipient, "address_complement", "") or "").strip()
    if complement:
        _text(end, "Complemento", complement[:60])
    district = str(getattr(recipient, "address_district", "") or "").strip()
    if district:
        _text(end, "Bairro", district[:60])
    mun = digits_only(getattr(recipient, "municipality_code", "")) or fallback_municipality
    _text(end, "CodigoMunicipio", pad_left(mun, 7))
    uf = str(getattr(recipient, "address_state", "") or "").strip().upper()
    if uf:
        _text(end, "Uf", uf[:2])
    cep = digits_only(getattr(recipient, "address_zip", ""))
    if cep:
        _text(end, "Cep", pad_left(cep, 8))
    return end


def _text(parent, tag: str, value: str):
    element = ET.SubElement(parent, f"{{{ABRASF_NS}}}{tag}")
    element.text = str(value)
    return element
