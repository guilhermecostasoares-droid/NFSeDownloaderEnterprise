"""Testes da importacao SAP de lotes (planilha Registros)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from openpyxl import Workbook

from app.services.appsheet.lotes_operacionais import make_lote_nota_fiscal_id
from app.services.sap_lotes_spreadsheet_import_service import (
    SapLotesSpreadsheetImportService,
)


class _FakeTerminalService:
    def __init__(self):
        self.tables: dict[str, list[dict]] = {
            "Lotes Operacionais": [],
            "Transportes do Lote": [],
            "Notas Fiscais": [],
            "Notas Fiscais do Lote": [],
            "Transportes": [],
            "Eventos do Lote": [],
            "Clientes": [],
        }

    def fetch_rows(self, table_name: str, limit=None, **_kwargs):
        rows = list(self.tables.get(table_name, []))
        if limit is not None:
            return rows[: int(limit)]
        return rows

    def add_rows(self, table_name: str, rows):
        bucket = self.tables.setdefault(table_name, [])
        for row in rows:
            bucket.append(dict(row))
        return list(rows)

    def edit_rows(self, table_name: str, rows):
        bucket = self.tables.setdefault(table_name, [])
        key_column = {
            "Lotes Operacionais": "Lote",
            "Transportes do Lote": "LoteTransporteId",
            "Notas Fiscais": "NotaFiscalId",
            "Notas Fiscais do Lote": "LoteNotaFiscalId",
        }.get(table_name)
        for row in rows:
            if not key_column:
                bucket.append(dict(row))
                continue
            key = str(row.get(key_column) or "").strip().casefold()
            updated = False
            for index, current in enumerate(bucket):
                if str(current.get(key_column) or "").strip().casefold() == key:
                    bucket[index] = dict(row)
                    updated = True
                    break
            if not updated:
                bucket.append(dict(row))
        return list(rows)


def _write_sample_workbook(path: Path) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "Exportacao SAPUI5"
    ws.append(
        [
            "Número NF",
            "Data NF",
            "Documento",
            "Remessa",
            "Unidade de Origem",
            "Terminal Origem",
            "Transporte",
            "Placa Veículo",
            "Tipo NF",
            "Bloqueado",
            "Motivo Bloqueio",
            "Material",
            "Status Nf",
            "Desc.Material",
            "Lote",
            "Quantidade",
            "UM",
            "Cliente",
            "Nome Cliente",
            "Cidade do Cliente",
            "Data Recebimento",
            "Data Expedição",
            "Zret",
        ]
    )
    ws.append(
        [
            "002054297",
            "2026-06-01",
            "0116019508",
            "0861070990",
            "9840",
            None,
            "6102561865",
            "GKU-1977",
            "AG",
            0,
            None,
            "000000000000155676",
            "RECEBIDA",
            "FM 12,70",
            "O705414034",
            2182.0,
            "KG",
            "0001071465",
            "TRANSPORTES SAO GERALDO LTDA",
            "JOAO MONLEVADE",
            None,
            None,
            None,
        ]
    )
    ws.append(
        [
            "002054297",
            "2026-06-01",
            "0116019508",
            "0861070990",
            "9840",
            None,
            "6102561865",
            "GKU-1977",
            "AG",
            0,
            None,
            "000000000000155676",
            "RECEBIDA",
            "FM 12,70",
            "O705414036",
            2179.0,
            "KG",
            "0001071465",
            "TRANSPORTES SAO GERALDO LTDA",
            "JOAO MONLEVADE",
            None,
            None,
            None,
        ]
    )
    wb.save(path)


def _write_multi_nf_workbook(path: Path) -> None:
    """Mesmo lote com duas NFs (historico fiscal); Data NF maior deve prevalecer no lote."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Exportacao SAPUI5"
    ws.append(
        [
            "Número NF",
            "Data NF",
            "Documento",
            "Remessa",
            "Unidade de Origem",
            "Terminal Origem",
            "Transporte",
            "Placa Veículo",
            "Tipo NF",
            "Bloqueado",
            "Motivo Bloqueio",
            "Material",
            "Status Nf",
            "Desc.Material",
            "Lote",
            "Quantidade",
            "UM",
            "Cliente",
            "Nome Cliente",
            "Cidade do Cliente",
            "Data Recebimento",
            "Data Expedição",
            "Zret",
        ]
    )
    # NF antiga (recebimento inicial)
    ws.append(
        [
            "001111111",
            "2026-05-01",
            "0116000001",
            "0861000001",
            "9840",
            None,
            "6102561865",
            "GKU-1977",
            "AG",
            0,
            None,
            "000000000000155676",
            "RECEBIDA",
            "FM 12,70",
            "O705999001",
            2000.0,
            "KG",
            "0001071465",
            "TRANSPORTES SAO GERALDO LTDA",
            "JOAO MONLEVADE",
            None,
            None,
            None,
        ]
    )
    # NF mais nova (faturamento / atualizacao fiscal)
    ws.append(
        [
            "002222222",
            "2026-07-15",
            "0116000002",
            "0861000002",
            "9840",
            None,
            "6102561865",
            "GKU-1977",
            "AG",
            0,
            None,
            "000000000000155676",
            "FATURADA",
            "FM 12,70",
            "O705999001",
            2000.0,
            "KG",
            "0001071465",
            "TRANSPORTES SAO GERALDO LTDA",
            "JOAO MONLEVADE",
            None,
            None,
            None,
        ]
    )
    wb.save(path)


