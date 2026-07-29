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
        self.assertLessEqual(len(manifest.tables), 80)
        self.assertIn("Agendamentos", manifest.tables)
        self.assertIn("Transportes Terminal", manifest.tables)
        self.assertIn("Estoque Atual", manifest.tables)
        self.assertIn("Eventos do Lote", manifest.tables)
        self.assertIn("Notas Fiscais", manifest.tables)
        self.assertIn("Lotes Operacionais", manifest.tables)
        self.assertIn("Notas Fiscais do Lote", manifest.tables)
        self.assertNotIn("Anomalias de Lote", manifest.tables)
        self.assertIn("Imagens", manifest.tables)
        self.assertNotIn("Reclassificacoes de Lote", manifest.tables)
        self.assertIn("Equipamentos", manifest.tables)
        self.assertIn("Manutencoes", manifest.tables)
        self.assertIn("Homologacoes", manifest.tables)
        self.assertIn("Inspecoes", manifest.tables)
        self.assertIn("Checklists Empilhadeiras", manifest.tables)
        self.assertIn("Checklist Entrada Operacional", manifest.tables)
        self.assertIn("Checklist Veiculo Operacional", manifest.tables)
        self.assertIn("Pecas Criticas", manifest.tables)
        self.assertNotIn("Operadores", manifest.tables)
        self.assertIn("Documentos", manifest.tables)
        self.assertIn("Movimentacoes", manifest.tables)
        self.assertIn("Checklist Normalizado", manifest.tables)
        self.assertIn("Homologacao Expedire", manifest.tables)
        self.assertIn("Requisitos AMB2026 Expedire", manifest.tables)
        self.assertIn("Transportes", manifest.tables)
        self.assertIn("Veiculos", manifest.tables)
        self.assertIn("Notas Fiscais Transporte", manifest.tables)
        self.assertIn("Fotos Transporte", manifest.tables)
        self.assertIn("Operadores Ativos", manifest.tables)
        self.assertNotIn("terminal_listas", manifest.tables)

    def test_domains_cover_all_tables(self):
        from app.services.appsheet.data_policy import is_hidden_terminal_table

        manifest = AppSheetManifest.load()
        domain_tables = []
        for domain_id, _label in manifest.list_domains():
            domain_tables.extend(manifest.tables_for_domain(domain_id))
        visible = [
            table
            for table in manifest.tables.values()
            if not is_hidden_terminal_table(table.name)
        ]
        self.assertEqual(len(domain_tables), len(visible))

    def test_unified_legacy_tables_are_manifest_only_not_domain_visible(self):
        manifest = AppSheetManifest.load()
        for table_name in ("Clientes", "Transportadores", "Motoristas", "Veiculos"):
            self.assertIn(table_name, manifest.tables)

        domain_table_names = {
            table.name
            for domain_id, _label in manifest.list_domains()
            for table in manifest.tables_for_domain(domain_id)
        }
        for table_name in ("Clientes", "Transportadores", "Motoristas", "Veiculos"):
            self.assertNotIn(table_name, domain_table_names)

    def test_agendamentos_has_crud(self):
        manifest = AppSheetManifest.load()
        table = manifest.get_table("Agendamentos")
        self.assertIsNotNone(table)
        self.assertIn("Find", table.crud)
        self.assertIn("Add", table.crud)
        self.assertIn("Edit", table.crud)
        self.assertIn("Delete", table.crud)

    def test_enterprise_parent_refs_are_formalized(self):
        manifest = AppSheetManifest.load()

        eventos = manifest.get_table("Eventos do Lote")
        self.assertIsNotNone(eventos)
        sap_ref = eventos.column("SapRef")
        self.assertIsNotNone(sap_ref)
        sap_info = sap_ref.resolved_type()
        self.assertEqual(sap_info.ref_table, "Lotes Operacionais")
        self.assertEqual(sap_info.ref_key, "Lote")

        lotes = manifest.get_table("Lotes Operacionais")
        self.assertIsNotNone(lotes)
        self.assertEqual(lotes.key_columns, ("Lote",))

        vinculos = manifest.get_table("Notas Fiscais do Lote")
        self.assertIsNotNone(vinculos)
        nota_ref = vinculos.column("NotaFiscalId").resolved_type()
        self.assertEqual(nota_ref.ref_table, "Notas Fiscais")
        self.assertEqual(nota_ref.ref_key, "NotaFiscalId")

        imagens = manifest.get_table("Imagens")
        self.assertIsNotNone(imagens)
        evento_ref = imagens.column("EventoId").resolved_type()
        self.assertEqual(evento_ref.ref_table, "Eventos do Lote")
        self.assertEqual(evento_ref.ref_key, "EventoId")
        self.assertIsNone(imagens.column("AnomaliaId"))

        janelas = manifest.get_table("Janelas")
        self.assertIsNotNone(janelas)
        self.assertIsNone(janelas.column("AgendamentoId"))
        self.assertIsNone(janelas.column("TransporteId"))


class TerminalServiceTests(unittest.TestCase):
    def test_build_selector_quotes_table_with_spaces(self):
        client = AppSheetClient("app", "key")
        service = TerminalService(client)
        selector = service._build_selector("Lotes Operacionais", limit=100)
        self.assertIn('"Lotes Operacionais"', selector)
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
