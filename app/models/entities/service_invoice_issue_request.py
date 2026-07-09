from dataclasses import dataclass


@dataclass(slots=True, frozen=True)
class ServiceInvoiceIssueRequest:
    """Linha de emissão de NFS-e importada da planilha."""

    source_row: int
    customer_invoice: str
    customer_document: str
    municipal_service: str
    national_service: str
    service_value: float
    transport_code: str
    description: str
    status: str = ""
    related_nfse: str = ""
    nf_key: str = ""
