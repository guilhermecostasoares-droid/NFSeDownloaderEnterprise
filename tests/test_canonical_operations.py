import unittest

from app.services.appsheet.canonical_operations import (
    build_coletas_rows,
    build_operadores_ativos_rows,
    build_transportes_rows,
    build_veiculos_rows,
)
from app.services.appsheet.estoque_atual import build_estoque_atual_rows


class CanonicalOperationsTests(unittest.TestCase):
    def test_transportes_unifies_operation_with_stable_ids(self):
        data = {
            "Agendamentos": [{"_Id": "A1", "Transporte": "10", "Status": "Ativo"}],
            "Descarga": [{"_Id": "D1", "Transporte": "11", "Status": "Finalizado"}],
        }
        rows = build_transportes_rows(lambda table: data.get(table, []))
        self.assertEqual({row["TipoOperacao"] for row in rows}, {"Carregamento", "Descarga"})
        self.assertEqual(len({row["TransporteId"] for row in rows}), 2)

    def test_coletas_require_destination_only_for_entry_and_movement(self):
        data = {
            "Entrada de lotes": [{"ChaveRecepcao": "E1", "Lotes": "L1", "EndPatio": "Q1"}],
            "Coleta Saída": [{"ChaveSaida": "S1", "Lotes": "L1", "Transporte": "T2"}],
        }
        rows = build_coletas_rows(lambda table: data.get(table, []))
        by_type = {row["TipoEvento"]: row for row in rows}
        self.assertEqual(by_type["Entrada"]["EnderecoDestino"], "Q1")
        self.assertEqual(by_type["Saida"]["EnderecoDestino"], "")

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
            {"Usuário": "ana", "Nome": "Ana", "Função": "Operador de Patio"},
            {"Usuário": "bia", "Nome": "Bia", "Função": "Administrativo"},
        ]
        rows = build_operadores_ativos_rows(lambda table: users if table == "Users" else [])
        self.assertEqual([row["Nome"] for row in rows], ["Ana"])

    def test_stock_is_split_by_fiscal_status(self):
        data = {
            "Base de Lotes": [
                {"Lote": "L1", "Tipo NF": "AG", "Quantidade": "10"},
                {"Lote": "L2", "Tipo NF": "RE", "Quantidade": "20"},
            ]
        }
        rows = build_estoque_atual_rows(lambda table: data.get(table, []))
        by_lot = {row["Lote"]: row for row in rows}
        self.assertEqual(by_lot["L1"]["Tipo Estoque"], "Armazem")
        self.assertEqual(by_lot["L2"]["Tipo Estoque"], "Venda")


if __name__ == "__main__":
    unittest.main()
