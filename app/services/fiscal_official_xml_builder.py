from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any

from lxml import etree


class FiscalXmlBuilderError(RuntimeError):
    pass


NFE_NS = "http://www.portalfiscal.inf.br/nfe"
CTE_NS = "http://www.portalfiscal.inf.br/cte"
MDFE_NS = "http://www.portalfiscal.inf.br/mdfe"


def build_official_operation_xml(
    *,
    document_type: str,
    operation: str,
    payload: dict[str, Any],
) -> str:
    doc = _document_type(document_type)
    op = _operation(operation)
    data = payload or {}
    if doc in {"NF-e", "NFC-e"}:
        return _build_nfe(doc, op, data)
    if doc in {"CT-e", "CT-e OS"}:
        return _build_cte(doc, op, data)
    if doc == "MDF-e":
        return _build_mdfe(op, data)
    raise FiscalXmlBuilderError(f"XML oficial nao suportado para {doc}.")


def _build_nfe(document_type: str, operation: str, data: dict[str, Any]) -> str:
    if operation == "status":
        root = _root("consStatServ", NFE_NS, "4.00")
        _child(root, "tpAmb", _tp_amb(data))
        _child(root, "cUF", _required_digits(data, "cuf", size=2))
        _child(root, "xServ", "STATUS")
        return _xml(root)
    if operation == "query":
        root = _root("consSitNFe", NFE_NS, "4.00")
        _child(root, "tpAmb", _tp_amb(data))
        _child(root, "xServ", "CONSULTAR")
        _child(root, "chNFe", _required_digits(data, "access_key", size=44))
        return _xml(root)
    if operation == "inutilize":
        cuf = _required_digits(data, "cuf", size=2)
        year = _required_digits(data, "year", size=2)
        cnpj = _required_digits(data, "issuer_cnpj", size=14)
        model = _model(document_type, data)
        series = _required_int(data, "series")
        start = _required_int(data, "number_start")
        end = _required_int(data, "number_end")
        root = _root("inutNFe", NFE_NS, "4.00")
        inf = etree.SubElement(
            root,
            _tag(NFE_NS, "infInut"),
            Id=f"ID{cuf}{year}{cnpj}{model}{series:03d}{start:09d}{end:09d}",
        )
        _child(inf, "tpAmb", _tp_amb(data))
        _child(inf, "xServ", "INUTILIZAR")
        _child(inf, "cUF", cuf)
        _child(inf, "ano", year)
        _child(inf, "CNPJ", cnpj)
        _child(inf, "mod", model)
        _child(inf, "serie", str(series))
        _child(inf, "nNFIni", str(start))
        _child(inf, "nNFFin", str(end))
        _child(inf, "xJust", _required_text(data, "justification", min_size=15))
        return _xml(root)
    if operation in {"cancel", "event"}:
        event_type = str(data.get("event_type") or "110111")
        description = "Cancelamento" if event_type == "110111" else _required_text(data, "event_description")
        root = _root("envEvento", NFE_NS, "1.00")
        _child(root, "idLote", str(data.get("batch_id") or "1"))
        root.append(
            _nfe_event(
                access_key=_required_digits(data, "access_key", size=44),
                event_type=event_type,
                description=description,
                data=data,
            )
        )
        return _xml(root)
    raise FiscalXmlBuilderError(f"Operacao {operation} nao suportada para {document_type}.")


def _build_cte(document_type: str, operation: str, data: dict[str, Any]) -> str:
    if operation == "status":
        root = _root("consStatServCte", CTE_NS, "4.00")
        _child(root, "tpAmb", _tp_amb(data))
        _child(root, "cUF", _required_digits(data, "cuf", size=2))
        _child(root, "xServ", "STATUS")
        return _xml(root)
    if operation == "query":
        root = _root("consSitCTe", CTE_NS, "4.00")
        _child(root, "tpAmb", _tp_amb(data))
        _child(root, "xServ", "CONSULTAR")
        _child(root, "chCTe", _required_digits(data, "access_key", size=44))
        return _xml(root)
    if operation == "inutilize":
        cuf = _required_digits(data, "cuf", size=2)
        year = _required_digits(data, "year", size=2)
        cnpj = _required_digits(data, "issuer_cnpj", size=14)
        model = "67" if document_type == "CT-e OS" else "57"
        series = _required_int(data, "series")
        start = _required_int(data, "number_start")
        end = _required_int(data, "number_end")
        root = _root("inutCTe", CTE_NS, "4.00")
        inf = etree.SubElement(
            root,
            _tag(CTE_NS, "infInut"),
            Id=f"ID{cuf}{year}{cnpj}{model}{series:03d}{start:09d}{end:09d}",
        )
        _child(inf, "tpAmb", _tp_amb(data))
        _child(inf, "xServ", "INUTILIZAR")
        _child(inf, "cUF", cuf)
        _child(inf, "ano", year)
        _child(inf, "CNPJ", cnpj)
        _child(inf, "mod", model)
        _child(inf, "serie", str(series))
        _child(inf, "nCTIni", str(start))
        _child(inf, "nCTFin", str(end))
        _child(inf, "xJust", _required_text(data, "justification", min_size=15))
        return _xml(root)
    if operation in {"cancel", "event"}:
        event_type = str(data.get("event_type") or "110111")
        description = "Cancelamento" if event_type == "110111" else _required_text(data, "event_description")
        root = _root("envEventoCTe", CTE_NS, "4.00")
        _child(root, "idLote", str(data.get("batch_id") or "1"))
        root.append(
            _cte_event(
                access_key=_required_digits(data, "access_key", size=44),
                event_type=event_type,
                description=description,
                data=data,
            )
        )
        return _xml(root)
    raise FiscalXmlBuilderError(f"Operacao {operation} nao suportada para {document_type}.")


