from dataclasses import dataclass
from datetime import date, datetime


@dataclass(slots=True)
class ServiceInvoiceRecord:
    """Registro interno para gestão de NF cliente x NFS-e de serviço."""

    id: int | None = None
    customer_invoice: str = ""
    customer_document: str = ""
    municipal_service: str = ""
    national_service: str = ""
    service_value: float = 0.0
    transport_code: str = ""
    description: str = ""
    source_row: int | None = None
    source_file: str = ""
    nfse_number: str = ""
    nfse_access_key: str = ""
    verification_code: str = ""
    issue_date: date | None = None
    customer_invoice_issue_date: date | None = None
    competence: str = ""
    provider_document: str = ""
    provider_name: str = ""
    customer_name: str = ""
    issue_status: str = "Pendente"
    issue_details: str = ""
    net_value: float = 0.0
    iss_value: float = 0.0
    center: str = ""
    vehicle_plate: str = ""
    model: str = ""
    management_group: str = ""
    management_tag: str = ""
    source_kind: str = ""
    xml_path: str = ""
    pdf_path: str = ""
    upload_status: str = ""
    payment_status: str = ""
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @classmethod
    def from_row(cls, row):
        return cls(
            id=row["id"],
            customer_invoice=row["customer_invoice"] or "",
            customer_document=row["customer_document"] or "",
            municipal_service=row["municipal_service"] or "",
            national_service=row["national_service"] or "",
            service_value=float(row["service_value"] or 0),
            transport_code=row["transport_code"] or "",
            description=row["description"] or "",
            source_row=row["source_row"],
            source_file=row["source_file"] or "",
            nfse_number=row["nfse_number"] or "",
            nfse_access_key=row["nfse_access_key"] if "nfse_access_key" in row.keys() else "",
            verification_code=row["verification_code"] if "verification_code" in row.keys() else "",
            issue_date=cls._parse_date(row["issue_date"]) if "issue_date" in row.keys() else None,
            customer_invoice_issue_date=cls._parse_date(row["customer_invoice_issue_date"]) if "customer_invoice_issue_date" in row.keys() else None,
            competence=row["competence"] if "competence" in row.keys() else "",
            provider_document=row["provider_document"] if "provider_document" in row.keys() else "",
            provider_name=row["provider_name"] if "provider_name" in row.keys() else "",
            customer_name=row["customer_name"] if "customer_name" in row.keys() else "",
            issue_status=row["issue_status"] or "",
            issue_details=row["issue_details"] or "",
            net_value=float(row["net_value"] if "net_value" in row.keys() and row["net_value"] else 0),
            iss_value=float(row["iss_value"] if "iss_value" in row.keys() and row["iss_value"] else 0),
            center=row["center"] if "center" in row.keys() else "",
            vehicle_plate=row["vehicle_plate"] if "vehicle_plate" in row.keys() else "",
            model=row["model"] if "model" in row.keys() else "",
            management_group=row["management_group"] if "management_group" in row.keys() else "",
            management_tag=row["management_tag"] if "management_tag" in row.keys() else "",
            source_kind=row["source_kind"] if "source_kind" in row.keys() else "",
            xml_path=row["xml_path"] or "",
            pdf_path=row["pdf_path"] or "",
            upload_status=row["upload_status"] or "",
            payment_status=row["payment_status"] if "payment_status" in row.keys() else "",
            created_at=cls._parse_datetime(row["created_at"]),
            updated_at=cls._parse_datetime(row["updated_at"]),
        )

    @staticmethod
    def _parse_datetime(value):
        if not value:
            return None
        if isinstance(value, datetime):
            return value
        text = str(value)
        try:
            return datetime.fromisoformat(text.replace("-03:00", ""))
        except ValueError:
            try:
                return datetime.strptime(text[:19], "%Y-%m-%dT%H:%M:%S")
            except ValueError:
                return None

    @staticmethod
    def _parse_date(value):
        if not value:
            return None
        if isinstance(value, date):
            return value
        text = str(value)
        try:
            return datetime.fromisoformat(text.replace("-03:00", "")).date()
        except ValueError:
            try:
                return datetime.strptime(text[:10], "%Y-%m-%d").date()
            except ValueError:
                return None