class SapLotesSpreadsheetImportServiceTest(unittest.TestCase):
    def test_parse_and_link_when_discharge_exists(self):
        fake = _FakeTerminalService()
        fake.tables["Clientes"].append(
            {
                "CLIENTE": "ARMAZEM TSGJML",
                "Armazenagem1": "0001071465",
                "CNPJ": "123",
            }
        )
        fake.tables["Transportes"].append(
            {
                "TransporteId": "TR-001",
                "NumeroTransporte": "6102561865",
                "TipoOperacao": "Descarga",
                "Status": "Aguardando NF-e",
            }
        )
        service = SapLotesSpreadsheetImportService(fake)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "registros.xlsx"
            _write_sample_workbook(path)
            result = service.import_workbook(path)

        self.assertEqual(result.rows_read, 2)
        self.assertEqual(result.lotes_added, 2)
        self.assertEqual(result.nfs_added, 1)
        self.assertEqual(result.lote_nf_links_added, 2)
        self.assertEqual(result.links_added, 2)
        self.assertEqual(result.transports_matched, 1)

        lotes = fake.tables["Lotes Operacionais"]
        self.assertEqual({row["Lote"] for row in lotes}, {"O705414034", "O705414036"})
        self.assertTrue(all(row["NumeroTransporteSap"] == "6102561865" for row in lotes))
        self.assertTrue(all(row["Material"] == "155676" for row in lotes))
        self.assertTrue(all(row["NFAtual"] == "2054297" for row in lotes))
        self.assertTrue(all(row["NotaFiscalAtualId"] == "NF-2054297" for row in lotes))
        self.assertTrue(all(row["Cliente"] == "1071465" for row in lotes))
        self.assertTrue(all(row["NomeCliente"] == "ARMAZEM TSGJML" for row in lotes))
        self.assertTrue(all(row["StatusFiscal"] == "AG" for row in lotes))
        self.assertTrue(all(not str(row.get("TipoEstoque") or "").strip() for row in lotes))
        self.assertTrue(all(row["TemEntrada"] == "Nao" for row in lotes))
        self.assertTrue(all(row["MaterialEmTransito"] == "Sim" for row in lotes))

        nfs = fake.tables["Notas Fiscais"]
        self.assertEqual(len(nfs), 1)
        self.assertEqual(nfs[0]["NotaFiscalId"], "NF-2054297")
        self.assertEqual(nfs[0]["NF"], "2054297")

        lote_nfs = fake.tables["Notas Fiscais do Lote"]
        self.assertEqual(len(lote_nfs), 2)
        self.assertEqual(
            {row["LoteNotaFiscalId"] for row in lote_nfs},
            {
                make_lote_nota_fiscal_id("O705414034", "2054297"),
                make_lote_nota_fiscal_id("O705414036", "2054297"),
            },
        )
        self.assertTrue(all(row["NotaFiscalId"] == "NF-2054297" for row in lote_nfs))
        self.assertTrue(all(row["LoteId"].startswith("O") for row in lote_nfs))
        self.assertTrue(all("EhAtual" not in row for row in lote_nfs))
        self.assertTrue(all("NF" not in row for row in lote_nfs))

        links = fake.tables["Transportes do Lote"]
        self.assertEqual(len(links), 2)
        self.assertTrue(all(row["TransporteId"] == "TR-001" for row in links))
        self.assertTrue(all(row["TipoOperacao"] == "Descarga" for row in links))
        self.assertTrue(all(row["TipoVinculo"] == "Recepcao SAP" for row in links))
        self.assertTrue(all(row["LoteId"].startswith("O") for row in links))
        self.assertTrue(all("NumeroTransporte" not in row for row in links))
        self.assertTrue(all("Material" not in row for row in links))
        self.assertTrue(all("NotaFiscal" not in row for row in links))

    def test_multi_nf_history_keeps_newest_on_lote(self):
        fake = _FakeTerminalService()
        fake.tables["Clientes"].append(
            {
                "CLIENTE": "ARMAZEM TSGJML",
                "Armazenagem1": "0001071465",
            }
        )
        service = SapLotesSpreadsheetImportService(fake)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "registros_multi.xlsx"
            _write_multi_nf_workbook(path)
            result = service.import_workbook(path)

        self.assertEqual(result.rows_read, 2)
        self.assertEqual(result.lotes_added, 1)
        self.assertEqual(result.nfs_added, 2)
        self.assertEqual(result.lote_nf_links_added, 2)

        lote = fake.tables["Lotes Operacionais"][0]
        self.assertEqual(lote["Lote"], "O705999001")
        self.assertEqual(lote["NFAtual"], "2222222")
        self.assertEqual(lote["NotaFiscalAtualId"], "NF-2222222")
        self.assertEqual(lote["DataNFAtual"], "15/07/2026")

        lote_nfs = fake.tables["Notas Fiscais do Lote"]
        self.assertEqual(len(lote_nfs), 2)
        by_id = {row["LoteNotaFiscalId"]: row for row in lote_nfs}
        self.assertIn("O705999001|1111111", by_id)
        self.assertIn("O705999001|2222222", by_id)
        self.assertEqual(by_id["O705999001|1111111"]["NotaFiscalId"], "NF-1111111")
        self.assertEqual(by_id["O705999001|2222222"]["NotaFiscalId"], "NF-2222222")
        self.assertEqual(by_id["O705999001|1111111"]["LoteId"], "O705999001")
        self.assertEqual(by_id["O705999001|2222222"]["LoteId"], "O705999001")
        self.assertTrue(all("EhAtual" not in row for row in lote_nfs))
        self.assertTrue(all("NF" not in row for row in lote_nfs))

        nf_ids = {row["NotaFiscalId"] for row in fake.tables["Notas Fiscais"]}
        self.assertEqual(nf_ids, {"NF-1111111", "NF-2222222"})

    def test_older_nf_does_not_overwrite_newer_lote(self):
        fake = _FakeTerminalService()
        fake.tables["Clientes"].append(
            {
                "CLIENTE": "ARMAZEM TSGJML",
                "Armazenagem1": "0001071465",
            }
        )
        fake.tables["Lotes Operacionais"].append(
            {
                "Lote": "O705999001",
                "LoteId": "O705999001",
                "NFAtual": "2222222",
                "DataNFAtual": "15/07/2026",
                "NotaFiscalAtualId": "NF-2222222",
                "NomeCliente": "ARMAZEM TSGJML",
            }
        )
        service = SapLotesSpreadsheetImportService(fake)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "registros_old.xlsx"
            wb = Workbook()
            ws = wb.active
            ws.append(
                [
                    "Número NF",
                    "Data NF",
                    "Transporte",
                    "Material",
                    "Lote",
                    "Quantidade",
                    "Cliente",
                    "Nome Cliente",
                ]
            )
            ws.append(
                [
                    "001111111",
                    "2026-05-01",
                    "6102561865",
                    "155676",
                    "O705999001",
                    2000.0,
                    "1071465",
                    "X",
                ]
            )
            wb.save(path)
            result = service.import_workbook(path)

        self.assertEqual(result.lotes_added, 0)
        self.assertEqual(result.lotes_updated, 0)
        self.assertEqual(result.lote_nf_links_added, 1)
        self.assertEqual(fake.tables["Lotes Operacionais"][0]["NFAtual"], "2222222")

    def test_reuses_existing_nota_fiscal_id_from_xml_base(self):
        fake = _FakeTerminalService()
        fake.tables["Notas Fiscais"].append(
            {
                "NotaFiscalId": "XML-CHAVE-999",
                "NF": "2054297",
                "ChaveAcesso": "ABC",
                "Origem": "XML",
            }
        )
        fake.tables["Clientes"].append(
            {
                "CLIENTE": "ARMAZEM TSGJML",
                "Armazenagem1": "0001071465",
            }
        )
        service = SapLotesSpreadsheetImportService(fake)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "registros.xlsx"
            _write_sample_workbook(path)
            result = service.import_workbook(path)

        self.assertEqual(result.nfs_added, 0)
        self.assertEqual(result.nfs_updated, 1)
        self.assertTrue(
            all(row["NotaFiscalAtualId"] == "XML-CHAVE-999" for row in fake.tables["Lotes Operacionais"])
        )
        self.assertTrue(
            all(row["NotaFiscalId"] == "XML-CHAVE-999" for row in fake.tables["Notas Fiscais do Lote"])
        )

    def test_refresh_nomes_clientes_from_armazenagem1(self):
        fake = _FakeTerminalService()
        fake.tables["Clientes"].append(
            {"CLIENTE": "ZM SA", "Armazenagem1": "1005014"}
        )
        fake.tables["Lotes Operacionais"].append(
            {
                "Lote": "L1",
                "Cliente": "0001005014",
                "NomeCliente": "NOME ERRADO DA PLANILHA",
            }
        )
        service = SapLotesSpreadsheetImportService(fake)
        updated = service.refresh_nomes_clientes()
        self.assertEqual(updated, 1)
        self.assertEqual(fake.tables["Lotes Operacionais"][0]["NomeCliente"], "ZM SA")

    def test_link_on_transport_create_after_import(self):
        fake = _FakeTerminalService()
        service = SapLotesSpreadsheetImportService(fake)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "registros.xlsx"
            _write_sample_workbook(path)
            result = service.import_workbook(path)

        self.assertEqual(result.lotes_added, 2)
        self.assertEqual(result.links_added, 0)

        transport = {
            "TransporteId": "TR-99",
            "NumeroTransporte": "6102561865",
            "TipoOperacao": "Descarga",
        }
        links = service.link_lotes_for_transport(transport)
        self.assertEqual(len(links), 2)
        self.assertEqual(len(fake.tables["Transportes do Lote"]), 2)

    def test_tem_entrada_refresh_from_events(self):
        fake = _FakeTerminalService()
        fake.tables["Lotes Operacionais"].append(
            {
                "Lote": "O705414034",
                "LoteId": "O705414034",
                "TemEntrada": "Nao",
                "MaterialEmTransito": "Sim",
            }
        )
        fake.tables["Eventos do Lote"].append(
            {
                "Lote": "O705414034",
                "Tipo Evento": "Entrada",
                "Data Evento": "21/07/2026 10:00:00",
            }
        )
        service = SapLotesSpreadsheetImportService(fake)
        updated = service.refresh_tem_entrada({"O705414034"})
        self.assertEqual(updated, 1)
        row = fake.tables["Lotes Operacionais"][0]
        self.assertEqual(row["TemEntrada"], "Sim")
        self.assertEqual(row["MaterialEmTransito"], "Nao")


if __name__ == "__main__":
    unittest.main()
