from dataclasses import dataclass
from datetime import date


class SapUploadError(RuntimeError):
    pass


@dataclass(slots=True)
class SapUploadItem:
    number: str
    customer_invoice: str
    customer_invoice_issue_date: date
    xml_path: str
    pdf_path: str

DEFAULT_SAP_PORTAL_URL = 'https://portallogistica.arcelormittal.com.br/sap/bc/ui5_ui5/SAP/ZBMTM_COLL_PORT/index.html?sap-client=310&sap-language=PT'
