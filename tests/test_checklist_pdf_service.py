from pathlib import Path
from tempfile import TemporaryDirectory

from app.services.appsheet.checklists_operacionais import CHECKLIST_ENTRADA_TABLE
from app.services.checklist_pdf_service import ChecklistPdfService


def test_export_transport_checklist_pdf_creates_archive_file():
    with TemporaryDirectory() as tmp:
        service = ChecklistPdfService({"checklist_pdf": {"output_dir": tmp}})

        path = service.export_transport_checklist(
            {
                "TipoOperacao": "Carregamento",
                "NumeroTransporte": "TR-100",
                "MotoristaId": "Carlos",
                "VeiculoCavaloId": "RFG5H04",
                "VeiculoCarreta1Id": "HIJ4606",
                "PesoPrevisto": "35454",
            },
            invoices=[
                {
                    "Numero": "2042754",
                    "Material": "182262",
                    "Descricao": "FM 11,00",
                    "PesoBruto": "2142",
                    "Volumes": "1",
                    "DestinatarioNome": "BBA CONTAGEM",
                }
            ],
            lots=[
                {
                    "Numero": "2042754",
                    "Lote": "O496004009",
                    "Desc.Material": "FM 11,00",
                    "Peso Corrigido": "2142",
                    "Cliente": "BBA CONTAGEM",
                }
            ],
        )

        pdf = Path(path)
        assert pdf.exists()
        assert pdf.read_bytes()[:4] == b"%PDF"


def test_export_operational_checklist_pdf_creates_archive_file():
    with TemporaryDirectory() as tmp:
        service = ChecklistPdfService({"checklist_pdf": {"output_dir": tmp}})

        path = service.export_operational_checklist(
            CHECKLIST_ENTRADA_TABLE,
            {
                "ChecklistEntradaId": "ENT-1",
                "TransporteId": "TR-200",
                "DataHora": "20/07/2026 10:00",
                "Responsavel": "Joao",
                "ResultadoGeral": "Aprovado",
                "Item01": "S",
                "Item02": "S",
                "Item07": "NA",
                "FotosObrigatorias": "Nao se aplica",
            },
            transport={"NumeroTransporte": "TR-200", "MotoristaId": "Carlos"},
        )

        pdf = Path(path)
        assert pdf.exists()
        assert pdf.read_bytes()[:4] == b"%PDF"
