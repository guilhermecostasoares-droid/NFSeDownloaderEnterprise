from __future__ import annotations

from typing import Any
from uuid import uuid4

COMPANY_ID_PREFIX = "cmp"
BRANCH_ID_PREFIX = "br"
CNPJ_LENGTH = 14
CNPJ_ROOT_LENGTH = 8
CNPJ_PREFIX_FALLBACK_LENGTH = 5


def generate_company_id() -> str:
    return _opaque_id(COMPANY_ID_PREFIX)


def generate_branch_id() -> str:
    return _opaque_id(BRANCH_ID_PREFIX)


def digits_only(value: Any) -> str:
    return "".join(char for char in str(value or "").strip() if char.isdigit())


def cnpj_root(value: Any) -> str:
    digits = digits_only(value)
    if len(digits) >= CNPJ_ROOT_LENGTH:
        return digits[:CNPJ_ROOT_LENGTH]
    if len(digits) >= CNPJ_PREFIX_FALLBACK_LENGTH:
        return digits[:CNPJ_PREFIX_FALLBACK_LENGTH]
    return ""


def cnpj_branch_order(value: Any) -> str:
    digits = digits_only(value)
    if len(digits) < CNPJ_LENGTH:
        return ""
    return digits[8:12]


def cnpj_prefix_fallback(value: Any) -> str:
    digits = digits_only(value)
    if len(digits) < CNPJ_PREFIX_FALLBACK_LENGTH:
        return ""
    return digits[:CNPJ_PREFIX_FALLBACK_LENGTH]


def documents_share_company_root(left: Any, right: Any) -> bool:
    left_digits = digits_only(left)
    right_digits = digits_only(right)
    if len(left_digits) >= CNPJ_ROOT_LENGTH and len(right_digits) >= CNPJ_ROOT_LENGTH:
        return left_digits[:CNPJ_ROOT_LENGTH] == right_digits[:CNPJ_ROOT_LENGTH]
    left_prefix = cnpj_prefix_fallback(left_digits)
    right_prefix = cnpj_prefix_fallback(right_digits)
    return bool(left_prefix and right_prefix and left_prefix == right_prefix)


def _opaque_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:16]}"
