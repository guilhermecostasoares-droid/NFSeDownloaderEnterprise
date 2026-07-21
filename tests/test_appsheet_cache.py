import unittest
from unittest.mock import MagicMock

from app.repositories.appsheet_cache_repository import AppSheetCacheRepository
from app.services.appsheet.checklists_operacionais import CHECKLIST_ENTRADA_TABLE
from app.services.appsheet.sqlite_terminal_client import SQLiteTerminalClient
from app.services.appsheet.terminal_service import TerminalService
from tests.helpers import MemoryDatabase


class AppSheetCacheRepositoryTests(unittest.TestCase):
    def setUp(self):
        self.database = MemoryDatabase()
        self.cache = AppSheetCacheRepository(self.database)

    def tearDown(self):
        self.database.close()

    def test_replace_and_list_rows(self):
        meta = self.cache.replace_table(
            "Entradas",
            [
                {"Row Id": "1", "NF": "100"},
                {"Row Id": "2", "NF": "200"},
            ],
        )
        self.assertEqual(meta["row_count"], 2)
        self.assertTrue(self.cache.has_table("Entradas"))
        rows = self.cache.list_rows("Entradas")
        self.assertEqual(len(rows), 2)
        self.assertEqual({row["NF"] for row in rows}, {"100", "200"})

    def test_replace_table_keeps_duplicate_business_keys(self):
        meta = self.cache.replace_table(
            "Base de Lotes",
            [
                {"Row Id": "L1", "Documento": "A"},
                {"Row Id": "L1", "Documento": "B"},
            ],
        )
        self.assertEqual(meta["row_count"], 2)
        rows = self.cache.list_rows("Base de Lotes")
        self.assertEqual([row["Documento"] for row in rows], ["A", "B"])

    def test_upsert_and_delete(self):
        self.cache.replace_table("Entradas", [{"Row Id": "1", "NF": "100"}])
        self.cache.upsert_rows("Entradas", [{"Row Id": "1", "NF": "111"}])
        rows = self.cache.list_rows("Entradas")
        self.assertEqual(rows[0]["NF"], "111")
        self.cache.delete_rows("Entradas", [{"Row Id": "1"}])
        self.assertFalse(self.cache.has_table("Entradas"))

    def test_find_rows_by_keys_uses_cached_identity(self):
        self.cache.replace_table(
            "Entradas",
            [
                {"Row Id": "1", "NF": "100"},
                {"Row Id": "2", "NF": "200"},
            ],
        )

        rows = self.cache.find_rows_by_keys("Entradas", [{"Row Id": "2"}])

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["NF"], "200")


