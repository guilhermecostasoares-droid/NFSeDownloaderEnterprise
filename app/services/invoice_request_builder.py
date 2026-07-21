"""Converte registros da gestão em filas de download ou emissão."""

from __future__ import annotations

from app.models import InvoiceRequest
from app.models.entities.service_invoice_issue_request import ServiceInvoiceIssueRequest
from app.services.invoice_status_resolver import has_nfse_number, has_sap_cost


def record_to_invoice_request(record) -> InvoiceRequest | None:
    number = str(record.nfse_number or "").strip()
    issue_date = record.issue_date
    if not number or issue_date is None:
        return None
    return InvoiceRequest(
        number=number,
        source_row=record.source_row or 0,
        issue_date=issue_date,
        access_key=str(record.nfse_access_key or "").strip(),
        customer_invoice=str(record.customer_invoice or "").strip(),
        customer_invoice_issue_date=record.customer_invoice_issue_date,
    )


def records_to_invoice_requests(records) -> list[InvoiceRequest]:
    invoices = []
    for record in records:
        invoice = record_to_invoice_request(record)
        if invoice is not None:
            invoices.append(invoice)
    return invoices


def record_to_issue_request(record) -> ServiceInvoiceIssueRequest | None:
    """Build municipal/national emission request from a management record."""
    customer_invoice = str(record.customer_invoice or "").strip()
    if not customer_invoice:
        return None
    if has_nfse_number(record.nfse_number):
        return None
    if not has_sap_cost(record.service_value):
        return None

    customer_document = str(record.customer_document or "").strip()
    municipal_service = str(record.municipal_service or "").strip()
    national_service = str(record.national_service or "").strip()
    description = str(record.description or "").strip()
    if not all([customer_document, municipal_service, national_service, description]):
        return None

    return ServiceInvoiceIssueRequest(
        source_row=int(record.source_row or 0),
        customer_invoice=customer_invoice,
        customer_document=customer_document,
        municipal_service=municipal_service,
        national_service=national_service,
        service_value=float(record.service_value or 0),
        transport_code=str(record.transport_code or "").strip(),
        description=description,
        related_nfse="",
        nf_key=str(record.nfse_access_key or "").strip(),
    )


def records_to_issue_requests(records) -> list[ServiceInvoiceIssueRequest]:
    requests = []
    for record in records:
        request = record_to_issue_request(record)
        if request is not None:
            requests.append(request)
    return requests


def issue_eligibility_summary(records) -> dict[str, int]:
    """Count why filtered records can or cannot be emitted."""
    total = len(records)
    eligible = 0
    already_emitted = 0
    without_sap_cost = 0
    incomplete = 0
    for record in records:
        if has_nfse_number(record.nfse_number):
            already_emitted += 1
            continue
        if not has_sap_cost(record.service_value):
            without_sap_cost += 1
            continue
        if record_to_issue_request(record) is None:
            incomplete += 1
            continue
        eligible += 1
    return {
        "total": total,
        "eligible": eligible,
        "already_emitted": already_emitted,
        "without_sap_cost": without_sap_cost,
        "incomplete": incomplete,
    }
