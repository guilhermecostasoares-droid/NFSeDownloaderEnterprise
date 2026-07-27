"""Regras de Status Fiscal AG/RE a partir do cliente operacional."""

from __future__ import annotations

import unicodedata
from typing import Any

ARMAZEM_TSGJML_ALIASES = frozenset(
    {
        "armazem tsgjml",
        "armazem tsg/jml",
        "armazem tsg jml",
        "armazemtsgjml",
    }
)

STATUS_FISCAL_VALUES = ("AG", "RE")
_LEGACY_FISCAL_BLOCKED = frozenset({"bloqueado", "blocked"})
_LEGACY_FISCAL_RELEASED = frozenset({"liberado", "liberada", "released"})


def normalize_client_key(value: Any) -> str:
    text = str(value or "").strip().casefold()
    if not text:
        return ""
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    return " ".join(ascii_text.replace("/", " ").replace("-", " ").split())


def is_armazem_tsgjml(nome_cliente: Any = "", *, cliente_codigo: Any = "", armazem_codes: set[str] | None = None) -> bool:
    """Identifica o cliente de remessa/armazenagem ARMAZEM TSGJML."""
    key = normalize_client_key(nome_cliente)
    compact = key.replace(" ", "")
    if key in ARMAZEM_TSGJML_ALIASES or compact in ARMAZEM_TSGJML_ALIASES:
        return True
    if "armazem" in key and "tsgjml" in compact:
        return True
    codigo = str(cliente_codigo or "").strip()
    if codigo and armazem_codes and codigo in armazem_codes:
        return True
    return False


def status_fiscal_for_cliente(
    nome_cliente: Any = "",
    *,
    cliente_codigo: Any = "",
    armazem_codes: set[str] | None = None,
) -> str:
    """AG = remessa/armazenagem; RE = faturado/venda."""
    if is_armazem_tsgjml(
        nome_cliente,
        cliente_codigo=cliente_codigo,
        armazem_codes=armazem_codes,
    ):
        return "AG"
    return "RE"


def coerce_status_fiscal_ag_re(value: Any, *, fallback: Any = "") -> str:
    """Normaliza StatusFiscal de Lotes Operacionais para AG/RE apenas."""
    for candidate in (value, fallback):
        text = str(candidate or "").strip()
        if not text:
            continue
        upper = text.upper()
        if upper in STATUS_FISCAL_VALUES:
            return upper
        # Bloqueado/Liberado nao sao status fiscal; ignorar e tentar o fallback.
        lowered = text.casefold()
        if lowered in _LEGACY_FISCAL_BLOCKED or lowered in _LEGACY_FISCAL_RELEASED:
            continue
        if "armaz" in lowered or "remessa" in lowered:
            return "AG"
        if "venda" in lowered or "fatur" in lowered:
            return "RE"
        tokens = [
            part.strip(" -_/")
            for part in upper.replace("|", " ").replace(";", " ").split()
            if part.strip(" -_/")
        ]
        for token in tokens:
            if token in STATUS_FISCAL_VALUES:
                return token
    return ""


def legacy_status_fiscal_to_operacional(value: Any) -> str:
    """Mapeia legado Bloqueado/Liberado para StatusOperacional NOK/OK."""
    text = str(value or "").strip().casefold()
    if text in _LEGACY_FISCAL_BLOCKED:
        return "NOK"
    if text in _LEGACY_FISCAL_RELEASED:
        return "OK"
    return ""


def tipo_estoque_label_from_status_fiscal(status_fiscal: Any) -> str:
    """Rotulo legado derivado do Status Fiscal (sem coluna propria)."""
    code = str(status_fiscal or "").strip().upper()
    if code == "AG":
        return "Remessa"
    if code == "RE":
        return "Faturado"
    return ""