def _build_mdfe(operation: str, data: dict[str, Any]) -> str:
    if operation == "status":
        root = _root("consStatServMDFe", MDFE_NS, "3.00")
        _child(root, "tpAmb", _tp_amb(data))
        _child(root, "cUF", _required_digits(data, "cuf", size=2))
        _child(root, "xServ", "STATUS")
        return _xml(root)
    if operation == "query":
        root = _root("consSitMDFe", MDFE_NS, "3.00")
        _child(root, "tpAmb", _tp_amb(data))
        _child(root, "xServ", "CONSULTAR")
        _child(root, "chMDFe", _required_digits(data, "access_key", size=44))
        return _xml(root)
    if operation == "not_closed":
        root = _root("consMDFeNaoEnc", MDFE_NS, "3.00")
        _child(root, "tpAmb", _tp_amb(data))
        _child(root, "xServ", "CONSULTAR NÃO ENCERRADOS")
        _child(root, "CNPJ", _required_digits(data, "issuer_cnpj", size=14))
        return _xml(root)
    if operation in {"cancel", "close", "event"}:
        event_type = str(data.get("event_type") or ("110112" if operation == "close" else "110111"))
        description = "Encerramento" if event_type == "110112" else "Cancelamento"
        root = _root("envEventoMDFe", MDFE_NS, "3.00")
        _child(root, "idLote", str(data.get("batch_id") or "1"))
        root.append(
            _mdfe_event(
                access_key=_required_digits(data, "access_key", size=44),
                event_type=event_type,
                description=str(data.get("event_description") or description),
                data=data,
            )
        )
        return _xml(root)
    raise FiscalXmlBuilderError(f"Operacao {operation} nao suportada para MDF-e.")


def _nfe_event(*, access_key: str, event_type: str, description: str, data: dict[str, Any]):
    event = _root("evento", NFE_NS, "1.00")
    seq = _required_int(data, "event_sequence", default=1)
    inf = etree.SubElement(event, _tag(NFE_NS, "infEvento"), Id=f"ID{event_type}{access_key}{seq:02d}")
    _common_event_fields(inf, NFE_NS, data, access_key, event_type, seq)
    det = etree.SubElement(inf, _tag(NFE_NS, "detEvento"), versao="1.00")
    _child(det, "descEvento", description)
    if event_type == "110111":
        _child(det, "nProt", _required_text(data, "protocol"))
        _child(det, "xJust", _required_text(data, "justification", min_size=15))
    return event


def _cte_event(*, access_key: str, event_type: str, description: str, data: dict[str, Any]):
    event = _root("eventoCTe", CTE_NS, "4.00")
    seq = _required_int(data, "event_sequence", default=1)
    inf = etree.SubElement(event, _tag(CTE_NS, "infEvento"), Id=f"ID{event_type}{access_key}{seq:02d}")
    _common_event_fields(inf, CTE_NS, data, access_key, event_type, seq, access_key_tag="chCTe")
    det = etree.SubElement(inf, _tag(CTE_NS, "detEvento"), versaoEvento="4.00")
    _child(det, "descEvento", description)
    if event_type == "110111":
        ev = etree.SubElement(det, _tag(CTE_NS, "evCancCTe"))
        _child(ev, "descEvento", "Cancelamento")
        _child(ev, "nProt", _required_text(data, "protocol"))
        _child(ev, "xJust", _required_text(data, "justification", min_size=15))
    return event


