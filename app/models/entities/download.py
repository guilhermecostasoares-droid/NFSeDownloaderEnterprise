from dataclasses import dataclass
from datetime import date, datetime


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

    upload: bool = False

    status: str = ""

    tempo: float = 0.0

    data_execucao: datetime | None = None

    numero_nfse: str = ""

    chave_acesso: str = ""

    nota_cliente: str = ""

    data_nf_cliente: date | None = None

    arquivo_origem: str = ""

    xml_path: str = ""

    pdf_path: str = ""

    detalhes: str = ""

    upload_status: str = ""

    data_emissao: date | None = None

    # =====================================================

    @property
    def xml_int(self):

        return 1 if self.xml else 0

    # =====================================================

    @property
    def pdf_int(self):

        return 1 if self.pdf else 0

    # =====================================================

    @property
    def upload_int(self):

        return 1 if self.upload else 0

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
            upload=bool(row["upload"]) if "upload" in row.keys() else False,
            status=row["status"],
            tempo=row["tempo"],
            data_execucao=data,
            numero_nfse=row["numero_nfse"] if "numero_nfse" in row.keys() else "",
            chave_acesso=row["chave_acesso"] if "chave_acesso" in row.keys() else "",
            nota_cliente=row["nota_cliente"] if "nota_cliente" in row.keys() else "",
            data_nf_cliente=(
                date.fromisoformat(row["data_nf_cliente"])
                if "data_nf_cliente" in row.keys() and row["data_nf_cliente"]
                else None
            ),
            arquivo_origem=row["arquivo_origem"] if "arquivo_origem" in row.keys() else "",
            xml_path=row["xml_path"] if "xml_path" in row.keys() else "",
            pdf_path=row["pdf_path"] if "pdf_path" in row.keys() else "",
            detalhes=row["detalhes"] if "detalhes" in row.keys() else "",
            upload_status=row["upload_status"] if "upload_status" in row.keys() else "",
            data_emissao=(
                date.fromisoformat(row["data_emissao"])
                if "data_emissao" in row.keys() and row["data_emissao"]
                else None
            ),
        )
