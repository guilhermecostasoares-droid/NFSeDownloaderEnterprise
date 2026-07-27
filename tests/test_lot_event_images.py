import unittest

from app.services.appsheet.appsheet_manifest import AppSheetManifest
from app.services.appsheet.lotes_operacionais import (
    ANOMALIA_IMAGENS_COLUMNS,
    IMAGENS_TABLE,
    TIPOS_ANOMALIA,
    build_anomalias_lote_rows,
    build_reclassificacoes_lote_rows,
)
from app.services.appsheet.table_views import references_for


class LotEventImagesTests(unittest.TestCase):
    def test_imagens_table_in_manifest(self):
        manifest = AppSheetManifest.load()
        table = manifest.get_table(IMAGENS_TABLE)
        self.assertIsNotNone(table)
        for column in ("EventoId", "TipoEvento", "TipoAnomalia", "Imagem", "SapRef", "Lote", "DataResolucao"):
            self.assertIsNotNone(table.column(column), column)
        self.assertIsNone(table.column("AnomaliaId"))
        self.assertEqual(table.key_columns, ("ImagemAnomaliaId",))
        data_resolucao = table.column("DataResolucao")
        self.assertEqual(data_resolucao.resolved_type().appsheet_type.value, "DateTime")

    def test_tipo_anomalia_is_enum_with_official_options(self):
        manifest = AppSheetManifest.load()
        table = manifest.get_table(IMAGENS_TABLE)
        column = table.column("TipoAnomalia")
        self.assertIsNotNone(column)
        type_info = column.resolved_type()
        self.assertEqual(type_info.appsheet_type.value, "Enum")
        self.assertEqual(type_info.enum_values, TIPOS_ANOMALIA)
        self.assertIn("002 - AVARIA", type_info.enum_values)
        self.assertIn("010 - AMARRILHO ROMPIDO", type_info.enum_values)

    def test_imagens_columns_schema(self):
        self.assertIn("EventoId", ANOMALIA_IMAGENS_COLUMNS)
        self.assertNotIn("AnomaliaId", ANOMALIA_IMAGENS_COLUMNS)
        self.assertIn("TipoAnomalia", ANOMALIA_IMAGENS_COLUMNS)
        self.assertIn("TipoEvento", ANOMALIA_IMAGENS_COLUMNS)
        self.assertIn("DataResolucao", ANOMALIA_IMAGENS_COLUMNS)
        self.assertEqual(len(TIPOS_ANOMALIA), 10)

    def test_lotes_operacionais_and_eventos_reference_imagens(self):
        base_targets = {ref.target_table for ref in references_for("Lotes Operacionais")}
        event_targets = {ref.target_table for ref in references_for("Eventos do Lote")}
        self.assertIn(IMAGENS_TABLE, base_targets)
        self.assertIn(IMAGENS_TABLE, event_targets)
        self.assertNotIn("Anomalias de Lote", base_targets)
        self.assertNotIn("Reclassificacoes de Lote", base_targets)

    def test_imagens_reference_only_eventos(self):
        targets = {ref.target_table for ref in references_for(IMAGENS_TABLE)}
        self.assertIn("Eventos do Lote", targets)
        self.assertNotIn("Anomalias de Lote", targets)

    def test_anomalia_built_from_eventos(self):
        def provider(name: str):
            if name == "Eventos do Lote":
                return [
                    {
                        "EventoId": "EVT-1",
                        "Lote": "L100",
                        "Tipo Evento": "Anomalia",
                        "Status": "Aberta",
                        "Observacao": "Avaria na bobina",
                        "Data Evento": "21/07/2026 10:00:00",
                    }
                ]
            if name in {"Base de Lotes", "Notas Fiscais Transporte", "Lotes Operacionais"}:
                return []
            return []

        rows = build_anomalias_lote_rows(provider)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["AnomaliaId"], "EVT-1")
        self.assertEqual(rows[0]["Lote"], "L100")
        self.assertEqual(rows[0]["OrigemRegistro"], "Eventos do Lote")

    def test_reclassificacao_built_from_eventos(self):
        def provider(name: str):
            if name == "Eventos do Lote":
                return [
                    {
                        "EventoId": "EVT-2",
                        "Lote": "L200",
                        "Tipo Evento": "Reclassificação",
                        "Status": "Registrada",
                        "Observacao": "Troca de etiqueta",
                        "LoteOriginal": "L200",
                        "LoteNovo": "L299",
                    }
                ]
            return []

        rows = build_reclassificacoes_lote_rows(provider)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["ReclassificacaoId"], "EVT-2")
        self.assertEqual(rows[0]["LoteOriginal"], "L200")
        self.assertEqual(rows[0]["LoteNovo"], "L299")

    def test_reclassificacao_keeps_lote_novo_from_event(self):
        def provider(name: str):
            if name == "Eventos do Lote":
                return [
                    {
                        "EventoId": "EVT-3",
                        "Lote": "L399",
                        "Tipo Evento": "Reclassificação",
                        "LoteOriginal": "L300",
                        "LoteNovo": "L399",
                    }
                ]
            return []

        rows = build_reclassificacoes_lote_rows(provider)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["LoteOriginal"], "L300")
        self.assertEqual(rows[0]["LoteNovo"], "L399")


if __name__ == "__main__":
    unittest.main()
