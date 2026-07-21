from datetime import date

from app.models import InvoiceRequest
from app.models.entities.service_invoice_record import ServiceInvoiceRecord
from app.services.invoice_request_builder import (
    issue_eligibility_summary,
    record_to_invoice_request,
    record_to_issue_request,
    records_to_invoice_requests,
    records_to_issue_requests,
)


def test_record_to_invoice_request_builds_download_queue_item():
    record = ServiceInvoiceRecord(
        nfse_number="123",
        issue_date=date(2026, 1, 15),
        nfse_access_key="chave",
        customer_invoice="NF-1",
        customer_invoice_issue_date=date(2026, 1, 10),
        source_row=4,
    )

    invoice = record_to_invoice_request(record)

    assert invoice == InvoiceRequest(
        number="123",
        source_row=4,
        issue_date=date(2026, 1, 15),
        access_key="chave",
        customer_invoice="NF-1",
        customer_invoice_issue_date=date(2026, 1, 10),
    )


def test_record_to_invoice_request_skips_incomplete_rows():
    record = ServiceInvoiceRecord(customer_invoice="NF-1")

    assert record_to_invoice_request(record) is None


def test_records_to_invoice_requests_filters_only_downloadable_rows():
    records = [
        ServiceInvoiceRecord(
            nfse_number="1",
            issue_date=date(2026, 1, 1),
        ),
        ServiceInvoiceRecord(customer_invoice="sem-nfse"),
        ServiceInvoiceRecord(
            nfse_number="2",
            issue_date=date(2026, 1, 2),
        ),
    ]

    invoices = records_to_invoice_requests(records)

    assert len(invoices) == 2
    assert [invoice.number for invoice in invoices] == ["1", "2"]


def test_record_to_issue_request_builds_emission_queue_item():
    record = ServiceInvoiceRecord(
        customer_invoice="2051949",
        customer_document="17284751004805",
        municipal_service="16.02",
        national_service="160201",
        service_value=894.25,
        transport_code="6102555395",
        description="NOTA FISCAL REFERENTE...",
        source_row=10,
    )

    request = record_to_issue_request(record)

    assert request is not None
    assert request.customer_invoice == "2051949"
    assert request.municipal_service == "16.02"
    assert request.service_value == 894.25


def test_record_to_issue_request_skips_emitted_or_incomplete():
    assert (
        record_to_issue_request(
            ServiceInvoiceRecord(
                customer_invoice="1",
                nfse_number="100",
                service_value=10,
                customer_document="1",
                municipal_service="16.02",
                national_service="160201",
                description="x",
            )
        )
        is None
    )
    assert (
        record_to_issue_request(
            ServiceInvoiceRecord(
                customer_invoice="2",
                service_value=0,
                customer_document="1",
                municipal_service="16.02",
                national_service="160201",
                description="x",
            )
        )
        is None
    )
    assert (
        record_to_issue_request(
            ServiceInvoiceRecord(
                customer_invoice="3",
                service_value=10,
                customer_document="",
                municipal_service="16.02",
                national_service="160201",
                description="x",
            )
        )
        is None
    )


def test_issue_eligibility_summary_counts_reasons():
    records = [
        ServiceInvoiceRecord(customer_invoice="1", nfse_number="10"),
        ServiceInvoiceRecord(customer_invoice="2", service_value=0),
        ServiceInvoiceRecord(
            customer_invoice="3",
            service_value=10,
            customer_document="",
            municipal_service="16.02",
            national_service="160201",
            description="x",
        ),
        ServiceInvoiceRecord(
            customer_invoice="4",
            service_value=10,
            customer_document="1",
            municipal_service="16.02",
            national_service="160201",
            description="x",
        ),
    ]

    summary = issue_eligibility_summary(records)

    assert summary == {
        "total": 4,
        "eligible": 1,
        "already_emitted": 1,
        "without_sap_cost": 1,
        "incomplete": 1,
    }


def test_records_to_issue_requests_filters_eligible_only():
    records = [
        ServiceInvoiceRecord(
            customer_invoice="4",
            service_value=10,
            customer_document="1",
            municipal_service="16.02",
            national_service="160201",
            description="x",
        ),
        ServiceInvoiceRecord(customer_invoice="2", service_value=0),
    ]

    assert len(records_to_issue_requests(records)) == 1
