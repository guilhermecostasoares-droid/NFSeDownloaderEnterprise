"""Montagem do XML da DPS (Declaração de Prestação de Serviço) — NFS-e Nacional."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from xml.etree import ElementTree as ET

NFSE_NS = "http://www.sped.fazenda.gov.br/nfse"
ET.register_namespace("", NFSE_NS)


@dataclass(slots=True)
class ProviderConfig:
    cnpj: str
    municipal_registration: str = ""
    name: str = ""
    municipality_code: str = "3136207"
    environment: str = "producao"  # producao | homologacao
    series: str = "1"
    regime_simples: str = "3"  # 1=Não Optante, 2=MEI, 3=ME/EPP
    regime_apuracao_sn: str = "1"
    regime_especial: str = "0"
    aliquota_iss: str = "2.00"
    tot_trib_sn: str = "6.00"
    ver_aplic: str = "Expedire1.0"


@dataclass(slots=True)
class BuiltDps:
    xml: str
    id_dps: str
    n_dps: str
    series: str
    competence: date


def digits_only(value) -> str:
    return re.sub(r"\D", "", str(value or ""))


def format_money(value) -> str:
    return f"{float(value or 0):.2f}"


def pad_left(value: str, width: int, fill: str = "0") -> str:
    text = str(value or "").strip()
    return text.rjust(width, fill)[-width:]


def next_dps_number(last_number: int) -> str:
    """Return 15-digit nDPS starting with 1..9 (XSD TSNumDPS + Id padding)."""
    candidate = max(int(last_number or 0) + 1, 1)
    if candidate >= 10**14:
        if candidate >= 10**15:
            raise ValueError("Sequência de DPS esgotada (máximo 15 dígitos).")
        text = f"{candidate:015d}"
        if text.startswith("0"):
            raise ValueError("Número da DPS inválido.")
        return text
    # Prefixa 1 para satisfazer o pattern [1-9]… e manter 15 dígitos no Id.
    return f"1{candidate:014d}"


def normalize_n_dps(value) -> str:
    raw = digits_only(value)
    if not raw:
        raise ValueError("Número da DPS inválido.")
    if len(raw) == 15 and raw[0] != "0":
        return raw
    return next_dps_number(int(raw) - 1)


def build_dps_id(
    *,
    municipality_code: str,
    cnpj: str,
    series: str,
    n_dps: str,
) -> str:
    c_mun = pad_left(digits_only(municipality_code), 7)
    cnpj_digits = pad_left(digits_only(cnpj), 14)
    serie = pad_left(digits_only(series) or "1", 5)
    n_dps_digits = pad_left(digits_only(n_dps), 15)
    # tpInsc: 1=CPF, 2=CNPJ (padrão NFS-e Nacional)
    return f"DPS{c_mun}2{cnpj_digits}{serie}{n_dps_digits}"


def sao_paulo_now() -> datetime:
    # America/Sao_Paulo fixed offset -03:00 (sem DST desde 2019)
    tz = timezone(timedelta(hours=-3))
    return datetime.now(tz) - timedelta(seconds=5)


def build_dps_xml(
    request,
    provider: ProviderConfig,
    *,
    n_dps: str,
    recipient=None,
    competence: date | None = None,
) -> BuiltDps:
    """Build unsigned DPS XML for a ServiceInvoiceIssueRequest."""
    cnpj = digits_only(provider.cnpj)
    if len(cnpj) != 14:
        raise ValueError("CNPJ do prestador inválido para montagem da DPS.")

    municipality = digits_only(provider.municipality_code) or "3136207"
    series = digits_only(provider.series) or "1"
    n_dps = normalize_n_dps(n_dps)

    id_dps = build_dps_id(
        municipality_code=municipality,
        cnpj=cnpj,
        series=series,
        n_dps=n_dps,
    )
    competence = competence or sao_paulo_now().date()
    dh_emi = sao_paulo_now().strftime("%Y-%m-%dT%H:%M:%S%z")
    dh_emi = f"{dh_emi[:-2]}:{dh_emi[-2:]}"  # -0300 → -03:00
    tp_amb = "2" if str(provider.environment).lower().startswith("homolog") else "1"

    root = ET.Element(f"{{{NFSE_NS}}}DPS", {"versao": "1.00"})
    inf = ET.SubElement(root, f"{{{NFSE_NS}}}infDPS", {"Id": id_dps})

    _text(inf, "tpAmb", tp_amb)
    _text(inf, "dhEmi", dh_emi)
    _text(inf, "verAplic", provider.ver_aplic[:20] or "1.00")
    _text(inf, "serie", pad_left(series, 5))
    _text(inf, "nDPS", n_dps)
    _text(inf, "dCompet", competence.isoformat())
    _text(inf, "tpEmit", "1")
    _text(inf, "cLocEmi", pad_left(municipality, 7))

    prest = ET.SubElement(inf, f"{{{NFSE_NS}}}prest")
    _text(prest, "CNPJ", cnpj)
    im = digits_only(provider.municipal_registration)
    if im:
        _text(prest, "IM", im)
    if provider.name.strip():
        _text(prest, "xNome", provider.name.strip()[:150])
    reg = ET.SubElement(prest, f"{{{NFSE_NS}}}regTrib")
    _text(reg, "opSimpNac", str(provider.regime_simples or "3"))
    if str(provider.regime_simples) == "3":
        _text(reg, "regApTribSN", str(provider.regime_apuracao_sn or "1"))
    _text(reg, "regEspTrib", str(provider.regime_especial or "0"))

    toma = ET.SubElement(inf, f"{{{NFSE_NS}}}toma")
    toma_doc = digits_only(request.customer_document)
    if len(toma_doc) == 11:
        _text(toma, "CPF", toma_doc)
    elif len(toma_doc) == 14:
        _text(toma, "CNPJ", toma_doc)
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
        _text(toma, "IM", toma_im)
    if toma_name:
        _text(toma, "xNome", toma_name[:150])
    elif recipient is None:
        # Nome mínimo quando não há cadastro — SEFIN exige xNome em vários municípios
        _text(toma, "xNome", f"TOMADOR {toma_doc}")

    if recipient is not None:
        end = _build_address(recipient, municipality)
        if end is not None:
            toma.append(end)

    serv = ET.SubElement(inf, f"{{{NFSE_NS}}}serv")
    loc = ET.SubElement(serv, f"{{{NFSE_NS}}}locPrest")
    loc_code = municipality
    if recipient is not None and digits_only(getattr(recipient, "municipality_code", "")):
        loc_code = digits_only(recipient.municipality_code)
    _text(loc, "cLocPrestacao", pad_left(loc_code, 7))

    c_serv = ET.SubElement(serv, f"{{{NFSE_NS}}}cServ")
    national = digits_only(request.national_service)
    municipal = str(request.municipal_service or "").strip()
    if not national:
        raise ValueError(
            f"Serviço nacional ausente para NF {request.customer_invoice}."
        )
    _text(c_serv, "cTribNac", pad_left(national, 6)[-6:])
    description = str(request.description or "").strip()
    if not description:
        raise ValueError(
            f"Descrição do serviço ausente para NF {request.customer_invoice}."
        )
    _text(c_serv, "xDescServ", description[:2000])
    # Código interno do contribuinte (opcional)
    internal = digits_only(municipal) or national
    if internal:
        _text(c_serv, "cIntContrib", internal[:20])

    valores = ET.SubElement(inf, f"{{{NFSE_NS}}}valores")
    v_serv_prest = ET.SubElement(valores, f"{{{NFSE_NS}}}vServPrest")
    _text(v_serv_prest, "vServ", format_money(request.service_value))
    trib = ET.SubElement(valores, f"{{{NFSE_NS}}}trib")
    trib_mun = ET.SubElement(trib, f"{{{NFSE_NS}}}tribMun")
    _text(trib_mun, "tribISSQN", "1")
    _text(trib_mun, "tpRetISSQN", "1")
    if provider.aliquota_iss:
        _text(trib_mun, "pAliq", format_money(provider.aliquota_iss))
    tot = ET.SubElement(trib, f"{{{NFSE_NS}}}totTrib")
    if str(provider.regime_simples) == "3":
        _text(tot, "pTotTribSN", format_money(provider.tot_trib_sn or "6.00"))
    else:
        _text(tot, "indTotTrib", "0")

    xml = ET.tostring(root, encoding="utf-8", xml_declaration=True).decode("utf-8")
    return BuiltDps(
        xml=xml,
        id_dps=id_dps,
        n_dps=n_dps,
        series=pad_left(series, 5),
        competence=competence,
    )


def _build_address(recipient, fallback_municipality: str):
    street = str(getattr(recipient, "address_street", "") or "").strip()
    if not street:
        return None
    end = ET.Element(f"{{{NFSE_NS}}}end")
    end_nac = ET.SubElement(end, f"{{{NFSE_NS}}}endNac")
    mun = digits_only(getattr(recipient, "municipality_code", "")) or fallback_municipality
    _text(end_nac, "cMun", pad_left(mun, 7))
    cep = digits_only(getattr(recipient, "address_zip", ""))
    if cep:
        _text(end_nac, "CEP", pad_left(cep, 8))
    _text(end, "xLgr", street[:255])
    number = str(getattr(recipient, "address_number", "") or "S/N").strip() or "S/N"
    _text(end, "nro", number[:60])
    complement = str(getattr(recipient, "address_complement", "") or "").strip()
    if complement:
        _text(end, "xCpl", complement[:156])
    district = str(getattr(recipient, "address_district", "") or "").strip()
    if district:
        _text(end, "xBairro", district[:60])
    return end


def _text(parent, tag: str, value: str):
    element = ET.SubElement(parent, f"{{{NFSE_NS}}}{tag}")
    element.text = str(value)
    return element