class TerminalServiceCacheTests(unittest.TestCase):
    def setUp(self):
        self.database = MemoryDatabase()
        self.cache = AppSheetCacheRepository(self.database)
        self.client = MagicMock()
        self.equipment_service = MagicMock()
        self.service = TerminalService(
            self.client,
            cache=self.cache,
            equipment_service=self.equipment_service,
        )

    def tearDown(self):
        self.database.close()

    def test_fetch_uses_local_cache_without_remote(self):
        self.cache.replace_table(
            "Agendamentos",
            [{"_Id": "a1", "Transporte": "T1", "Status": "OK"}],
        )
        rows = self.service.fetch_rows("Agendamentos")
        self.assertEqual(len(rows), 1)
        self.client.find.assert_not_called()

    def test_fetch_without_cache_does_not_call_remote(self):
        rows = self.service.fetch_rows("Agendamentos")
        self.assertEqual(rows, [])
        self.client.find.assert_not_called()

    def test_sync_table_calls_remote_and_stores(self):
        self.client.find.return_value = [{"_Id": "x", "Transporte": "TX"}]
        meta = self.service.sync_table("Agendamentos")
        self.assertEqual(meta["row_count"], 1)
        self.assertTrue(self.cache.has_table("Agendamentos"))
        self.client.find.assert_called_once()

    def test_operational_checklist_table_is_local_cache_backed(self):
        row = self.service.add_rows(
            CHECKLIST_ENTRADA_TABLE,
            [
                {
                    "TransporteId": "TR-1",
                    "Responsavel": "Joao",
                    "ResultadoGeral": "Aprovado",
                    "Item01": "S",
                }
            ],
        )[0]

        self.assertTrue(row["ChecklistEntradaId"])
        self.assertEqual(self.service.fetch_rows(CHECKLIST_ENTRADA_TABLE)[0]["TransporteId"], "TR-1")
        self.client.add.assert_not_called()

        row["PDFArquivo"] = "outputs/checklists/operacionais/teste.pdf"
        self.service.edit_rows(CHECKLIST_ENTRADA_TABLE, [row])
        self.assertEqual(
            self.service.fetch_rows(CHECKLIST_ENTRADA_TABLE)[0]["PDFArquivo"],
            "outputs/checklists/operacionais/teste.pdf",
        )
        self.client.edit.assert_not_called()

    def test_estoque_atual_is_derived_from_cached_tables(self):
        self.cache.replace_table(
            "Base de Lotes",
            [
                {
                    "Row Id": "sap-1",
                    "Lote": "L001",
                    "Produto": "P01",
                    "Material": "M01",
                    "Desc.Material": "Bobina",
                    "Peso": "10",
                }
            ],
        )
        self.cache.replace_table(
            "Entrada de lotes",
            [
                {
                    "Chave": "ent-1",
                    "Lotes": "L001",
                    "SapRef": "sap-1",
                    "NF": "123",
                    "Cliente": "111",
                    "PesoLote": "10",
                    "EndPatio": "loc-1",
                    "Carregamento": "car-1",
                    "_RowNumber": "10",
                }
            ],
        )
        self.cache.replace_table(
            "Coleta Saída",
            [{"Chave": "sai-1", "Lotes": "L001", "Transporte": "car-1", "_RowNumber": "11"}],
        )
        self.cache.replace_table("Clientes", [{"CNPJ": "111", "CLIENTE": "Cliente A"}])
        self.cache.replace_table("Localização", [{"Chave": "loc-1", "Localização": "Pátio A"}])

        meta = self.service.sync_table("Estoque Atual")
        rows = self.service.fetch_rows("Estoque Atual")

        self.assertEqual(meta["row_count"], 1)
        self.assertEqual(rows[0]["Lote"], "L001")
        self.assertEqual(rows[0]["Nome Cliente"], "Cliente A")
        self.assertEqual(rows[0]["Localizacao Atual"], "Pátio A")
        self.assertEqual(rows[0]["Peso Atual"], "0")
        self.assertEqual(rows[0]["Status Operacional"], "Expedido")
        self.client.find.assert_not_called()

    def test_transport_reference_display_uses_label_without_key(self):
        self.cache.replace_table(
            "Transportadores",
            [{"CNPJ26": "25284506000443", "Nome": "TRANSPORTES SAO GERALDO"}],
        )
        self.cache.replace_table(
            "Clientes",
            [{"CNPJ": "25284506000443", "CLIENTE": "TRANSPORTES SAO GERALDO"}],
        )
        self.cache.replace_table(
            "Transportes",
            [{
                "TransporteId": "T1",
                "TipoOperacao": "Descarga",
                "Transportadora": "25284506000443",
                "Destino": "25284506000443",
            }],
        )
        row = self.service.fetch_rows("Transportes")[0]
        self.assertEqual(row["__display__Transportadora"], "TRANSPORTES SAO GERALDO")
        self.assertEqual(row["__display__Destino"], "TRANSPORTES SAO GERALDO")

    def test_eventos_do_lote_combines_child_event_tables(self):
        self.cache.replace_table("Base de Lotes", [{"Row Id": "sap-1", "Lote": "L001"}])
        self.cache.replace_table(
            "Entrada de lotes",
            [{"Chave": "ent-1", "Lotes": "L001", "DataDeRecebimento": "10/07/2026"}],
        )
        self.cache.replace_table(
            "Coleta Saída",
            [{"Chave": "sai-1", "Lotes": "L001", "Transporte": "car-1"}],
        )
        self.cache.replace_table(
            "Rastro Localizações",
            [{"Row ID": "ras-1", "Lote": "L001", "Endereço": "Pátio A"}],
        )
        self.cache.replace_table(
            "Avarias",
            [{"Row ID": "ava-1", "Lotes": "L001", "Tipo de Avaria": "Embalagem"}],
        )
        self.cache.replace_table(
            "Imagens",
            [{"Chave": "img-1", "Lote": "L001", "Imagem": "Imagens/img.jpg"}],
        )

        meta = self.service.sync_table("Eventos do Lote")
        rows = self.service.fetch_rows("Eventos do Lote")

        self.assertEqual(meta["row_count"], 5)
        self.assertEqual({row["Tipo Evento"] for row in rows}, {"Recepcao", "Saida", "Localizacao", "Avaria", "Imagem"})
        self.assertTrue(all(row["SapRef"] == "sap-1" for row in rows))
        self.client.find.assert_not_called()

    def test_transportes_sigot_combines_transport_sources(self):
        self.cache.replace_table(
            "Agendamentos",
            [
                {
                    "_Id": "ag-1",
                    "Transporte": "TR-1",
                    "Status": "Carga Marcada",
                    "Nome Motorista": "Joao",
                    "Transportadora": "ACME",
                    "Cavalo": "AAA1",
                    "Carreta 1": "BBB2",
                    "Destino": "Cliente X",
                }
            ],
        )
        self.cache.replace_table(
            "Fila",
            [{"Chave": "fila-1", "Transporte": "TR-1", "Status": "No patio", "Localização inicial": "Portaria"}],
        )
        self.cache.replace_table(
            "Base de Lotes",
            [{"Row Id": "sap-1", "Lote": "L001", "Transporte": "TR-1", "Número NF": "100"}],
        )
        self.cache.replace_table(
            "Entrada de lotes",
            [{"Chave": "ent-1", "Lotes": "L001", "Carregamento": "TR-1", "NF": "100"}],
        )
        self.cache.replace_table(
            "Entradas",
            [{"Row Id": "nf-1", "NF": "100", "Carregamento": "TR-1"}],
        )
        self.cache.replace_table(
            "Coleta Saída",
            [{"Chave": "sai-1", "Lotes": "L001", "Transporte": "TR-1"}],
        )

        meta = self.service.sync_table("Transportes SIGOT")
        rows = self.service.fetch_rows("Transportes SIGOT")

        self.assertEqual(meta["row_count"], 1)
        self.assertEqual(rows[0]["Transporte"], "TR-1")
        self.assertIn("Carregamento", rows[0]["Operacoes"])
        self.assertIn("Fila", rows[0]["Operacoes"])
        self.assertEqual(rows[0]["Qtd Lotes"], "1")
        self.assertEqual(rows[0]["Qtd NFs"], "1")
        self.assertEqual(rows[0]["Qtd Saidas"], "1")
        self.assertEqual(rows[0]["Localizacao Fila"], "Portaria")
        self.client.find.assert_not_called()

    def test_coleta_saida_enxuta_keeps_only_operational_fields(self):
        self.cache.replace_table(
            "Base de Lotes",
            [{"Row Id": "sap-1", "Lote": "L001", "Material": "M01", "Número NF": "100"}],
        )
        self.cache.replace_table(
            "Entrada de lotes",
            [
                {
                    "Chave": "ent-1",
                    "Lotes": "L001",
                    "Cliente": "111",
                    "Produto": "P01",
                    "PesoLote": "10",
                    "Carregamento": "TR-1",
                    "Localizacao": "Patio A",
                }
            ],
        )
        self.cache.replace_table("Entradas", [{"Row Id": "nf-1", "NF": "100", "Cliente": "111"}])
        self.cache.replace_table("Clientes", [{"CNPJ": "111", "CLIENTE": "Cliente A"}])
        self.cache.replace_table(
            "Coleta Saída",
            [
                {
                    "Chave": "sai-1",
                    "Lotes": "L001",
                    "Transporte": "TR-1",
                    "Peso Lote": "10",
                    "Data de expedição": "16/07/2026",
                    "Leitura": "ABC",
                }
            ],
        )

        meta = self.service.sync_table("Coleta Saída Enxuta")
        rows = self.service.fetch_rows("Coleta Saída Enxuta")

        self.assertEqual(meta["row_count"], 1)
        self.assertEqual(rows[0]["SaidaId"], "sai-1")
        self.assertEqual(rows[0]["Lote"], "L001")
        self.assertEqual(rows[0]["SapRef"], "sap-1")
        self.assertEqual(rows[0]["Nome Cliente"], "Cliente A")
        self.assertEqual(rows[0]["Localizacao Origem"], "Patio A")
        self.client.find.assert_not_called()

    def test_sync_tables_deduplicates_and_defers_virtual_tables(self):
        ordered = TerminalService._ordered_sync_names(
            ["Estoque Atual", "Coleta Saída", "Coleta Saída", "Coleta Saída Enxuta"]
        )

        self.assertEqual(ordered, ["Coleta Saída", "Estoque Atual", "Coleta Saída Enxuta"])


    def test_sync_tables_blocks_reports_pages_and_backups(self):
        ordered = TerminalService._ordered_sync_names(
            ["Agendamentos", "Pagina80", "Relatorios", "Frete carreteiro BackUp", "Descarga"]
        )

        self.assertEqual(ordered, ["Agendamentos", "Descarga"])

    def test_sync_tables_uses_batch_find_when_available(self):
        class BatchClient:
            def __init__(self):
                self.calls = []

            def find_many(self, table_names, *, limits=None):
                self.calls.append(list(table_names))
                self.limits = dict(limits or {})
                return {
                    "Agendamentos": [{"_Id": "a1", "Transporte": "T1"}],
                    "Descarga": [{"_Id": "d1", "Transporte": "D1"}],
                }

            def find(self, *_args, **_kwargs):
                raise AssertionError("sync_tables should use find_many")

        client = BatchClient()
        service = TerminalService(client, cache=self.cache)

        results = service.sync_tables(["Agendamentos", "Descarga"])

        self.assertEqual(client.calls, [["Agendamentos", "Descarga"]])
        self.assertEqual(client.limits["Agendamentos"], 2500)
        self.assertEqual([result["row_count"] for result in results], [1, 1])
        self.assertTrue(self.cache.has_table("Agendamentos"))
        self.assertTrue(self.cache.has_table("Descarga"))

    def test_checklist_normalizado_combines_checklist_sources(self):
        self.cache.replace_table(
            "CheckList Carregamento",
            [{"Chave": "chk-1", "Transporte": "TR-1", "Status": "OK", "Operador": "Ana"}],
        )
        self.cache.replace_table(
            "CheckList descarga",
            [{"Chave": "chk-2", "Transporte": "TR-2", "ChecklistOk": "Nao", "Conferente": "Joao"}],
        )

        meta = self.service.sync_table("Checklist Normalizado")
        rows = self.service.fetch_rows("Checklist Normalizado")

        self.assertEqual(meta["row_count"], 2)
        self.assertEqual({row["Tipo Checklist"] for row in rows}, {"Carregamento", "Descarga"})
        self.assertIn("ChecklistOk", rows[1]["Pendencias"])

    def test_devolucoes_sigot_combines_devolution_sources(self):
        self.cache.replace_table("Base de Lotes", [{"Row Id": "sap-1", "Lote": "L001"}])
        self.cache.replace_table("Clientes", [{"CNPJ": "111", "CLIENTE": "Cliente A"}])
        self.cache.replace_table(
            "Entrada de lotes",
            [
                {
                    "Chave": "ent-1",
                    "Lotes": "L001",
                    "Cliente": "111",
                    "NFEDevolutiva": "9001",
                    "DataDevolucao": "16/07/2026",
                    "Carregamento": "TR-1",
                }
            ],
        )

        meta = self.service.sync_table("Devolucoes SIGOT")
        rows = self.service.fetch_rows("Devolucoes SIGOT")

        self.assertEqual(meta["row_count"], 1)
        self.assertEqual(rows[0]["Lote"], "L001")
        self.assertEqual(rows[0]["SapRef"], "sap-1")
        self.assertEqual(rows[0]["Nome Cliente"], "Cliente A")

    def test_homologacao_sigot_reports_core_checks(self):
        meta = self.service.sync_table("Homologacao SIGOT")
        rows = self.service.fetch_rows("Homologacao SIGOT")

        self.assertGreaterEqual(meta["row_count"], 12)
        self.assertIn("Views obrigatorias SIGOT", {row["Frente"] for row in rows})
        requisitos = [row for row in rows if row["ItemId"] == "requisitos_amb2026_sigot"]
        self.assertEqual(requisitos[0]["Status"], "Aprovado")

    def test_requisitos_amb2026_sigot_materializes_contract_checklist(self):
        meta = self.service.sync_table("Requisitos AMB2026 SIGOT")
        rows = self.service.fetch_rows("Requisitos AMB2026 SIGOT")

        self.assertEqual(meta["row_count"], 52)
        by_id = {row["RequisitoId"]: row for row in rows}
        self.assertIn("REQ-01", by_id)
        self.assertIn("REQ-52", by_id)
        self.assertEqual(by_id["REQ-11"]["Prioridade"], "CRITICA")
        self.assertEqual(by_id["REQ-34"]["Status Cliente"], "Ausente")

    def test_sync_equipment_table_uses_equipment_governance_sheet(self):
        self.equipment_service.find_rows.return_value = [
            {"EquipamentoId": "eq-1", "Codigo": "EMP-001", "Descricao": "Empilhadeira"}
        ]

        meta = self.service.sync_table("Equipamentos")
        rows = self.service.fetch_rows("Equipamentos")

        self.assertEqual(meta["row_count"], 1)
        self.assertEqual(rows[0]["Codigo"], "EMP-001")
        self.equipment_service.find_rows.assert_called_once_with("Equipamentos")
        self.client.find.assert_not_called()

    def test_add_equipment_event_generates_key_and_uses_equipment_service(self):
        self.equipment_service.add_rows.side_effect = lambda _table, rows: rows

        result = self.service.add_rows(
            "Manutencoes",
            [{"EquipamentoId": "eq-1", "TipoManutencao": "Preventiva"}],
        )

        self.assertTrue(result[0]["ManutencaoId"])
        self.equipment_service.add_rows.assert_called_once()
        self.client.add.assert_not_called()


