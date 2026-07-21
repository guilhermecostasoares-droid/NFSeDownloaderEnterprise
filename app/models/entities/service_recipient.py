from dataclasses import dataclass
from datetime import datetime


@dataclass(slots=True)
class ServiceRecipient:
    """Tomador de serviço cadastrado para emissão e gestão de NFS-e."""

    id: int | None = None
    code: str = ""
    document: str = ""
    municipal_registration: str = ""
    name: str = ""
    address_street: str = ""
    address_number: str = ""
    address_complement: str = ""
    address_district: str = ""
    address_city: str = ""
    address_state: str = ""
    address_zip: str = ""
    municipality_code: str = ""
    created_at: datetime | None = None
    updated_at: datetime | None = None

    @classmethod
    def from_row(cls, row):
        return cls(
            id=row["id"],
            code=row["code"] or "",
            document=row["document"] or "",
            municipal_registration=row["municipal_registration"] or "",
            name=row["name"] or "",
            address_street=row["address_street"] or "",
            address_number=row["address_number"] or "",
            address_complement=row["address_complement"] or "",
            address_district=row["address_district"] or "",
            address_city=row["address_city"] or "",
            address_state=row["address_state"] or "",
            address_zip=row["address_zip"] or "",
            municipality_code=row["municipality_code"] or "",
            created_at=cls._parse_datetime(row["created_at"]),
            updated_at=cls._parse_datetime(row["updated_at"]),
        )

    @staticmethod
    def _parse_datetime(value):
        if not value:
            return None
        try:
            return datetime.fromisoformat(str(value))
        except ValueError:
            return None
