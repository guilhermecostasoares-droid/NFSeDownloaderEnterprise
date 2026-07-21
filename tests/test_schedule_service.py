import unittest
from datetime import date, datetime
from unittest.mock import MagicMock

from app.services.appsheet.schedule_service import (
    SCHEDULE_SOURCES,
    ScheduleService,
    build_schedule_event,
    parse_appsheet_datetime,
    parse_duration,
    record_matches_day,
    resolve_color_hex,
)
from app.services.appsheet.table_views import TableReference, display_columns_for, references_for
from app.services.appsheet.terminal_service import TerminalService


class ScheduleServiceTests(unittest.TestCase):
    def test_parse_brazilian_date_july_10(self):
        parsed = parse_appsheet_datetime("10/07/2026 14:30:00")
        self.assertEqual(parsed, datetime(2026, 7, 10, 14, 30, 0))

    def test_parse_brazilian_ambiguous_july_6(self):
        # Sheets pt-BR: 06/07 = 6 de julho (não 7 de junho)
        parsed = parse_appsheet_datetime("06/07/2023 00:00:00")
        self.assertEqual(parsed, datetime(2023, 7, 6, 0, 0, 0))

    def test_parse_brazilian_september_10(self):
        parsed = parse_appsheet_datetime("10/09/2024 14:00:00")
        self.assertEqual(parsed, datetime(2024, 9, 10, 14, 0, 0))

    def test_parse_us_unambiguous_june_30(self):
        # Segundo número > 12 só existe em MM/DD
        parsed = parse_appsheet_datetime("06/30/2026 10:00:00")
        self.assertEqual(parsed, datetime(2026, 6, 30, 10, 0, 0))

    def test_parse_duration_from_seconds(self):
        delta = parse_duration(3540, "")
        self.assertEqual(delta.total_seconds(), 3540)

    def test_parse_duration_from_hms_text(self):
        delta = parse_duration("", "01:38:00")
        self.assertEqual(delta.total_seconds(), 5880)

    def test_resolve_color_hex_from_cor_field(self):
        self.assertEqual(resolve_color_hex("Laranja"), "#f59e0b")
        self.assertEqual(resolve_color_hex("Verde claro"), "#22c55e")

    def test_resolve_color_hex_prefers_status_over_cor(self):
        # Cor Laranja seria laranja; status manda
        self.assertEqual(resolve_color_hex("Laranja", "Aguardando Motorista"), "#eab308")
        self.assertEqual(resolve_color_hex("White", "Descarregando"), "#3b82f6")
        self.assertEqual(resolve_color_hex("Orange", "Carregando"), "#3b82f6")
        self.assertEqual(resolve_color_hex("Green", "Descarga finalizada"), "#94a3b8")

    def test_record_matches_day_on_data_agendamento(self):
        row = {"Data Agendamento": "10/07/2026 11:00:00"}
        self.assertTrue(record_matches_day(row, ("Data Agendamento", "Data/Hora"), date(2026, 7, 10)))

    def test_build_carregamento_event_uses_data_agendamento(self):
        source = SCHEDULE_SOURCES[0]
        self.assertEqual(source.start_field, "DataAgendamento")
        row = {
            "TransporteId": "abc",
            "TipoOperacao": "Carregamento",
            "DataAgendamento": "10/07/2026 11:00:00",
            "MotoristaId": "JOAO SILVA - Carga Marcada",
            "Status": "Carregando",
        }
        event = build_schedule_event(row, source)
        self.assertIsNotNone(event)
        self.assertEqual(event.start.month, 7)
        self.assertEqual(event.start.day, 10)
        # Em processo → azul (status), não a Cor Laranja
        self.assertEqual(event.color_hex, "#3b82f6")

    def test_build_descarga_event_uses_unified_schedule_fields(self):
        source = SCHEDULE_SOURCES[1]
        self.assertEqual(source.start_field, "DataAgendamento")
        self.assertEqual(source.fallback_start_field, "DataPrevista")
        row = {
            "TransporteId": "xyz",
            "TipoOperacao": "Descarga",
            "DataAgendamento": "02/07/2026 08:00:00",
            "MotoristaId": "MOTORISTA TESTE",
            "Status": "Aguardando Motorista",
        }
        event = build_schedule_event(row, source)
        self.assertIsNotNone(event)
        self.assertEqual(event.start, datetime(2026, 7, 2, 8, 0, 0))
        # Aguardando motorista → amarelo (status), não StatusCor Orange
        self.assertEqual(event.color_hex, "#eab308")
        self.assertEqual(event.title, "MOTORISTA TESTE")

    def test_fetch_month_events_buckets_by_day(self):
        source = SCHEDULE_SOURCES[0]
        rows = [
            {
                "TransporteId": "1", "TipoOperacao": "Carregamento",
                "DataAgendamento": "10/07/2026 11:00:00", "MotoristaId": "A",
                "Status": "Carregando",
            },
            {
                "TransporteId": "2", "TipoOperacao": "Carregamento",
                "DataAgendamento": "15/07/2026 09:00:00", "MotoristaId": "B",
                "Status": "Aprovado",
            },
            {
                "TransporteId": "3", "TipoOperacao": "Carregamento",
                "DataAgendamento": "01/08/2026 09:00:00", "MotoristaId": "C",
                "Status": "Aguardando",
            },
        ]
        service = ScheduleService(row_provider=lambda _t: rows)
        buckets = service.fetch_month_events(source, date(2026, 7, 1))
        self.assertEqual(set(buckets.keys()), {date(2026, 7, 10), date(2026, 7, 15)})
        self.assertEqual(len(buckets[date(2026, 7, 10)]), 1)