class SQLiteTerminalClientTests(unittest.TestCase):
    def setUp(self):
        self.database = MemoryDatabase()
        self.cache = AppSheetCacheRepository(self.database)
        self.client = SQLiteTerminalClient(self.cache)

    def tearDown(self):
        self.database.close()

    def test_find_reads_from_sqlite_cache_and_applies_key_filter(self):
        self.cache.replace_table(
            "Agendamentos",
            [
                {"_Id": "a1", "Transporte": "T1", "_RowNumber": "1"},
                {"_Id": "a2", "Transporte": "T2", "_RowNumber": "2"},
            ],
        )

        rows = self.client.find("Agendamentos", keys=[{"_Id": "a2"}])

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["Transporte"], "T2")

    def test_add_edit_and_delete_update_sqlite_cache(self):
        added = self.client.add("Agendamentos", [{"_Id": "a1", "Status": "Novo"}])
        self.assertEqual(added[0]["Status"], "Novo")

        self.client.edit("Agendamentos", [{"_Id": "a1", "Status": "Atualizado"}])
        rows = self.client.find("Agendamentos", keys=[{"_Id": "a1"}])
        self.assertEqual(rows[0]["Status"], "Atualizado")

        self.client.delete("Agendamentos", [{"_Id": "a1"}])
        self.assertEqual(self.client.find("Agendamentos"), [])


if __name__ == "__main__":
    unittest.main()
