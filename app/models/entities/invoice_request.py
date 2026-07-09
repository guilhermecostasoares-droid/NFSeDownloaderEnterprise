from dataclasses import dataclass
from datetime import date


@dataclass(slots=True, frozen=True)
class InvoiceRequest:
    """Uma NFS-e lida da planilha de entrada."""

    number: str
    source_row: int
    issue_date: date
    access_key: str = ""
    municipality: str = ""
    customer_invoice: str = ""
    customer_invoice_issue_date: date | None = None