class TableViewsTests(unittest.TestCase):
    def test_entradas_display_hides_related(self):
        columns = display_columns_for(
            "Entradas",
            ["NF", "Related Entrada de lotes", "Refresh", "Status", "CampoLivre1"],
        )
        self.assertIn("NF", columns)
        self.assertNotIn("Related Entrada de lotes", columns)
        self.assertNotIn("Refresh", columns)

    def test_nfevigente_reference_exists(self):
        refs = references_for("Entrada de lotes")
        targets = {(ref.target_table, ref.target_column, ref.source_column) for ref in refs}
        self.assertIn(("Entradas", "Row Id", "NFEVigente"), targets)

    def test_descarga_related_uses_id_and_transporte_entrada(self):
        refs = references_for("Descarga")
        lotes = next(ref for ref in refs if ref.target_table == "Entrada de lotes")
        self.assertEqual(lotes.source_column, "_Id")
        self.assertEqual(lotes.target_column, "TransporteEntrada")
        self.assertEqual(lotes.related_list_column, "Related Lotes")
        self.assertTrue(lotes.reverse)
        base = next(ref for ref in refs if ref.target_table == "Base de Lotes")
        self.assertEqual(base.target_column, "Transporte")
        nfs = next(ref for ref in refs if ref.target_table == "Entradas")
        self.assertEqual(nfs.target_column, "Transporte de Entrada")

    def test_agendamentos_related_uses_carregamento(self):
        refs = references_for("Agendamentos")
        lotes = next(ref for ref in refs if ref.target_table == "Entrada de lotes")
        self.assertEqual(lotes.source_column, "_Id")
        self.assertEqual(lotes.target_column, "Carregamento")
        self.assertEqual(lotes.related_list_column, "Related Lotes")
        nfs = next(ref for ref in refs if ref.target_table == "Entradas")
        self.assertEqual(nfs.target_column, "Carregamento")
        self.assertEqual(nfs.related_list_column, "Notas Fiscais")
        coleta = next(ref for ref in refs if ref.target_table == "Coleta Saída")
        self.assertEqual(coleta.related_list_column, "Related Coleta Saídas")

    def test_entradas_has_reverse_lotes_reference(self):
        refs = references_for("Entradas")
        labels = [ref.label for ref in refs]
        self.assertTrue(any("lotes" in label.lower() for label in labels))


