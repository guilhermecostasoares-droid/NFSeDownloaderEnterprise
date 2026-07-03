from dataclasses import dataclass
from datetime import datetime


@dataclass(slots=True)
class Download:
    """
    Modelo de Download.

    Representa um registro da tabela downloads.
    """

    id: int | None = None

    municipio: str = ""

    xml: bool = False

    pdf: bool = False

    status: str = ""

    tempo: float = 0.0

    data_execucao: datetime | None = None

    # =====================================================

    @property
    def xml_int(self):

        return 1 if self.xml else 0

    # =====================================================

    @property
    def pdf_int(self):

        return 1 if self.pdf else 0

    # =====================================================

    @classmethod
    def from_row(cls, row):

        data = row["data_execucao"]

        if isinstance(data, str):
            try:
                data = datetime.fromisoformat(data)
            except ValueError:
                pass

        return cls(
            id=row["id"],
            municipio=row["municipio"],
            xml=bool(row["xml"]),
            pdf=bool(row["pdf"]),
            status=row["status"],
            tempo=row["tempo"],
            data_execucao=data,
        )