import unittest
from datetime import date, datetime
from unittest.mock import MagicMock

from app.repositories.appsheet_cache_repository import AppSheetCacheRepository
from app.services.appsheet.data_policy import is_active_terminal_table
from app.services.appsheet.schedule_service import (
    SCHEDULE_SOURCES,
    ScheduleService,
    build_schedule_event,
    parse_appsheet_datetime,
    parse_duration,
    record_matches_day,
    resolve_color_hex,
)
from app.services.appsheet.table_views import (
    TableReference,
    detail_columns_for,
    display_columns_for,
    form_columns_for,
    references_for,
)
from app.services.appsheet.terminal_service import TerminalService
from tests.helpers import MemoryDatabase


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

    def test_build_carregamento_event_uses_agendamento_inicio(self):
        source = SCHEDULE_SOURCES[0]
        self.assertEqual(source.table, "Agendamentos")
        self.assertEqual(source.start_field, "InicioPrevisto")
        row = {
            "AgendamentoId": "ag-1",
            "TransporteId": "abc",
            "TipoOperacao": "Carregamento",
            "InicioPrevisto": "10/07/2026 11:00:00",
            "NumeroTransporte": "610",
            "Status": "Carregando",
        }
        event = build_schedule_event(row, source)
        self.assertIsNotNone(event)
        self.assertEqual(event.start.month, 7)
        self.assertEqual(event.start.day, 10)
        # Em processo → azul (status), não a Cor Laranja
        self.assertEqual(event.color_hex, "#3b82f6")

    def test_build_descarga_event_uses_unified_agendamento_fields(self):
        source = SCHEDULE_SOURCES[0]
        self.assertEqual(source.start_field, "InicioPrevisto")
        self.assertEqual(source.fallback_start_field, "DataAgendada")
        row = {
            "AgendamentoId": "ag-2",
            "TransporteId": "xyz",
            "TipoOperacao": "Descarga",
            "InicioPrevisto": "02/07/2026 08:00:00",
            "NumeroTransporte": "6102595677",
            "Status": "Aguardando Motorista",
        }
        event = build_schedule_event(row, source)
        self.assertIsNotNone(event)
        self.assertEqual(event.start, datetime(2026, 7, 2, 8, 0, 0))
        # Aguardando motorista → amarelo (status), não StatusCor Orange
        self.assertEqual(event.color_hex, "#eab308")
        self.assertIn("Descarga", event.title)
        self.assertIn("6102595677", event.title)

    def test_fetch_month_events_buckets_by_day(self):
        source = SCHEDULE_SOURCES[0]
        rows = [
            {
                "AgendamentoId": "1", "TransporteId": "1", "TipoOperacao": "Carregamento",
                "InicioPrevisto": "10/07/2026 11:00:00", "NumeroTransporte": "A",
                "Status": "Carregando",
            },
            {
                "AgendamentoId": "2", "TransporteId": "2", "TipoOperacao": "Descarga",
                "InicioPrevisto": "15/07/2026 09:00:00", "NumeroTransporte": "B",
                "Status": "Aprovado",
            },
            {
                "AgendamentoId": "3", "TransporteId": "3", "TipoOperacao": "Carregamento",
                "InicioPrevisto": "01/08/2026 09:00:00", "NumeroTransporte": "C",
                "Status": "Aguardando",
            },
        ]
        service = ScheduleService(row_provider=lambda _t: rows)
        buckets = service.fetch_month_events(source, date(2026, 7, 1))
        self.assertEqual(set(buckets.keys()), {date(2026, 7, 10), date(2026, 7, 15)})
        self.assertEqual(len(buckets[date(2026, 7, 10)]), 1)

    def test_suspended_transport_event_uses_day_without_appointment(self):
        source = SCHEDULE_SOURCES[0]
        row = {
            "TransporteId": "TR-1",
            "NumeroTransporte": "610",
            "TipoOperacao": "Carregamento",
            "Status": "Aguardando Agendamento",
            "InicioPrevisto": "21/07/2026",
            "__event_table_name": "Transportes",
        }

        event = build_schedule_event(row, source)

        self.assertIsNotNone(event)
        self.assertEqual(event.table_name, "Transportes")
        self.assertEqual(event.start, datetime(2026, 7, 21, 0, 0, 0))
        self.assertEqual(event.color_hex, "#eab308")


