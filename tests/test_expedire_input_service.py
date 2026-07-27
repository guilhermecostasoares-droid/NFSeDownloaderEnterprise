import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from app.services.expedire_input_service import ExpedireInputError, ExpedireInputService
from openpyxl import Workbook


class FakeTerminalService:
    def __init__(self, *, lots=None, events=None):
        self.calls = []
        self.lots = list(lots or [])
        self.events = list(events or [])
        self.cache = None

    def add_rows(self, table_name, rows):
        self.calls.append((table_name, rows))
        if table_name == "Lotes Operacionais":
            self.lots.extend(dict(row) for row in rows)
        if table_name == "Eventos do Lote":
            self.events.extend(dict(row) for row in rows)
        return rows

    def edit_rows(self, table_name, rows):
        self.calls.append(("edit", table_name, rows))
        if table_name == "Lotes Operacionais":
            by_lote = {
                str(row.get("Lote") or row.get("LoteId") or "").strip(): row
                for row in self.lots
            }
            for row in rows:
                key = str(row.get("Lote") or row.get("LoteId") or "").strip()
                if key in by_lote:
                    by_lote[key].update(row)
                else:
                    by_lote[key] = dict(row)
            self.lots = list(by_lote.values())
        if table_name == "Eventos do Lote":
            by_id = {
                str(row.get("EventoId") or "").strip(): row for row in self.events
            }
            for row in rows:
                key = str(row.get("EventoId") or "").strip()
                if key in by_id:
                    by_id[key].update(row)
            self.events = list(by_id.values())
        return rows

    def fetch_rows(self, table_name, force_remote=False, limit=None):
        del force_remote, limit
        self.calls.append(("fetch", table_name))
        if table_name == "Lotes Operacionais":
            return [dict(row) for row in self.lots]
        if table_name == "Eventos do Lote":
            return [dict(row) for row in self.events]
        if table_name == "Estoque Atual":
            return []
        return []


