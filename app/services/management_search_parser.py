"""Parse and apply list-based search terms for the management page."""

from __future__ import annotations

import re

SEARCHABLE_TEXT_COLUMNS = (
    "customer_name",
    "customer_document",
    "customer_invoice",
    "nfse_number",
    "nfse_access_key",
    "transport_code",
    "vehicle_plate",
    "management_group",
    "management_tag",
)

NUMERIC_SEARCH_COLUMNS = (
    "customer_invoice",
    "nfse_number",
    "transport_code",
)

_STRUCTURAL_SEPARATORS = re.compile(r"[,;\n\r\t]+")
_MULTI_SPACE_SEPARATORS = re.compile(r"\s{2,}")


def parse_search_terms(text: str) -> list[str]:
    """Split pasted or typed search input into distinct terms."""
    text = (text or "").strip()
    if not text:
        return []

    if _STRUCTURAL_SEPARATORS.search(text):
        segments = _STRUCTURAL_SEPARATORS.split(text)
    elif _MULTI_SPACE_SEPARATORS.search(text):
        segments = _MULTI_SPACE_SEPARATORS.split(text)
    elif " " in text and _is_space_separated_numeric_list(text):
        segments = text.split()
    else:
        return [text]

    terms: list[str] = []
    for segment in segments:
        segment = segment.strip()
        if not segment:
            continue
        if _MULTI_SPACE_SEPARATORS.search(segment):
            subparts = _MULTI_SPACE_SEPARATORS.split(segment)
        elif " " in segment and _is_space_separated_numeric_list(segment):
            subparts = segment.split()
        else:
            subparts = [segment]
        for part in subparts:
            normalized = part.strip()
            if normalized:
                terms.append(normalized)
    return terms


def append_search_terms_filter(
    where: list[str],
    parameters: list,
    search_terms: list[str],
) -> None:
    """Append OR-based search clauses for one or more terms."""
    terms = [term.strip() for term in (search_terms or []) if str(term or "").strip()]
    if not terms:
        return

    if len(terms) == 1:
        _append_single_term_filter(where, parameters, terms[0])
        return

    term_clauses = []
    for term in terms:
        clause, clause_params = _term_match_clause(term, multi_term=True)
        term_clauses.append(clause)
        parameters.extend(clause_params)
    where.append("(" + " OR ".join(term_clauses) + ")")


def _append_single_term_filter(where: list[str], parameters: list, term: str) -> None:
    like = f"%{term}%"
    columns = SEARCHABLE_TEXT_COLUMNS
    clause = " OR ".join(f"{column} LIKE ?" for column in columns)
    where.append(f"({clause})")
    parameters.extend([like] * len(columns))


def _term_match_clause(term: str, *, multi_term: bool) -> tuple[str, list]:
    if multi_term and is_numeric_search_term(term):
        normalized = normalize_numeric_term(term)
        if not normalized:
            return "(0)", []
        comparisons = " OR ".join(
            f"CAST(NULLIF(TRIM({column}), '') AS INTEGER) = ?"
            for column in NUMERIC_SEARCH_COLUMNS
        )
        return f"({comparisons})", [int(normalized)] * len(NUMERIC_SEARCH_COLUMNS)

    like = f"%{term}%"
    columns = SEARCHABLE_TEXT_COLUMNS
    clause = " OR ".join(f"{column} LIKE ?" for column in columns)
    return f"({clause})", [like] * len(columns)


def is_numeric_search_term(term: str) -> bool:
    digits = "".join(char for char in str(term or "") if char.isdigit())
    if not digits:
        return False
    stripped = str(term or "").strip()
    allowed = set("0123456789.-+ ")
    return all(char in allowed for char in stripped)


def normalize_numeric_term(term: str) -> str:
    digits = "".join(char for char in str(term or "") if char.isdigit())
    if not digits:
        return ""
    return str(int(digits))


def _is_space_separated_numeric_list(text: str) -> bool:
    parts = [part.strip() for part in text.split() if part.strip()]
    return bool(parts) and all(is_numeric_search_term(part) for part in parts)
