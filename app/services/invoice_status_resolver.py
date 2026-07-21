"""Dimensões de status operacional das NFS-e.

Campos persistidos em ``service_invoices``:

- ``issue_status`` — workflow de emissão:
  - ``Emitida`` — possui NFS-e
  - ``Emissão Pendente`` — tem valor (custo) na planilha SAP, sem NFS-e
  - ``Sem custo SAP`` — ainda não encontrada na planilha SAP
- ``upload_status`` — upload no portal logístico / SAP (Sim, Pendente, Erro, vazio)
- ``payment_status`` — situação de pagamento (Pendente, Pago, vazio)
- ``nfse_number`` — número da NFS-e; quando preenchido, a emissão é ``Emitida``
- ``service_value`` — valor/custo SAP; quando > 0 e sem NFS-e → ``Emissão Pendente``
"""

from __future__ import annotations

UPLOAD_COMPLETED_VALUE = "Sim"
UPLOAD_COMPLETED_TOKEN = "sim"

PAYMENT_PENDING_VALUE = "Pendente"
PAYMENT_PENDING_TOKEN = "pendente"
PAYMENT_PAID_VALUE = "Pago"
PAYMENT_PAID_TOKEN = "pago"

ISSUE_EMITTED_VALUE = "Emitida"
ISSUE_PENDING_VALUE = "Emissão Pendente"
ISSUE_NO_SAP_COST_VALUE = "Sem custo SAP"

# Compatibilidade com código/testes anteriores
ISSUE_COMPLETED_VALUE = ISSUE_EMITTED_VALUE


def normalize_token(value) -> str:
    return str(value or "").strip().lower()


def has_nfse_number(nfse_number) -> bool:
    return bool(str(nfse_number or "").strip())


def has_sap_cost(service_value) -> bool:
    try:
        return float(service_value or 0) > 0
    except (TypeError, ValueError):
        return False


def is_issue_completed(*, nfse_number, issue_status=None, service_value=None) -> bool:
    return has_nfse_number(nfse_number)


def is_issue_pending(*, nfse_number, issue_status=None, service_value=None) -> bool:
    if has_nfse_number(nfse_number):
        return False
    return has_sap_cost(service_value)


def is_issue_without_sap_cost(*, nfse_number, service_value=None) -> bool:
    return not has_nfse_number(nfse_number) and not has_sap_cost(service_value)


def resolve_issue_display(*, nfse_number, service_value=None, issue_status=None) -> str:
    if has_nfse_number(nfse_number):
        return ISSUE_EMITTED_VALUE
    if has_sap_cost(service_value):
        return ISSUE_PENDING_VALUE
    text = str(issue_status or "").strip()
    if text in {ISSUE_EMITTED_VALUE, ISSUE_PENDING_VALUE, ISSUE_NO_SAP_COST_VALUE}:
        return text
    return ISSUE_NO_SAP_COST_VALUE


def resolve_persisted_issue_status(
    *,
    nfse_number,
    service_value=None,
    issue_status=None,
) -> str:
    return resolve_issue_display(
        nfse_number=nfse_number,
        service_value=service_value,
        issue_status=issue_status,
    )


def is_upload_completed(value) -> bool:
    return normalize_token(value) == UPLOAD_COMPLETED_TOKEN


def is_upload_pending(*, nfse_number, upload_status) -> bool:
    return has_nfse_number(nfse_number) and not is_upload_completed(upload_status)


def is_payment_pending(*, nfse_number, payment_status) -> bool:
    return (
        has_nfse_number(nfse_number)
        and normalize_token(payment_status) == PAYMENT_PENDING_TOKEN
    )


def is_payment_paid(*, nfse_number, payment_status) -> bool:
    return (
        has_nfse_number(nfse_number)
        and normalize_token(payment_status) == PAYMENT_PAID_TOKEN
    )


def issue_completed_sql() -> str:
    return "NULLIF(TRIM(nfse_number), '') IS NOT NULL"


def issue_pending_sql() -> str:
    return """
        NULLIF(TRIM(nfse_number), '') IS NULL
        AND COALESCE(service_value, 0) > 0
        """


def issue_no_sap_cost_sql() -> str:
    return """
        NULLIF(TRIM(nfse_number), '') IS NULL
        AND COALESCE(service_value, 0) <= 0
        """


def upload_completed_sql(column: str = "upload_status") -> str:
    return f"LOWER(TRIM(COALESCE({column}, ''))) = '{UPLOAD_COMPLETED_TOKEN}'"


def upload_pending_sql() -> str:
    return f"""
        NULLIF(TRIM(nfse_number), '') IS NOT NULL
        AND NOT ({upload_completed_sql().strip()})
        """


def payment_pending_sql() -> str:
    return f"""
        NULLIF(TRIM(nfse_number), '') IS NOT NULL
        AND LOWER(TRIM(COALESCE(payment_status, ''))) = '{PAYMENT_PENDING_TOKEN}'
        """


def payment_paid_sql() -> str:
    return f"""
        NULLIF(TRIM(nfse_number), '') IS NOT NULL
        AND LOWER(TRIM(COALESCE(payment_status, ''))) = '{PAYMENT_PAID_TOKEN}'
        """