class TableViewsTests(unittest.TestCase):
    def test_notas_fiscais_display_hides_related(self):
        columns = display_columns_for(
            "Notas Fiscais Transporte",
            ["Numero", "Related Lotes Operacionais", "Refresh", "Status", "CampoLivre1"],
        )
        self.assertIn("Numero", columns)
        self.assertNotIn("Related Lotes Operacionais", columns)
        self.assertNotIn("Refresh", columns)

    def test_ids_are_hidden_from_display_detail_and_forms(self):
        all_columns = [
            "TransporteId",
            "AgendamentoId",
            "Chave",
            "Row Id",
            "_Id",
            "NumeroTransporte",
            "Cliente",
            "Lote",
            "NF",
        ]

        for columns in (
            display_columns_for("Transportes", all_columns),
            detail_columns_for("Transportes", all_columns),
            form_columns_for("Transportes", all_columns),
        ):
            self.assertNotIn("TransporteId", columns)
            self.assertNotIn("AgendamentoId", columns)
            self.assertNotIn("Chave", columns)
            self.assertNotIn("Row Id", columns)
            self.assertNotIn("_Id", columns)
            self.assertIn("NumeroTransporte", columns)

    def test_invoice_to_lotes_vinculo_reference_exists(self):
        refs = references_for("Notas Fiscais Transporte")
        targets = {(ref.target_table, ref.target_column, ref.source_column) for ref in refs}
        self.assertIn(("Notas Fiscais do Lote", "NF", "Numero"), targets)

    def test_transportes_related_uses_neon_children(self):
        refs = references_for("Transportes")
        lotes = next(ref for ref in refs if ref.target_table == "Lotes Operacionais")
        self.assertEqual(lotes.target_column, "Transportes")
        nfs = next(ref for ref in refs if ref.target_table == "Notas Fiscais Transporte")
        self.assertEqual(nfs.target_column, "TransporteId")
        eventos = next(ref for ref in refs if ref.target_table == "Eventos do Lote")
        self.assertEqual(eventos.target_column, "Transporte")

    def test_agendamentos_related_uses_carregamento(self):
        refs = references_for("Agendamentos")
        targets = {ref.target_table for ref in refs}
        self.assertIn("AgendamentoEventos", targets)
        self.assertIn("Transportes", targets)
        self.assertIn("Lotes Operacionais", targets)
        self.assertIn("Eventos do Lote", targets)
        eventos = next(ref for ref in refs if ref.target_table == "AgendamentoEventos")
        self.assertEqual(eventos.source_column, "AgendamentoId")
        self.assertEqual(eventos.target_column, "AgendamentoId")
        self.assertTrue(eventos.reverse)
        transporte = next(ref for ref in refs if ref.target_table == "Transportes")
        self.assertEqual(transporte.source_column, "TransporteId")
        self.assertFalse(transporte.reverse)

    def test_notas_fiscais_has_reverse_lotes_reference(self):
        refs = references_for("Notas Fiscais Transporte")
        labels = [ref.label for ref in refs]
        self.assertTrue(any("lotes" in label.lower() for label in labels))

    def test_programacoes_has_children_including_transportes(self):
        refs = references_for("Programações")
        targets = {(ref.target_table, ref.label) for ref in refs}
        self.assertIn(("Prioridades Materiais", "Materiais solicitados"), targets)
        self.assertIn(("Transportes", "Transportes"), targets)
        self.assertIn(("Agendamentos", "Agendamentos"), targets)

    def test_programacoes_tables_are_active_operational_tables(self):
        self.assertTrue(is_active_terminal_table("Programações"))
        self.assertTrue(is_active_terminal_table("Prioridades Materiais"))
        self.assertTrue(is_active_terminal_table("Eventos do Lote"))
        self.assertTrue(is_active_terminal_table("Lotes Operacionais"))