def _mdfe_event(*, access_key: str, event_type: str, description: str, data: dict[str, Any]):
    event = _root("eventoMDFe", MDFE_NS, "3.00")
    seq = _required_int(data, "event_sequence", default=1)
    inf = etree.SubElement(event, _tag(MDFE_NS, "infEvento"), Id=f"ID{event_type}{access_key}{seq:02d}")
    _common_event_fields(inf, MDFE_NS, data, access_key, event_type, seq, access_key_tag="chMDFe")
    det = etree.SubElement(inf, _tag(MDFE_NS, "detEvento"), versaoEvento="3.00")
    _child(det, "descEvento", description)
    if event_type == "110111":
        ev = etree.SubElement(det, _tag(MDFE_NS, "evCancMDFe"))
        _child(ev, "descEvento", "Cancelamento")
        _child(ev, "nProt", _required_text(data, "protocol"))
        _child(ev, "xJust", _required_text(data, "justification", min_size=15))
    elif event_type == "110112":
        ev = etree.SubElement(det, _tag(MDFE_NS, "evEncMDFe"))
        _child(ev, "descEvento", "Encerramento")
        _child(ev, "cUF", _required_digits(data, "cuf", size=2))
        _child(ev, "cMun", _required_digits(data, "municipality_code", size=7))
        _child(ev, "dtEnc", _required_text(data, "close_date"))
    return event


def _common_event_fields(
    inf,
    namespace: str,
    data: dict[str, Any],
    access_key: str,
    event_type: str,
    sequence: int,
    *,
    access_key_tag: str = "chNFe",
) -> None:
    _child(inf, "cOrgao", _required_digits(data, "cuf", size=2), namespace)
    _child(inf, "tpAmb", _tp_amb(data), namespace)
    document = _digits(data.get("issuer_cnpj") or data.get("issuer_document") or "")
    tag = "CNPJ" if len(document) == 14 else "CPF"
    if len(document) not in (11, 14):
        raise FiscalXmlBuilderError("issuer_cnpj/issuer_document deve ter 11 ou 14 digitos.")
    _child(inf, tag, document, namespace)
    _child(inf, access_key_tag, access_key, namespace)
    _child(inf, "dhEvento", str(data.get("event_datetime") or datetime.now(UTC).isoformat()), namespace)
    _child(inf, "tpEvento", event_type, namespace)
    _child(inf, "nSeqEvento", str(sequence), namespace)
    _child(inf, "verEvento", str(data.get("event_version") or "1.00"), namespace)


def _root(name: str, namespace: str, version: str):
    return etree.Element(_tag(namespace, name), nsmap={None: namespace}, versao=version)


def _child(parent, name: str, value: Any, namespace: str | None = None):
    ns = namespace or parent.nsmap.get(None)
    node = etree.SubElement(parent, _tag(ns, name))
    node.text = str(value)
    return node


def _xml(root) -> str:
    return etree.tostring(root, encoding="utf-8", xml_declaration=True).decode("utf-8")


def _tag(namespace: str, name: str) -> str:
    return f"{{{namespace}}}{name}"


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
    }
    result = aliases.get(text.upper()) or aliases.get(text)
    if not result:
        raise FiscalXmlBuilderError(f"Documento nao suportado: {value}")
    return result


def _operation(value: str) -> str:
    aliases = {
        "autorizar": "authorize",
        "autorizacao": "authorize",
        "authorize": "authorize",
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
    return aliases.get(str(value or "").strip().lower(), str(value or "").strip().lower())


def _tp_amb(data: dict[str, Any]) -> str:
    text = str(data.get("environment") or data.get("tpAmb") or "homologacao").strip().lower()
    return "1" if text in {"1", "producao", "prod"} else "2"


def _model(document_type: str, data: dict[str, Any]) -> str:
    return str(data.get("model") or ("65" if document_type == "NFC-e" else "55"))


def _required_text(data: dict[str, Any], key: str, min_size: int = 1) -> str:
    text = str(data.get(key) or "").strip()
    if len(text) < min_size:
        raise FiscalXmlBuilderError(f"{key}: obrigatorio com no minimo {min_size} caracteres.")
    return text


def _required_digits(data: dict[str, Any], key: str, *, size: int | None = None) -> str:
    digits = _digits(data.get(key))
    if not digits:
        raise FiscalXmlBuilderError(f"{key}: obrigatorio.")
    if size is not None and len(digits) != size:
        raise FiscalXmlBuilderError(f"{key}: deve conter {size} digitos.")
    return digits


def _required_int(data: dict[str, Any], key: str, default: int | None = None) -> int:
    value = data.get(key, default)
    try:
        return int(value)
    except (TypeError, ValueError):
        raise FiscalXmlBuilderError(f"{key}: numero inteiro obrigatorio.") from None


def _digits(value: Any) -> str:
    return re.sub(r"\D", "", str(value or ""))

