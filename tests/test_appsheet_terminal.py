import json
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from app.services.appsheet.appsheet_client import AppSheetClient, AppSheetError
from app.services.appsheet.appsheet_manifest import AppSheetManifest
from app.services.appsheet.terminal_service import TerminalService


class AppSheetManifestTests(unittest.TestCase):
    def test_manifest_loads_all_terminal_tables(self):
        manifest = AppSheetManifest.load()
        self.assertEqual(len(manifest.tables), 100)
        self.assertIn("Agendamentos", manifest.tables)
        self.assertIn("Transportes SIGOT", manifest.tables)
        self.assertIn("Entrada de lotes", manifest.tables)
        self.assertIn("Coleta Saída Enxuta", manifest.tables)
        self.assertIn("Estoque Atual", manifest.tables)
        self.assertIn("Eventos do Lote", manifest.tables)
        self.assertIn("Equipamentos", manifest.tables)
        self.assertIn("Manutencoes", manifest.tables)
        self.assertIn("Homologacoes", manifest.tables)
        self.assertIn("Inspecoes", manifest.tables)
        self.assertIn("Checklists Empilhadeiras", manifest.tables)
        self.assertIn("Checklist Entrada Operacional", manifest.tables)
        self.assertIn("Checklist Saida Operacional", manifest.tables)
        self.assertIn("Checklist Veiculo Operacional", manifest.tables)
        self.assertIn("Pecas Criticas", manifest.tables)
        self.assertIn("Operadores", manifest.tables)
        self.assertIn("Documentos", manifest.tables)
        self.assertIn("Movimentacoes", manifest.tables)
        self.assertIn("Checklist Normalizado", manifest.tables)
        self.assertIn("Devolucoes SIGOT", manifest.tables)
        self.assertIn("Homologacao SIGOT", manifest.tables)
        self.assertIn("Requisitos AMB2026 SIGOT", manifest.tables)
        self.assertIn("XML Notas Fiscais", manifest.tables)
        self.assertIn("Transportes", manifest.tables)
        self.assertIn("Coletas", manifest.tables)
        self.assertIn("Veiculos", manifest.tables)
        self.assertIn("Notas Fiscais Transporte", manifest.tables)
        self.assertIn("Fotos Transporte", manifest.tables)
        self.assertIn("Operadores Ativos", manifest.tables)

    def test_domains_cover_all_tables(self):
        manifest = AppSheetManifest.load()
        domain_tables = []
        for domain_id, _label in manifest.list_domains():
            domain_tables.extend(manifest.tables_for_domain(domain_id))
        self.assertEqual(len(domain_tables), 100)

    def test_agendamentos_has_actions(self):
        manifest = AppSheetManifest.load()
        table = manifest.get_table("Agendamentos")
        self.assertIsNotNone(table)
        self.assertIn("Find", table.crud)
        self.assertGreater(len(table.actions), 0)


class TerminalServiceTests(unittest.TestCase):
    def test_build_selector_quotes_table_with_spaces(self):
        client = AppSheetClient("app", "key")
        service = TerminalService(client)
        selector = service._build_selector("Entrada de lotes", limit=100)
        self.assertIn('"Entrada de lotes"', selector)
        self.assertIn("100", selector)

    def test_filter_rows_by_search_text(self):
        client = AppSheetClient("app", "key")
        service = TerminalService(client)
        rows = [
            {"Transporte": "ABC123", "Status": "Livre"},
            {"Transporte": "XYZ999", "Status": "Ocupado"},
        ]
        filtered = service._filter_rows(rows, "abc")
        self.assertEqual(len(filtered), 1)
        self.assertEqual(filtered[0]["Transporte"], "ABC123")


class AppSheetClientTests(unittest.TestCase):
    def test_missing_credentials_raise_error(self):
        with self.assertRaises(AppSheetError):
            AppSheetClient("", "")

    @patch("urllib.request.urlopen")
    def test_find_parses_list_response(self, urlopen_mock):
        response = MagicMock()
        response.read.return_value = json.dumps(
            [{"_Id": "1", "Transporte": "T1"}]
        ).encode("utf-8")
        response.__enter__.return_value = response
        urlopen_mock.return_value = response

        client = AppSheetClient("app-id", "access-key")
        rows = client.find("Agendamentos", selector="Top(Filter(Agendamentos, TRUE), 1)")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["_Id"], "1")


if __name__ == "__main__":
    unittest.main()
