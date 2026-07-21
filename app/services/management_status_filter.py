"""Filtros de status operacional da gestão de NFS-e.

Seleções múltiplas são combinadas com AND: todos os critérios escolhidos devem
ser satisfeitos ao mesmo tempo (ex.: upload pendente + pagamento pendente).
"""

from __future__ import annotations

from app.services.invoice_status_resolver import (
    issue_completed_sql,
    issue_no_sap_cost_sql,
    issue_pending_sql,
    payment_paid_sql,
    payment_pending_sql,
    upload_completed_sql,
    upload_pending_sql,
)

STATUS_FILTER_OPTIONS = [
    ("todos", "Todos"),
    ("emissao_pendente", "Emissão Pendente"),
    ("emissao_emitida", "Emitida"),
    ("sem_custo_sap", "Sem custo SAP"),
    ("pendente_arquivos", "Pendente de arquivos"),
    ("sem_xml", "Sem XML"),
    ("sem_pdf", "Sem PDF"),
    ("sem_nfse", "Sem NFS-e"),
    ("upload_pendente", "Upload pendente"),
    ("upload_concluido", "Upload concluído"),
    ("com_erro", "Com erro"),
    ("pagamento_pendente", "Pagamento pendente"),
    ("pagamento_pago", "Pago"),
]

STATUS_FILTER_LABELS = {key: label for key, label in STATUS_FILTER_OPTIONS}


def normalize_status_keys(status) -> list[str]:
    if status is None:
        return []

    if isinstance(status, str):
        items = [part.strip() for part in status.split(",")]
    else:
        items = list(status)

    keys = []
    seen = set()
    for item in items:
        key = str(item or "").strip().lower()
        if key == "emissao_concluida":
            key = "emissao_emitida"
        if not key or key == "todos" or key in seen:
            continue
        seen.add(key)
        keys.append(key)
    return keys


def status_condition(key: str) -> str | None:
    if key == "emissao_pendente":
        return issue_pending_sql()

    if key in {"emissao_emitida", "emissao_concluida"}:
        return issue_completed_sql()

    if key == "sem_custo_sap":
        return issue_no_sap_cost_sql()

    if key == "pendente_arquivos":
        return """
            NULLIF(TRIM(nfse_number), '') IS NOT NULL
            AND (
                NULLIF(TRIM(xml_path), '') IS NULL
                OR NULLIF(TRIM(pdf_path), '') IS NULL
            )
            """

    if key == "sem_xml":
        return "NULLIF(TRIM(xml_path), '') IS NULL"

    if key == "sem_pdf":
        return "NULLIF(TRIM(pdf_path), '') IS NULL"

    if key == "sem_nfse":
        return "NULLIF(TRIM(nfse_number), '') IS NULL"

    if key == "upload_pendente":
        return upload_pending_sql()

    if key == "upload_concluido":
        return upload_completed_sql()

    if key == "com_erro":
        return """
            (
                LOWER(TRIM(COALESCE(issue_status, ''))) LIKE '%erro%'
                OR LOWER(TRIM(COALESCE(upload_status, ''))) = 'erro'
            )
            """

    if key == "pagamento_pendente":
        return payment_pending_sql()

    if key == "pagamento_pago":
        return payment_paid_sql()

    return None


def append_status_filter(where: list[str], status) -> None:
    keys = normalize_status_keys(status)
    if not keys:
        return

    conditions = []
    for key in keys:
        condition = status_condition(key)
        if condition:
            conditions.append(f"({condition.strip()})")

    if conditions:
        where.append(f"({' AND '.join(conditions)})")
