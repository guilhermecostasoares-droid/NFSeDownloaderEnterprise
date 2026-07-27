"""Normalizacao de codigos numericos SAP (Material, NF, etc.)."""

from __future__ import annotations

import re
from typing import Any

_THOUSANDS_RE = re.compile(r"^\d{1,3}(\.\d{3})+(,\d+)?$")


def normalize_numeric_code(value: Any) -> str:
    """Converte Material/NF/Cliente SAP para numero inteiro sem zeros a esquerda.

    Exemplos:
    - "000000000000101574" -> "101574"
    - "002067301" -> "2067301"
    - 155676.0 -> "155676"
    - "2.043" (milhar BR) -> "2043"
    """
    if value in (None, ""):
        return ""
    if isinstance(value, bool):
        return ""
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if value != value:  # NaN
            return ""
        return str(int(value))

    text = str(value).strip().replace(" ", "")
    if not text:
        return ""

    if _THOUSANDS_RE.fullmatch(text):
        text = text.replace(".", "")
        if "," in text:
            text = text.split(",", 1)[0]
        return text.lstrip("0") or "0"

    if "," in text and "." not in text:
        text = text.replace(",", ".")

    if re.fullmatch(r"\d+(\.\d+)?", text):
        return str(int(float(text)))

    digits = "".join(char for char in text if char.isdigit())
    if not digits:
        return ""
    return digits.lstrip("0") or "0"