class TerminalServiceRelationTests(unittest.TestCase):
    def test_find_related_matches_invoice_number_to_lotes_operacionais(self):
        client = MagicMock()
        service = TerminalService(client)
        service._load_rows = MagicMock(
            return_value=[
                {"LoteId": "L1", "NFAtual": "100", "Lote": "L1"},
                {"LoteId": "L2", "NFAtual": "200", "Lote": "L2"},
                {"LoteId": "L3", "NFAtual": "100", "Lote": "L3"},
            ]
        )
        reference = TableReference(
            source_column="Numero",
            target_table="Lotes Operacionais",
            target_column="NFAtual",
            label="Ver lotes",
            reverse=True,
        )
        matched = service.find_related(reference, {"Numero": "100"})
        self.assertEqual(len(matched), 2)
        self.assertEqual({row["Lote"] for row in matched}, {"L1", "L3"})

    def test_find_related_transport_events_by_transport_id(self):
        client = MagicMock()
        service = TerminalService(client)
        service._load_rows = MagicMock(
            return_value=[
                {"EventoId": "E1", "Lote": "L1", "Transporte": "TR-1"},
                {"EventoId": "E2", "Lote": "L2", "Transporte": "TR-2"},
                {"EventoId": "E3", "Lote": "L3", "Transporte": "TR-1"},
            ]
        )
        reference = TableReference(
            source_column="TransporteId",
            target_table="Eventos do Lote",
            target_column="Transporte",
            label="Ver eventos do transporte",
            reverse=True,
            target_key_columns=("EventoId",),
        )
        matched = service.find_related(
            reference,
            {"TransporteId": "TR-1"},
        )
        self.assertEqual(len(matched), 2)
        self.assertEqual({row["EventoId"] for row in matched}, {"E1", "E3"})

    def test_find_related_transport_lotes_by_transportes_list(self):
        client = MagicMock()
        service = TerminalService(client)
        service._load_rows = MagicMock(
            return_value=[
                {"Lote": "L1", "Transportes": "TR-1, TR-9"},
                {"Lote": "L2", "Transportes": "TR-2"},
                {"Lote": "L3", "Transportes": "TR-9; TR-1"},
            ]
        )
        reference = next(
            ref
            for ref in references_for("Transportes")
            if ref.target_table == "Lotes Operacionais" and ref.source_column == "TransporteId"
        )
        matched = service.find_related(
            reference,
            {"TransporteId": "TR-1"},
            ensure_cache=False,
        )
        self.assertEqual(len(matched), 2)
        self.assertEqual({row["Lote"] for row in matched}, {"L1", "L3"})

    def test_find_related_transport_invoices_by_transport_id(self):
        client = MagicMock()
        service = TerminalService(client)
        service._load_rows = MagicMock(
            return_value=[
                {"NotaFiscalId": "NF-1", "Numero": "2049653", "TransporteId": "TR-1"},
                {"NotaFiscalId": "NF-2", "Numero": "2049654", "TransporteId": "TR-1"},
                {"NotaFiscalId": "NF-9", "Numero": "1", "TransporteId": "TR-9"},
            ]
        )
        reference = next(
            ref
            for ref in references_for("Transportes")
            if ref.target_table == "Notas Fiscais Transporte"
        )
        matched = service.find_related(
            reference,
            {"TransporteId": "TR-1"},
            ensure_cache=False,
        )
        self.assertEqual({row["Numero"] for row in matched}, {"2049653", "2049654"})

    def test_find_related_agendamento_events_by_agendamento_id(self):
        client = MagicMock()
        service = TerminalService(client)
        service._load_rows = MagicMock(
            return_value=[
                {"AgendamentoEventoId": "EV-1", "AgendamentoId": "AG-1", "Tipo": "Criado"},
                {"AgendamentoEventoId": "EV-2", "AgendamentoId": "AG-2", "Tipo": "Alterado"},
            ]
        )
        reference = TableReference(
            source_column="AgendamentoId",
            target_table="AgendamentoEventos",
            target_column="AgendamentoId",
            label="Eventos de agendamento",
            reverse=True,
            target_key_columns=("AgendamentoEventoId",),
        )
        matched = service.find_related(
            reference,
            {"AgendamentoId": "AG-1"},
            ensure_cache=False,
        )
        self.assertEqual(len(matched), 1)
        self.assertEqual(matched[0]["AgendamentoEventoId"], "EV-1")

    def test_find_related_lotes_operacionais_by_transporte(self):
        client = MagicMock()
        service = TerminalService(client)
        service._load_rows = MagicMock(
            return_value=[
                {"LoteId": "B1", "Lote": "0923", "Transportes": "6102595677"},
                {"LoteId": "B2", "Lote": "0924", "Transportes": "abc"},
                {"LoteId": "B3", "Lote": "0999", "Transportes": "x"},
            ]
        )
        reference = TableReference(
            source_column="_Id",
            target_table="Lotes Operacionais",
            target_column="Transportes",
            label="Romaneio",
            reverse=True,
            target_key_columns=("LoteId", "Lote"),
        )
        matched = service.find_related(
            reference,
            {"_Id": "abc", "Transporte": "6102595677"},
            ensure_cache=False,
        )
        self.assertEqual({row["Lote"] for row in matched}, {"0923"})

    def test_prepare_new_row_generates_ids(self):
        client = MagicMock()
        service = TerminalService(client)
        table = service.manifest.get_table("Notas Fiscais Transporte")
        self.assertIsNotNone(table)
        payload = service.prepare_new_row("Notas Fiscais Transporte", {"Numero": "123"})
        self.assertTrue(payload.get("NotaFiscalId"))
        self.assertEqual(payload["Numero"], "123")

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

    def test_transport_photos_use_neon_table(self):
        service = TerminalService(MagicMock())

        def load_rows(table_name, limit=None, force_remote=False):
            if table_name == "Fotos Transporte":
                return [{"FotoId": "F1", "TransporteId": "TRN-1", "Imagem": "a.jpg"}]
            return []

        service._load_rows = MagicMock(side_effect=load_rows)
        reference = next(
            ref
            for ref in references_for("Transportes")
            if ref.target_table == "Fotos Transporte"
        )
        rows = service.find_related(
            reference,
            {"TransporteId": "TRN-1"},
        )
        self.assertEqual({row["FotoId"] for row in rows}, {"F1"})

    def test_transport_invoices_use_neon_invoice_table(self):
        service = TerminalService(MagicMock())
        service._load_rows = MagicMock(
            return_value=[
                {
                    "NotaFiscalId": "NF-ROW-1",
                    "TransporteId": "TRN-1",
                    "Numero": "2051654",
                    "DestinatarioNome": "CLIENTE TESTE",
                    "PesoBruto": "16580",
                }
            ]
        )
        reference = next(
            ref
            for ref in references_for("Transportes")
            if ref.target_table == "Notas Fiscais Transporte"
        )
        rows = service.find_related(
            reference,
            {"TransporteId": "TRN-1"},
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["Numero"], "2051654")
        self.assertEqual(rows[0]["DestinatarioNome"], "CLIENTE TESTE")

    def test_estoque_atual_children_refs(self):
        refs = references_for("Estoque Atual")
        by_label = {ref.label: ref for ref in refs}
        self.assertIn("Abrir transporte", by_label)
        self.assertIn("Eventos do lote", by_label)
        self.assertIn("Notas fiscais do lote", by_label)
        self.assertIn("Anomalias", by_label)
        self.assertNotIn("Lotes da NF", by_label)

        invoices = by_label["Notas fiscais do lote"]
        self.assertEqual(invoices.target_table, "Notas Fiscais Transporte")
        self.assertTrue(invoices.resolve_lote_invoices)

        anomalias = by_label["Anomalias"]
        self.assertEqual(anomalias.target_table, "Eventos do Lote")
        self.assertEqual(anomalias.event_tipos, ("anomalia", "avaria"))

        eventos = by_label["Eventos do lote"]
        self.assertEqual(eventos.target_table, "Eventos do Lote")
        self.assertEqual(eventos.event_tipos, ())

    def test_find_related_lote_invoices_via_xml_consulta(self):
        service = TerminalService(MagicMock())

        def load_rows(table_name, limit=None, force_remote=False):
            del limit, force_remote
            if table_name == "Notas Fiscais do Lote":
                return [
                    {
                        "LoteNotaFiscalId": "LNF-1",
                        "Lote": "O823705035",
                        "NF": "2051654",
                        "NotaFiscalId": "NF-ROW-1",
                    },
                    {
                        "LoteNotaFiscalId": "LNF-9",
                        "Lote": "OUTRO",
                        "NF": "999",
                        "NotaFiscalId": "NF-ROW-9",
                    },
                ]
            if table_name == "Notas Fiscais Transporte":
                return [
                    {
                        "NotaFiscalId": "NF-ROW-1",
                        "Numero": "2051654",
                        "ChaveAcesso": "CHAVE-1",
                        "XMLStatus": "OK",
                        "TransporteId": "TR-1",
                    },
                    {
                        "NotaFiscalId": "NF-ROW-9",
                        "Numero": "999",
                        "ChaveAcesso": "CHAVE-9",
                        "XMLStatus": "OK",
                        "TransporteId": "TR-9",
                    },
                ]
            return []

        service._load_rows = MagicMock(side_effect=load_rows)
        reference = next(
            ref
            for ref in references_for("Estoque Atual")
            if ref.label == "Notas fiscais do lote"
        )
        rows = service.find_related(
            reference,
            {"Lote": "O823705035", "NF": "2051654"},
            ensure_cache=False,
        )
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["NotaFiscalId"], "NF-ROW-1")
        self.assertEqual(rows[0]["Numero"], "2051654")

    def test_find_related_anomalias_filters_event_tipo(self):
        service = TerminalService(MagicMock())
        service._load_rows = MagicMock(
            return_value=[
                {
                    "EventoId": "E1",
                    "Lote": "O823705035",
                    "Tipo Evento": "Anomalia",
                    "Status": "Aberta",
                },
                {
                    "EventoId": "E2",
                    "Lote": "O823705035",
                    "Tipo Evento": "Entrada",
                    "Status": "OK",
                },
                {
                    "EventoId": "E3",
                    "Lote": "O823705035",
                    "TipoEvento": "Avaria",
                    "Status": "Aberta",
                },
                {
                    "EventoId": "E9",
                    "Lote": "OUTRO",
                    "Tipo Evento": "Anomalia",
                    "Status": "Aberta",
                },
            ]
        )
        reference = next(
            ref for ref in references_for("Estoque Atual") if ref.label == "Anomalias"
        )
        rows = service.find_related(
            reference,
            {"Lote": "O823705035"},
            ensure_cache=False,
        )
        self.assertEqual({row["EventoId"] for row in rows}, {"E1", "E3"})

    def test_find_related_uses_keyed_cache_without_full_load(self):
        database = MemoryDatabase()
        cache = AppSheetCacheRepository(database)
        cache.replace_table(
            "Eventos do Lote",
            [
                {"EventoId": "E1", "Lote": "L1", "Transporte": "TR-1"},
                {"EventoId": "E2", "Lote": "L2", "Transporte": "TR-2"},
                {"EventoId": "E3", "Lote": "L3", "Transporte": "TR-1"},
            ],
        )
        service = TerminalService(MagicMock(), cache=cache)
        service._load_rows = MagicMock(
            side_effect=AssertionError("full-table load should not run")
        )
        reference = TableReference(
            source_column="TransporteId",
            target_table="Eventos do Lote",
            target_column="Transporte",
            label="Ver eventos do transporte",
            reverse=True,
            target_key_columns=("EventoId",),
        )
        matched = service.find_related(reference, {"TransporteId": "TR-1"})
        self.assertEqual({row["EventoId"] for row in matched}, {"E1", "E3"})
        service._load_rows.assert_not_called()
        database.close()

    def test_reference_labels_fetch_only_requested_keys(self):
        database = MemoryDatabase()
        cache = AppSheetCacheRepository(database)
        cache.replace_table(
            "Clientes",
            [
                {"CNPJ": "111", "CLIENTE": "Alpha"},
                {"CNPJ": "222", "CLIENTE": "Beta"},
                {"CNPJ": "333", "CLIENTE": "Gamma"},
            ],
        )
        service = TerminalService(MagicMock(), cache=cache)
        cache.list_rows = MagicMock(
            side_effect=AssertionError("full ref table load should not run")
        )
        # Coluna Ref tipica em Transportes/Destino aponta para Clientes.
        # Enrich direto via lookup com chaves da pagina.
        lookup = service._reference_lookup("Clientes", "CNPJ", keys=["111", "333"])
        self.assertEqual(lookup["111"], "Alpha")
        self.assertEqual(lookup["333"], "Gamma")
        self.assertNotIn("222", lookup)
        cache.list_rows.assert_not_called()
        database.close()


if __name__ == "__main__":
    unittest.main()