class ExpedireInputServiceTests(unittest.TestCase):
    def test_import_workbook_routes_rows_to_configured_tables(self):
        with TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "cadastros.xlsx"
            workbook = Workbook()
            workbook.remove(workbook.active)
            self._add_sheet(workbook, "Clientes", ["CNPJ", "CLIENTE"], [["123", "Cliente A"]])
            self._add_sheet(
                workbook,
                "Transportadores",
                ["CNPJ26", "Nome"],
                [["456", "Transportador A"]],
            )
            self._add_sheet(
                workbook,
                "Localizacoes",
                ["Chave", "Localização"],
                [["LOC-1", "Patio A"]],
            )
            workbook.save(path)

            terminal = FakeTerminalService()
            result = ExpedireInputService(terminal).import_workbook("cadastros_base", path)

        self.assertEqual(result["total_rows"], 3)
        add_calls = [call for call in terminal.calls if call[0] != "fetch"]
        self.assertEqual([call[0] for call in add_calls], ["Clientes", "Transportadores", "Localização"])
        self.assertEqual(add_calls[0][1][0]["CNPJ"], "123")
        self.assertEqual(add_calls[0][1][0]["Origem"], "Input Expedire")
        self.assertIn("AtualizadoEm", add_calls[0][1][0])
    def test_produtos_template_imports_material_and_description(self):
        with TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "produtos.xlsx"
            workbook = Workbook()
            workbook.remove(workbook.active)
            self._add_sheet(
                workbook,
                "Produtos",
                ["Material", "Descrição", "Cliente"],
                [["MAT-1", "Barra 1/2", "CLI-1"]],
            )
            workbook.save(path)

            terminal = FakeTerminalService()
            result = ExpedireInputService(terminal).import_workbook("produtos", path)

        self.assertEqual(result["total_rows"], 1)
        self.assertEqual(terminal.calls[0][0], "Produtos")
        self.assertEqual(terminal.calls[0][1][0]["Material"], "MAT-1")
        self.assertEqual(terminal.calls[0][1][0]["Descrição"], "Barra 1/2")

    def test_fiscal_lotes_imports_operacionais_without_base_de_lotes(self):
        with TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "fiscal.xlsx"
            workbook = Workbook()
            workbook.remove(workbook.active)
            self._add_sheet(
                workbook,
                "Notas Fiscais",
                ["NotaFiscalId", "NF"],
                [["NF-1", "2060748"]],
            )
            self._add_sheet(
                workbook,
                "Lotes Operacionais",
                [
                    "Lote",
                    "Material",
                    "DescricaoMaterial",
                    "Cliente",
                    "NFAtual",
                    "StatusFiscal",
                    "PesoAtual",
                    "PesoRecebido",
                    "TemEntrada",
                    "MaterialEmTransito",
                ],
                [
                    [
                        "L100",
                        "MAT-1",
                        "Bobina",
                        "BBA BTC (B)",
                        "2060748",
                        "RE",
                        "2229",
                        "2229",
                        "Sim",
                        "Nao",
                    ]
                ],
            )
            self._add_sheet(
                workbook,
                "Notas Fiscais do Lote",
                ["LoteId", "NotaFiscalId"],
                [["L100", "NF-1"]],
            )
            self._add_sheet(
                workbook,
                "Transportes do Lote",
                ["LoteId", "TransporteId", "TipoOperacao"],
                [["L100", "TR-1", "Descarga"]],
            )
            self._add_sheet(
                workbook,
                "Eventos do Lote",
                ["EventoId", "Lote", "Tipo Evento", "Data Evento", "Localizacao", "Peso"],
                [
                    [
                        "EV-L100-ENT",
                        "L100",
                        "Entrada",
                        "2025-07-01 08:00:00",
                        "Patio A",
                        "2229",
                    ]
                ],
            )
            workbook.save(path)

            terminal = FakeTerminalService()
            result = ExpedireInputService(terminal).import_workbook("fiscal_lotes", path)

        add_calls = {call[0]: call[1] for call in terminal.calls if call[0] != "fetch"}
        self.assertIn("Lotes Operacionais", add_calls)
        self.assertIn("Eventos do Lote", add_calls)
        self.assertIn("Transportes do Lote", add_calls)
        self.assertNotIn("Base de Lotes", add_calls)
        self.assertNotIn("Anomalias de Lote", add_calls)
        self.assertEqual(add_calls["Lotes Operacionais"][0]["Lote"], "L100")
        self.assertEqual(add_calls["Lotes Operacionais"][0]["TemEntrada"], "Sim")
        self.assertEqual(add_calls["Notas Fiscais do Lote"][0]["LoteNotaFiscalId"], "L100|NF-1")
        self.assertEqual(add_calls["Transportes do Lote"][0]["LoteTransporteId"], "L100|TR-1")
        self.assertEqual(add_calls["Transportes do Lote"][0]["TipoOperacao"], "Descarga")
        self.assertEqual(add_calls["Eventos do Lote"][0]["Tipo Evento"], "Entrada")
        self.assertEqual(add_calls["Eventos do Lote"][0]["SapRef"], "L100")
        self.assertGreaterEqual(result["imported"]["Lotes Operacionais"], 1)
        self.assertEqual(result.get("updated_lotes_from_eventos"), 1)
        lot = next(row for row in terminal.lots if row.get("Lote") == "L100")
        self.assertEqual(lot.get("DataRecebimento"), "01/07/2025 08:00:00")
        self.assertEqual(lot.get("UltimoEvento"), "Entrada")
        self.assertEqual(lot.get("TemEntrada"), "Sim")
        self.assertEqual(lot.get("LocalizacaoAtual"), "Patio A")

    def test_operacao_transportes_imports_motoristas_and_veiculos(self):
        with TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "operacao.xlsx"
            workbook = Workbook()
            workbook.remove(workbook.active)
            self._add_sheet(
                workbook,
                "Transportes",
                ["TransporteId", "TipoOperacao", "NumeroTransporte", "Status"],
                [["TR-1", "Descarga", "6102561865", "Aberto"]],
            )
            self._add_sheet(
                workbook,
                "Janelas",
                ["JanelaId", "TipoOperacao", "DataHora"],
                [["JW-1", "Descarga", "2025-07-01 08:00:00"]],
            )
            self._add_sheet(
                workbook,
                "TransporteMotoristas",
                ["TransporteId", "MotoristaId", "NomeMotorista"],
                [["TR-1", "12345678901", "Motorista A"]],
            )
            self._add_sheet(
                workbook,
                "TransporteVeiculos",
                ["TransporteId", "VeiculoId", "Placa", "Posicao"],
                [["TR-1", "VEIC-1", "ABC1D23", "Cavalo"]],
            )
            workbook.save(path)

            terminal = FakeTerminalService()
            result = ExpedireInputService(terminal).import_workbook(
                "operacao_transportes", path
            )

        add_calls = {call[0]: call[1] for call in terminal.calls if call[0] != "fetch"}
        self.assertEqual(result["total_rows"], 4)
        self.assertEqual(add_calls["TransporteMotoristas"][0]["TransporteMotoristaId"], "TR-1|12345678901")
        self.assertEqual(add_calls["TransporteMotoristas"][0]["Status"], "Atual")
        self.assertEqual(add_calls["TransporteVeiculos"][0]["TransporteVeiculoId"], "TR-1|VEIC-1|Cavalo")
        self.assertEqual(add_calls["TransporteVeiculos"][0]["Posicao"], "Cavalo")

    def test_imagens_anomalia_imports_image_directory(self):
        with TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "imagens.xlsx"
            workbook = Workbook()
            workbook.remove(workbook.active)
            self._add_sheet(
                workbook,
                "Imagens",
                ["Imagem", "Lote", "TipoAnomalia", "EventoId"],
                [
                    [
                        r"C:\evidencias\anomalias\0965203017\foto01.jpg",
                        "0965203017",
                        "002 - AVARIA",
                        "EVT-IMG-1",
                    ]
                ],
            )
            workbook.save(path)

            terminal = FakeTerminalService()
            result = ExpedireInputService(terminal).import_workbook(
                "imagens_anomalia", path
            )

        self.assertEqual(result["total_rows"], 1)
        self.assertEqual(result["unlocked_lotes"], 0)
        add_calls = [call for call in terminal.calls if call[0] != "fetch"]
        self.assertEqual(add_calls[0][0], "Imagens")
        row = add_calls[0][1][0]
        self.assertEqual(row["Imagem"], r"C:\evidencias\anomalias\0965203017\foto01.jpg")
        self.assertEqual(row["Lote"], "0965203017")
        self.assertEqual(row["LoteId"], "0965203017")
        self.assertEqual(row["SapRef"], "0965203017")
        self.assertEqual(row["TipoAnomalia"], "002 - AVARIA")
        self.assertEqual(row["TipoEvento"], "Anomalia")
        self.assertEqual(row["EventoId"], "EVT-IMG-1")
        self.assertNotIn("AnomaliaId", row)
        self.assertEqual(row["Origem"], "Input Expedire")

    def test_imagens_anomalia_data_resolucao_unlocks_lote(self):
        with TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "imagens_resolucao.xlsx"
            workbook = Workbook()
            workbook.remove(workbook.active)
            self._add_sheet(
                workbook,
                "Imagens",
                ["Imagem", "Lote", "TipoAnomalia", "EventoId", "DataResolucao"],
                [
                    [
                        r"C:\evidencias\0965203017\ok.jpg",
                        "0965203017",
                        "002 - AVARIA",
                        "EVT-1",
                        "23/07/2026 14:00:00",
                    ]
                ],
            )
            workbook.save(path)

            terminal = FakeTerminalService(
                lots=[
                    {
                        "Lote": "0965203017",
                        "LoteId": "0965203017",
                        "StatusOperacional": "NOK",
                        "StatusBloqueio": "Anomalia",
                        "MotivoBloqueio": "Anomalia no lote 0965203017",
                        "StatusFiscal": "RE",
                    }
                ],
                events=[
                    {
                        "EventoId": "EVT-1",
                        "Lote": "0965203017",
                        "Tipo Evento": "Anomalia",
                        "Status": "Aberta",
                    }
                ],
            )
            result = ExpedireInputService(terminal).import_workbook(
                "imagens_anomalia", path
            )

        self.assertEqual(result["unlocked_lotes"], 1)
        self.assertEqual(terminal.lots[0]["StatusOperacional"], "OK")
        self.assertEqual(terminal.lots[0]["StatusBloqueio"], "")
        self.assertEqual(terminal.lots[0]["MotivoBloqueio"], "")
        self.assertEqual(terminal.lots[0]["StatusFiscal"], "RE")
        self.assertEqual(terminal.events[0]["Status"], "Resolvida")
        self.assertEqual(terminal.events[0]["DataResolucao"], "23/07/2026 14:00:00")

    def test_all_input_templates_exist_and_match_specs(self):
        from app.services.expedire_input_service import INPUT_SPECS
        from openpyxl import load_workbook

        for spec in INPUT_SPECS:
            self.assertTrue(spec.path.exists(), f"Missing template: {spec.path}")
            workbook = load_workbook(spec.path, read_only=True)
            try:
                excel_sheets = [name for name in workbook.sheetnames if name != "Leia-me"]
                expected_sheets = [sheet.sheet_name for sheet in spec.sheets]
                self.assertEqual(excel_sheets, expected_sheets, spec.template_id)
                for sheet_spec in spec.sheets:
                    headers = [
                        str(cell.value)
                        for cell in next(workbook[sheet_spec.sheet_name].iter_rows(min_row=1, max_row=1))
                        if cell.value is not None
                    ]
                    self.assertEqual(
                        headers,
                        list(sheet_spec.columns),
                        f"{spec.template_id}/{sheet_spec.sheet_name}",
                    )
            finally:
                workbook.close()

    def test_import_workbook_rejects_missing_required_columns(self):
        with TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "cadastros.xlsx"
            workbook = Workbook()
            workbook.remove(workbook.active)
            self._add_sheet(workbook, "Clientes", ["CNPJ"], [["123"]])
            self._add_sheet(workbook, "Transportadores", ["CNPJ26", "Nome"], [])
            self._add_sheet(workbook, "Localizacoes", ["Chave", "Localização"], [])
            workbook.save(path)

            service = ExpedireInputService(FakeTerminalService())
            with self.assertRaises(ExpedireInputError):
                service.import_workbook("cadastros_base", path)

    @staticmethod
    def _add_sheet(workbook, name, headers, rows):
        sheet = workbook.create_sheet(name)
        sheet.append(headers)
        for row in rows:
            sheet.append(row)