class TerminalServiceRelationTests(unittest.TestCase):
    def test_find_related_matches_nfevigente(self):
        client = MagicMock()
        service = TerminalService(client)
        service._load_rows = MagicMock(
            return_value=[
                {"Chave": "L1", "NFEVigente": "NF-1", "Lotes": "L1"},
                {"Chave": "L2", "NFEVigente": "NF-2", "Lotes": "L2"},
                {"Chave": "L3", "NFEVigente": "NF-1", "Lotes": "L3"},
            ]
        )
        reference = TableReference(
            source_column="Row Id",
            target_table="Entrada de lotes",
            target_column="NFEVigente",
            label="Ver lotes",
            reverse=True,
        )
        matched = service.find_related(reference, {"Row Id": "NF-1"})
        self.assertEqual(len(matched), 2)
        self.assertEqual({row["Chave"] for row in matched}, {"L1", "L3"})

    def test_find_related_descarga_by_id_and_related_keys(self):
        client = MagicMock()
        service = TerminalService(client)
        service._load_rows = MagicMock(
            return_value=[
                {"Chave": "L1abc", "Lotes": "L1", "TransporteEntrada": "abc"},
                {"Chave": "L2xyz", "Lotes": "L2", "TransporteEntrada": "xyz"},
                {"Chave": "L3abc", "Lotes": "L3", "TransporteEntrada": "abc"},
            ]
        )
        reference = TableReference(
            source_column="_Id",
            target_table="Entrada de lotes",
            target_column="TransporteEntrada",
            label="Ver lotes da descarga",
            reverse=True,
            related_list_column="Related Lotes",
            target_key_columns=("Chave", "Lotes", "_Id"),
        )
        matched = service.find_related(
            reference,
            {
                "_Id": "abc",
                "Related Lotes": "L1abc , L3abc",
            },
        )
        self.assertEqual(len(matched), 2)
        self.assertEqual({row["Chave"] for row in matched}, {"L1abc", "L3abc"})

    def test_find_related_agendamentos_lotes_by_carregamento(self):
        client = MagicMock()
        service = TerminalService(client)
        service._load_rows = MagicMock(
            return_value=[
                {"Chave": "L1", "Lotes": "L1", "Carregamento": "AG-1"},
                {"Chave": "L2", "Lotes": "L2", "Carregamento": "AG-2"},
                {"Chave": "L3", "Lotes": "L3", "Carregamento": "AG-1"},
            ]
        )
        reference = TableReference(
            source_column="_Id",
            target_table="Entrada de lotes",
            target_column="Carregamento",
            label="Ver lotes do transporte",
            reverse=True,
            related_list_column="Related Lotes",
            target_key_columns=("Chave", "Lotes", "_Id"),
        )
        matched = service.find_related(
            reference,
            {"_Id": "AG-1", "Related Lotes": ""},
            ensure_cache=False,
        )
        self.assertEqual(len(matched), 2)
        self.assertEqual({row["Chave"] for row in matched}, {"L1", "L3"})

    def test_find_related_agendamentos_nfs_via_nfevigente(self):
        client = MagicMock()
        service = TerminalService(client)

        def load_rows(table_name, limit=None, force_remote=False):
            if table_name == "Entrada de lotes":
                return [
                    {
                        "Chave": "L1",
                        "Carregamento": "AG-1",
                        "NFEVigente": "NF-ROW-1",
                        "NF": "2049653",
                    },
                    {
                        "Chave": "L2",
                        "Carregamento": "AG-1",
                        "NFEVigente": "NF-ROW-2",
                        "NF": "2049654",
                    },
                    {
                        "Chave": "L3",
                        "Carregamento": "AG-9",
                        "NFEVigente": "NF-ROW-9",
                        "NF": "1",
                    },
                ]
            if table_name == "Entradas":
                return [
                    {"Row Id": "NF-ROW-1", "NF": "2049653", "Carregamento": ""},
                    {"Row Id": "NF-ROW-2", "NF": "2049654", "Carregamento": ""},
                    {"Row Id": "NF-ROW-9", "NF": "1", "Carregamento": ""},
                ]
            return []

        service._load_rows = MagicMock(side_effect=load_rows)
        reference = TableReference(
            source_column="_Id",
            target_table="Entradas",
            target_column="Carregamento",
            label="Ver NFs do carregamento",
            reverse=True,
            related_list_column="Notas Fiscais",
            target_key_columns=("Row Id", "Key", "_Id", "NF"),
        )
        matched = service.find_related(
            reference,
            {"_Id": "AG-1"},
            ensure_cache=False,
        )
        self.assertEqual({row["NF"] for row in matched}, {"2049653", "2049654"})

    def test_find_related_descarga_nfs_by_transporte_entrada_id_only(self):
        client = MagicMock()
        service = TerminalService(client)
        service._load_rows = MagicMock(
            return_value=[
                {
                    "Row Id": "NF1",
                    "NF": "2067605",
                    "Transporte de Entrada": "abc",
                    "Transporte": "6102595677",
                },
                {
                    "Row Id": "NF2",
                    "NF": "999",
                    "Transporte de Entrada": "other",
                    "Transporte": "6102595677",
                },
            ]
        )
        reference = TableReference(
            source_column="_Id",
            target_table="Entradas",
            target_column="Transporte de Entrada",
            label="Ver NFs da descarga",
            reverse=True,
            related_list_column="Related Entradas",
            target_key_columns=("Row Id", "Key", "_Id", "NF"),
        )
        matched = service.find_related(
            reference,
            {"_Id": "abc", "Transporte": "6102595677"},
            ensure_cache=False,
        )
        self.assertEqual(len(matched), 1)
        self.assertEqual(matched[0]["NF"], "2067605")

    def test_find_related_base_lotes_by_transporte(self):
        client = MagicMock()
        service = TerminalService(client)
        service._load_rows = MagicMock(
            return_value=[
                {"Row Id": "B1", "Lote": "0923", "Transporte": "6102595677"},
                {"Row Id": "B2", "Lote": "0924", "Descarga": "abc", "Transporte": ""},
                {"Row Id": "B3", "Lote": "0999", "Transporte": "x"},
            ]
        )
        reference = TableReference(
            source_column="_Id",
            target_table="Base de Lotes",
            target_column="Transporte",
            label="Romaneio",
            reverse=True,
            target_key_columns=("Row Id", "Lote", "_Id"),
        )
        matched = service.find_related(
            reference,
            {"_Id": "abc", "Transporte": "6102595677"},
            ensure_cache=False,
        )
        self.assertEqual({row["Lote"] for row in matched}, {"0923", "0924"})

    def test_prepare_new_row_generates_ids(self):
        client = MagicMock()
        service = TerminalService(client)
        table = service.manifest.get_table("Entradas")
        self.assertIsNotNone(table)
        payload = service.prepare_new_row("Entradas", {"NF": "123"})
        self.assertTrue(payload.get("Row Id"))
        self.assertEqual(payload["NF"], "123")

    def test_transportes_related_matches_legacy_id(self):
        client = MagicMock()
        service = TerminalService(client)
        service._load_rows = MagicMock(
            return_value=[
                {"NotaFiscalId": "N1", "TransporteId": "legacy-7"},
                {"NotaFiscalId": "N2", "TransporteId": "other"},
            ]
        )
        reference = next(
            ref
            for ref in references_for("Transportes")
            if ref.target_table == "Notas Fiscais Transporte"
        )
        matched = service.find_related(
            reference,
            {"TransporteId": "TRN-NEW", "IdLegado": "legacy-7"},
        )
        self.assertEqual([row["NotaFiscalId"] for row in matched], ["N1"])

    def test_descarga_normalization_moves_datetime_and_fixes_destination(self):
        service = TerminalService(MagicMock())
        row = service._normalize_transport_row(
            {
                "TipoOperacao": "Descarga",
                "DataPrevista": "16/07/2026",
                "Destino": "16/07/2026 08:00:00",
            }
        )
        self.assertEqual(row["DataPrevista"], "16/07/2026 08:00:00")
        self.assertEqual(row["Destino"], "25284506000443")

    def test_find_transport_accepts_legacy_id_and_returns_labels(self):
        service = TerminalService(MagicMock())
        service._load_rows = MagicMock(
            return_value=[
                {
                    "TransporteId": "TRN-1",
                    "IdLegado": "LEG-1",
                    "NumeroTransporte": "610",
                    "TipoOperacao": "Carregamento",
                }
            ]
        )
        service._enrich_display_rows = MagicMock(
            side_effect=lambda _table, rows: [
                {**rows[0], "__display__Destino": "Cliente destino"}
            ]
        )
        row = service.find_transport({"TransporteId": "OLD", "IdLegado": "LEG-1"})
        self.assertEqual(row["TransporteId"], "TRN-1")
        self.assertEqual(row["__display__Destino"], "Cliente destino")

    def test_transport_photos_merge_canonical_and_legacy(self):
        service = TerminalService(MagicMock())

        def load_rows(table_name, limit=None, force_remote=False):
            if table_name == "Fotos Transporte":
                return [{"FotoId": "F1", "TransporteId": "TRN-1", "Imagem": "a.jpg"}]
            if table_name == "Registros Fotográficos Carregamentos":
                return [{"Row Id": "F2", "Carregamento": "LEG-1", "Imagem": "b.jpg"}]
            return []

        service._load_rows = MagicMock(side_effect=load_rows)
        reference = next(
            ref
            for ref in references_for("Transportes")
            if ref.target_table == "Fotos Transporte"
        )
        rows = service.find_related(
            reference,
            {"TransporteId": "TRN-1", "IdLegado": "LEG-1"},
        )
        self.assertEqual({row["FotoId"] for row in rows}, {"F1", "F2"})

    def test_transport_invoices_include_legacy_invoice_linked_by_lot(self):
        service = TerminalService(MagicMock())

        def load_rows(table_name, limit=None, force_remote=False):
            if table_name == "Notas Fiscais Transporte":
                return []
            if table_name == "Entrada de lotes":
                return [
                    {
                        "Carregamento": "LEG-1",
                        "Lotes": "LOT-1",
                        "NFEVigente": "NF-ROW-1",
                        "NF": "2051654",
                    }
                ]
            if table_name == "Entradas":
                return [
                    {
                        "Row Id": "NF-ROW-1",
                        "NF": "2051654",
                        "Nome Cliente": "CLIENTE TESTE",
                        "Peso Nf-e": "16580",
                    }
                ]
            return []

        service._load_rows = MagicMock(side_effect=load_rows)
        reference = next(
            ref
            for ref in references_for("Transportes")
            if ref.target_table == "Notas Fiscais Transporte"
        )
        rows = service.find_related(
            reference,
            {"TransporteId": "TRN-1", "IdLegado": "LEG-1"},
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["Numero"], "2051654")
        self.assertEqual(rows[0]["DestinatarioNome"], "CLIENTE TESTE")


if __name__ == "__main__":
    unittest.main()
