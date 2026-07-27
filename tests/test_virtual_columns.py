import unittest
from datetime import date

from app.services.appsheet.formula_engine import FormulaEngine
from app.services.appsheet.terminal_service import TerminalService
from app.services.appsheet.virtual_columns import (
    compute_color,
    compute_descarga_nome_motorista,
    compute_descarga_status_cor,
    compute_descarga_status_transporte,
    compute_nome_cliente,
    enrich_descarga_row,
    enrich_programacao_row,
)


class VirtualColumnsTests(unittest.TestCase):
    def test_nome_cliente_formula(self):
        row = {
            "Cliente": "MUBEA",
            "Data de Carregamento": "06/07/2026",
            "Data de entrega": "06/07/2026",
        }
        self.assertEqual(
            compute_nome_cliente(row),
            "MUBEA - 6/7/2026 à 6/7/2026",
        )

    def test_enrich_aliases_dates(self):
        row = enrich_programacao_row(
            {
                "Cliente": "TEKFOR",
                "Data de Carregamento": "10/07/2026",
                "Data de entrega": "11/07/2026",
            }
        )
        self.assertEqual(row["Data inicial"], "10/07/2026")
        self.assertEqual(row["Data Final"], "11/07/2026")
        self.assertIn("TEKFOR", row["Nome Cliente"])

    def test_color_red_when_no_agendamentos(self):
        color = compute_color({}, prioridades=[], agendamentos=[])
        self.assertEqual(color, "Red")

    def test_descarga_status_cor_formula(self):
        self.assertEqual(
            compute_descarga_status_cor({"Final Carregamento": "03/07/2026 08:20:00"}),
            "Green",
        )
        self.assertEqual(
            compute_descarga_status_cor({"Início Carregamento": "03/07/2026 07:33:00"}),
            "White",
        )
        self.assertEqual(
            compute_descarga_status_cor({"Hora Chegada": "03/07/2026 07:33:00"}),
            "Black",
        )
        self.assertEqual(
            compute_descarga_status_cor({"CampoLivre2": "03/07/2026 07:00:00"}),
            "Orange",
        )
        self.assertEqual(compute_descarga_status_cor({"CampoLivre1": "03/07/2026"}), "Yellow")
        self.assertEqual(compute_descarga_status_cor({}), "Red")

    def test_descarga_status_transporte_formula(self):
        self.assertEqual(
            compute_descarga_status_transporte(
                {"Final Carregamento": "03/07/2026 08:20:00"}
            ),
            "Descarga finalizada",
        )
        self.assertEqual(
            compute_descarga_status_transporte({"CampoLivre2": "03/07/2026 07:00:00"}),
            "Aguardando Motorista",
        )

    def test_descarga_nome_motorista_formula(self):
        label = compute_descarga_nome_motorista(
            {
                "Carreta 1": "LFM7257",
                "Tipo da carreta": "LS 03 EIXOS",
                "Agendamento aprovado?": "TRUE",
            },
            motorista={"Nome": "João Silva"},
        )
        self.assertEqual(
            label,
            "JOÃO SILVA - LFM7257 - LS 03 EIXOS - Aprovado",
        )

    def test_enrich_descarga_row_virtuals(self):
        row = enrich_descarga_row(
            {
                "CampoLivre2": "03/07/2026 07:00:00",
                "CampoLivre1": "03/07/2026",
                "Final Carregamento": "03/07/2026 08:20:00",
                "Carreta 1": "ABC1234",
                "Tipo da carreta": "LS",
                "Agendamento aprovado?": "TRUE",
                "Motorista": "123",
            },
            row_provider=lambda _t: [{"CPF": "123", "Nome": "Maria", "CNH": "999"}],
        )
        self.assertEqual(row["StatusCor"], "Green")
        self.assertEqual(row["Status do transporte"], "Descarga finalizada")
        self.assertEqual(row["Data/Hora"], "03/07/2026 07:00:00")
        self.assertIn("MARIA", row["Nome Motorista"])
        self.assertEqual(row["CNH Motorista"], "999")

    def test_prioridade_material_autofills_description_and_stock(self):
        data = {
            "Produtos": [
                {"Material": "MAT-1", "Descrição": "Barra trefilada"},
            ],
            "Programações": [
                {"Chave": "PRG-1", "Cliente": "CLI-A"},
            ],
            "Estoque Atual": [
                {
                    "Material": "MAT-1",
                    "Nome Cliente": "CLI-A",
                    "Peso Atual": "10",
                    "Status Operacional": "Disponível",
                },
                {
                    "Material": "MAT-1",
                    "Nome Cliente": "CLI-A",
                    "Peso Atual": "5",
                    "Status Operacional": "Disponível",
                },
                {
                    "Material": "MAT-1",
                    "Nome Cliente": "CLI-B",
                    "Peso Atual": "99",
                    "Status Operacional": "Disponível",
                },
            ],
        }
        engine = FormulaEngine(lambda table: data.get(table, []))

        row = engine.apply(
            "Prioridades Materiais",
            {"Programação": "PRG-1", "Material": "MAT-1"},
            changed_column="Material",
        )

        self.assertEqual(row["Info1"], "Barra trefilada")
        self.assertEqual(row["Quantidade em estoque"], "15")


class SyncNewestRowsTests(unittest.TestCase):
    def test_select_newest_keeps_highest_row_numbers(self):
        rows = [{"_RowNumber": i, "v": i} for i in range(1, 21)]
        selected = TerminalService._select_newest_rows(rows, 5)
        self.assertEqual([r["_RowNumber"] for r in selected], [16, 17, 18, 19, 20])


if __name__ == "__main__":
    unittest.main()
