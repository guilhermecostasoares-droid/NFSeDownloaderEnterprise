import unittest

from app.services.appsheet.canonical_operations import (
    build_lote_notas_fiscais_rows,
    build_lotes_operacionais_rows,
    build_notas_fiscais_rows,
    build_notas_rows,
    build_operadores_ativos_rows,
    build_transportes_rows,
    build_veiculos_rows,
)
from app.services.appsheet.estoque_atual import build_estoque_atual_rows
from app.services.appsheet.lotes_operacionais import (
    _nota_fiscal_id,
    build_anomalias_lote_rows,
)


class CanonicalOperationsTests(unittest.TestCase):
    def test_transportes_unifies_operation_with_stable_ids(self):
        data = {
            "Agendamentos": [{"_Id": "A1", "Transporte": "10", "Status": "Ativo"}],
            "Transportes": [{"TransporteId": "D1", "NumeroTransporte": "11", "TipoOperacao": "Descarga"}],
        }
        rows = build_transportes_rows(lambda table: data.get(table, []))
        self.assertEqual({row["TipoOperacao"] for row in rows}, {"Carregamento"})
        self.assertEqual(len({row["TransporteId"] for row in rows}), 1)

    def test_vehicles_unifies_tractor_and_trailer_by_plate(self):
        data = {
            "Cavalos": [{"Cavalo": "ABC1D23", "Renavam": "1"}],
            "Carretas": [{"Carreta": "DEF4G56", "Data DUT Carreta": "2026-01-01"}],
        }
        rows = build_veiculos_rows(lambda table: data.get(table, []))
        self.assertEqual({row["TipoVeiculo"] for row in rows}, {"Cavalo", "Carreta"})
        self.assertTrue(all(row["VeiculoId"] for row in rows))

    def test_operators_are_derived_from_users_function(self):
        users = [
            {"Usuário": "ana", "Nome": "Ana", "Função": "Operador de Empilhadeira"},
            {"Usuário": "caio", "Nome": "Caio", "Função": "Operador de Patio"},
            {"Usuário": "bia", "Nome": "Bia", "Função": "Administrativo"},
        ]
        rows = build_operadores_ativos_rows(lambda table: users if table == "Users" else [])
        self.assertEqual([row["Nome"] for row in rows], ["Ana"])

    def test_stock_uses_status_fiscal_ag_re(self):
        data = {
            "Lotes Operacionais": [
                {
                    "Lote": "L1",
                    "StatusFiscal": "AG",
                    "NomeCliente": "ARMAZEM TSGJML",
                    "PesoAtual": "10",
                },
                {
                    "Lote": "L2",
                    "StatusFiscal": "RE",
                    "NomeCliente": "BBA CONTAGEM",
                    "PesoAtual": "20",
                },
            ]
        }
        rows = build_estoque_atual_rows(lambda table: data.get(table, []))
        by_lot = {row["Lote"]: row for row in rows}
        self.assertEqual(by_lot["L1"]["Status Fiscal"], "AG")
        self.assertEqual(by_lot["L2"]["Status Fiscal"], "RE")
        self.assertNotIn("Tipo Estoque", by_lot["L1"])

    def test_lot_invoices_keep_single_operational_lot_with_current_nf(self):
        data = {
            "Lotes Operacionais": [
                {
                    "Lote": "L100",
                    "LoteId": "L100",
                    "NFAtual": "200",
                    "NotaFiscalAtualId": "NF-200",
                    "Material": "M1",
                    "PesoAtual": "10",
                },
            ],
            "Notas Fiscais do Lote": [
                {"LoteNotaFiscalId": "LNF-1", "LoteId": "L100", "NotaFiscalId": "NF-100"},
                {"LoteNotaFiscalId": "LNF-2", "LoteId": "L100", "NotaFiscalId": "NF-200"},
            ],
            "Notas Fiscais Transporte": [
                {"NotaFiscalId": "NF-100", "Numero": "100", "TipoNota": "AG"},
                {
                    "NotaFiscalId": "NF-200",
                    "Numero": "200",
                    "TipoNota": "RE",
                    "DataRecepcao": "2026-07-21",
                },
            ],
        }

        invoices = build_lote_notas_fiscais_rows(lambda table: data.get(table, []))
        lots = build_lotes_operacionais_rows(lambda table: data.get(table, []))

        self.assertEqual(len(invoices), 2)
        self.assertEqual(len(lots), 1)
        self.assertEqual(lots[0]["NFAtual"], "200")

    def test_sales_invoice_anomaly_blocks_all_lots_from_same_invoice(self):
        data = {
            "Lotes Operacionais": [
                {"Lote": "L1", "LoteId": "L1", "NFAtual": "300", "NotaFiscalAtualId": "NF-300", "StatusFiscal": "RE"},
                {"Lote": "L2", "LoteId": "L2", "NFAtual": "300", "NotaFiscalAtualId": "NF-300", "StatusFiscal": "RE"},
            ],
            "Notas Fiscais do Lote": [
                {"LoteNotaFiscalId": "L1|300", "LoteId": "L1", "NotaFiscalId": "NF-300"},
                {"LoteNotaFiscalId": "L2|300", "LoteId": "L2", "NotaFiscalId": "NF-300"},
            ],
            "Eventos do Lote": [
                {
                    "EventoId": "AV1",
                    "Lote": "L1",
                    "Tipo Evento": "Anomalia",
                    "TipoAnomalia": "Amassado",
                    "Status": "Aberta",
                }
            ],
        }

        anomalies = build_anomalias_lote_rows(lambda table: data.get(table, []))
        lots = build_lotes_operacionais_rows(lambda table: data.get(table, []))

        self.assertEqual(anomalies[0]["BloqueiaNota"], "Sim")
        self.assertEqual({row["StatusBloqueio"] for row in lots}, {""})
        self.assertEqual({row["StatusOperacional"] for row in lots}, {""})
        self.assertEqual({row["StatusFiscal"] for row in lots}, {"RE"})

    def test_invoice_rollup_tracks_current_fiscal_and_operational_status(self):
        data = {
            "Lotes Operacionais": [
                {"Lote": "L1", "LoteId": "L1", "NFAtual": "400", "NotaFiscalAtualId": "NF-400", "PesoAtual": "10"},
                {"Lote": "L2", "LoteId": "L2", "NFAtual": "400", "NotaFiscalAtualId": "NF-400", "PesoAtual": "15"},
            ],
            "Notas Fiscais do Lote": [
                {"LoteNotaFiscalId": "L1|400", "LoteId": "L1", "NotaFiscalId": "NF-400"},
                {"LoteNotaFiscalId": "L2|400", "LoteId": "L2", "NotaFiscalId": "NF-400"},
            ],
            "Notas Fiscais Transporte": [
                {"NotaFiscalId": "NF-400", "Numero": "400", "TipoNota": "RE"},
            ],
            "Eventos do Lote": [
                {"EventoId": "C1", "Tipo Evento": "Entrada", "Lote": "L1", "Localizacao": "A1"},
                {"EventoId": "C2", "Tipo Evento": "Entrada", "Lote": "L2", "Localizacao": "A2"},
                {
                    "EventoId": "AV1",
                    "Lote": "L1",
                    "Tipo Evento": "Anomalia",
                    "TipoAnomalia": "Oxidacao",
                    "Status": "Aberta",
                },
            ],
        }

        links = build_lote_notas_fiscais_rows(lambda table: data.get(table, []))
        invoices = build_notas_fiscais_rows(lambda table: data.get(table, []))

        self.assertEqual(len(links), 2)
        self.assertEqual(invoices[0]["NF"], "400")
        self.assertEqual(invoices[0]["NotaFiscalId"], "NF-400")
        self.assertEqual(invoices[0]["QtdLotes"], "2")
        self.assertEqual(invoices[0]["QtdLotesNOK"], "1")
        self.assertEqual(invoices[0]["StatusFiscal"], "Bloqueado")
        self.assertEqual(invoices[0]["StatusOperacional"], "NOK")

    def test_nota_fiscal_id_uses_access_key_when_available(self):
        chave = "31260712345678000123550010000001231000001234"
        self.assertEqual(
            _nota_fiscal_id({"ChaveAcesso": chave, "Numero": "123"}),
            chave,
        )
        self.assertEqual(
            _nota_fiscal_id({"NF": "2054297"}),
            "NF-2054297",
        )

    def test_transport_invoice_rows_use_access_key_as_id(self):
        chave = "31260712345678000123550010000001231000001234"
        data = {
            "Notas Fiscais Transporte": [
                {
                    "TransporteId": "TR-1",
                    "Numero": "123",
                    "ChaveAcesso": chave,
                }
            ]
        }
        rows = build_notas_rows(lambda table: data.get(table, []))
        self.assertEqual(rows[0]["NotaFiscalId"], chave)
        self.assertEqual(rows[0]["ChaveAcesso"], chave)


if __name__ == "__main__":
    unittest.main()
