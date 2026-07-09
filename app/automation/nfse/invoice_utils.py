"""Funções puras para agrupamento de notas e identificação a partir de XML."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from xml.etree import ElementTree


def build_date_intervals(invoices, *, max_span_days: int = 30):
    """Agrupa notas em janelas inclusivas de no máximo ``max_span_days`` dias."""
    remaining = sorted(invoices, key=lambda invoice: invoice.issue_date)
    intervals = []
    span = max_span_days - 1
    while remaining:
        start_date = remaining[0].issue_date
        limit = start_date + timedelta(days=span)
        group = [item for item in remaining if item.issue_date <= limit]
        end_date = max(item.issue_date for item in group)
        intervals.append((start_date, end_date, group))
        grouped = {id(item) for item in group}
        remaining = [item for item in remaining if id(item) not in grouped]
    return intervals


def xml_identity(content: bytes):
    try:
        root = ElementTree.fromstring(content)
    except ElementTree.ParseError:
        return None
    info = next(
        (node for node in root.iter() if _local_tag(node.tag).lower() == "infnfse"),
        None,
    )
    if info is None:
        return None
    access_key = re.sub(r"\D", "", info.attrib.get("Id", ""))
    number = _first_text(info, "nNFSe")
    issue_text = _first_text(info, "dhProc", "dhEmi", "dCompet")
    issue_date = None
    if issue_text:
        try:
            issue_date = datetime.fromisoformat(issue_text.replace("Z", "+00:00")).date()
        except ValueError:
            try:
                issue_date = date.fromisoformat(issue_text[:10])
            except ValueError:
                pass
    return {"number": number, "access_key": access_key, "issue_date": issue_date}


def find_invoice(invoices, identity):
    xml_number = normalize_number(identity["number"])
    candidates = [
        invoice for invoice in invoices if normalize_number(invoice.number) == xml_number
    ]
    if not candidates and identity["access_key"]:
        candidates = [
            invoice
            for invoice in invoices
            if key_matches_number(identity["access_key"], invoice.number)
        ]
    if len(candidates) > 1 and identity["issue_date"]:
        dated = [item for item in candidates if item.issue_date == identity["issue_date"]]
        if dated:
            candidates = dated
    return candidates[0] if candidates else None


def key_matches_number(access_key, number):
    """Compara o número informado ao campo nNFSe (13 posições) da chave."""
    key = re.sub(r"\D", "", access_key)
    if len(key) != 50 or not key.isdigit():
        return False
    key_number = key[23:36].lstrip("0")
    requested = re.sub(r"\D", "", str(number)).lstrip("0")
    if not requested:
        return False
    return key_number == requested or key_number.endswith(requested)


def normalize_number(value):
    digits = re.sub(r"\D", "", str(value or ""))
    return digits.lstrip("0") or "0"


def safe_filename(value):
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", str(value)).strip("._") or "nota"


def _local_tag(tag):
    return tag.rsplit("}", 1)[-1]


def _first_text(root, *names):
    wanted = {name.lower() for name in names}
    for node in root.iter():
        if _local_tag(node.tag).lower() in wanted and (node.text or "").strip():
            return node.text.strip()
    return ""
