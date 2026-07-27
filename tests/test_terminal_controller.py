import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.controllers.terminal_controller import TerminalController
from app.repositories.appsheet_cache_repository import AppSheetCacheRepository
from app.services.appsheet.terminal_service import TerminalService
from tests.helpers import MemoryDatabase


class TerminalControllerStageTest(unittest.TestCase):
    def _controller(self):
        container = SimpleNamespace(config={"current_user": {"CPF": "123"}})
        controller = TerminalController(container)
        controller._service = MagicMock()
        controller._service.find_transport.return_value = {"TransporteId": "TR-1"}
        controller.fetch_rows = MagicMock(return_value=[])
        controller.prepare_new_row = MagicMock(
            side_effect=lambda _table, values: {
                "AgendamentoEventoId": "EV-1",
                **dict(values or {}),
            }
        )
        controller.add_rows = MagicMock(side_effect=lambda _table, rows: rows)
        controller.edit_rows = MagicMock(side_effect=lambda _table, rows: rows)
        return controller

    def test_register_stage_requires_previous_steps(self):
        controller = self._controller()

        with self.assertRaises(ValueError):
            controller.register_appointment_stage(
                {"AgendamentoId": "AG-1", "TransporteId": "TR-1"},
                "liberacao",
            )

    def test_register_stage_updates_user_time_and_transport_status(self):
        controller = self._controller()

        result = controller.register_appointment_stage(
            {
                "AgendamentoId": "AG-1",
                "TransporteId": "TR-1",
                "TipoOperacao": "Descarga",
            },
            "chegada",
        )

        agendamento = result["agendamento"]
        evento = result["evento"]
        self.assertEqual(evento["TipoEvento"], "Chegada")
        self.assertEqual(evento["ResponsavelId"], "123")
        self.assertEqual(evento["StatusNovo"], "Motorista no terminal")
        self.assertEqual(agendamento["Status"], "Motorista no terminal")
        add_call = controller.add_rows.call_args.args
        self.assertEqual(add_call[0], "AgendamentoEventos")
        transport_edit = controller.edit_rows.call_args_list[-1].args
        self.assertEqual(transport_edit[0], "Transportes")
        self.assertEqual(transport_edit[1][0]["Status"], "Motorista no terminal")

    def test_register_stage_uses_child_events_for_sequence(self):
        controller = self._controller()
        controller.fetch_rows.return_value = [
            {"AgendamentoEventoId": "EV-1", "AgendamentoId": "AG-1", "TipoEvento": "Chegada"}
        ]

        result = controller.register_appointment_stage(
            {
                "AgendamentoId": "AG-1",
                "TransporteId": "TR-1",
                "TipoOperacao": "Descarga",
            },
            "inicio",
        )

        self.assertEqual(result["evento"]["TipoEvento"], "InicioOperacao")
        self.assertEqual(result["evento"]["StatusNovo"], "Descarregando")

    def test_re_lot_allocation_expands_to_invoice_siblings(self):
        controller = self._controller()
        available = [
            {"Chave": "L1", "Lotes": "L1", "NF": "123", "TipoNF": "RE", "PesoLote": "10", "Localizacao": "A1"},
            {"Chave": "L2", "Lotes": "L2", "NF": "123", "TipoNF": "RE", "PesoLote": "20", "Localizacao": "A2"},
            {"Chave": "L3", "Lotes": "L3", "NF": "999", "TipoNF": "AG", "PesoLote": "30", "Localizacao": "B1"},
        ]

        plan = controller.plan_loading_lot_allocation([available[0]], available)

        self.assertTrue(plan["expanded_by_invoice"])
        self.assertEqual(plan["allocated_count"], 2)
        self.assertEqual({row["Lotes"] for row in plan["lots"]}, {"L1", "L2"})
        self.assertEqual(plan["weight"], 30)

    def test_re_lot_allocation_resolves_siblings_from_estoque(self):
        controller = self._controller()
        selected = {
            "Lote": "L1",
            "NF": "2060798",
            "Status Fiscal": "RE",
            "Peso Atual": "10",
        }
        controller.fetch_rows = MagicMock(
            side_effect=lambda table, **_kwargs: (
                [
                    {"Lote": "L1", "NF": "2060798", "Status Fiscal": "RE", "Peso Atual": "10"},
                    {"Lote": "L2", "NF": "2060798", "Status Fiscal": "RE", "Peso Atual": "20"},
                    {"Lote": "L3", "NF": "2060798", "Status Fiscal": "RE", "Peso Atual": "30"},
                    {"Lote": "L9", "NF": "999", "Status Fiscal": "AG", "Peso Atual": "40"},
                ]
                if table == "Estoque Atual"
                else []
            )
        )

        # Pool filtrado contem so o lote selecionado — RE deve buscar irmaos no estoque.
        plan = controller.plan_loading_lot_allocation([selected], [selected])

        self.assertTrue(plan["expanded_by_invoice"])
        self.assertEqual(plan["allocated_count"], 3)
        self.assertEqual({row["Lote"] for row in plan["lots"]}, {"L1", "L2", "L3"})

    def test_ag_lot_allocation_keeps_selected_lot_only(self):
        controller = self._controller()
        available = [
            {"Chave": "L1", "Lotes": "L1", "NF": "123", "TipoNF": "AG", "PesoLote": "10"},
            {"Chave": "L2", "Lotes": "L2", "NF": "123", "TipoNF": "AG", "PesoLote": "20"},
        ]

        plan = controller.plan_loading_lot_allocation([available[0]], available)

        self.assertFalse(plan["expanded_by_invoice"])
        self.assertEqual([row["Lotes"] for row in plan["lots"]], ["L1"])

    def test_allocate_re_writes_transportes_do_lote_for_all_siblings(self):
        controller = self._controller()
        selected = {
            "Lote": "L1",
            "NF": "2060798",
            "Status Fiscal": "RE",
            "Peso Atual": "10",
            "Localizacao Atual": "A1",
        }
        siblings = [
            selected,
            {"Lote": "L2", "NF": "2060798", "Status Fiscal": "RE", "Peso Atual": "20"},
            {"Lote": "L3", "NF": "2060798", "Status Fiscal": "RE", "Peso Atual": "30"},
        ]
        controller.fetch_rows = MagicMock(
            side_effect=lambda table, **_kwargs: (
                siblings if table == "Estoque Atual" else []
            )
        )
        controller._update_loading_transport_summary = MagicMock(
            side_effect=lambda transport: transport
        )
        controller.refresh_programacao_tracking_for_transport = MagicMock(return_value={})
        controller.delete_rows = MagicMock(side_effect=lambda _table, rows: rows)

        result = controller.allocate_lots_to_loading_transport(
            {"TransporteId": "TR-1", "NumeroTransporte": "10", "TipoOperacao": "Carregamento"},
            [selected],
            available_lots=[selected],
        )

        self.assertEqual(result["allocated_count"], 3)
        link_add = next(
            call.args for call in controller.add_rows.call_args_list
            if call.args[0] == "Transportes do Lote"
        )
        self.assertEqual({row["LoteId"] for row in link_add[1]}, {"L1", "L2", "L3"})
        self.assertEqual(
            {row["LoteTransporteId"] for row in link_add[1]},
            {"L1|TR-1", "L2|TR-1", "L3|TR-1"},
        )
        self.assertTrue(all("Material" not in row for row in link_add[1]))
        self.assertTrue(all("NumeroTransporte" not in row for row in link_add[1]))

    def test_remove_deletes_transportes_do_lote_by_primary_key(self):
        controller = self._controller()
        controller.delete_rows = MagicMock(side_effect=lambda _table, rows: rows)
        controller._update_loading_transport_summary = MagicMock(
            side_effect=lambda transport: transport
        )
        controller.refresh_programacao_tracking_for_transport = MagicMock(return_value={})
        links = [
            {
                "LoteTransporteId": "L1|TR-1",
                "Lote": "L1",
                "TransporteId": "TR-1",
                "NumeroTransporte": "10",
                "TipoOperacao": "Carregamento",
                "NF": "2060798",
            },
            {
                "LoteTransporteId": "L2|TR-1",
                "Lote": "L2",
                "TransporteId": "TR-1",
                "NumeroTransporte": "10",
                "TipoOperacao": "Carregamento",
                "NF": "2060798",
            },
        ]
        controller.fetch_rows = MagicMock(
            side_effect=lambda table, **_kwargs: (
                links
                if table == "Transportes do Lote"
                else (
                    [
                        {
                            "EventoId": "E1",
                            "Lote": "L1",
                            "Transporte": "TR-1",
                            "Tipo Evento": "Separacao",
                            "Status": "Alocado para carregamento",
                        },
                        {
                            "EventoId": "E2",
                            "Lote": "L2",
                            "Transporte": "TR-1",
                            "Tipo Evento": "Separacao",
                            "Status": "Alocado para carregamento",
                        },
                    ]
                    if table == "Eventos do Lote"
                    else []
                )
            )
        )

        result = controller.remove_lots_from_loading_transport(
            {"TransporteId": "TR-1", "NumeroTransporte": "10"},
            [{"Lote": "L1", "NF": "2060798", "Status Fiscal": "RE"}],
            inserted_lots=[
                {"Lote": "L1", "NF": "2060798", "Status Fiscal": "RE"},
                {"Lote": "L2", "NF": "2060798", "Status Fiscal": "RE"},
            ],
        )

        delete_calls = {
            call.args[0]: call.args[1]
            for call in controller.delete_rows.call_args_list
        }
        self.assertEqual(
            {row["LoteTransporteId"] for row in delete_calls["Transportes do Lote"]},
            {"L1|TR-1", "L2|TR-1"},
        )
        self.assertEqual(result["deleted_links"], 2)
        self.assertEqual(result["removed_count"], 2)

    def test_allocate_lots_writes_lot_events(self):
        controller = self._controller()
        lot = {
            "Lote": "L1",
            "NF": "123",
            "TipoNF": "AG",
            "Peso": "10",
            "Localizacao": "A1",
        }
        controller.fetch_rows = MagicMock(return_value=[])
        controller._update_loading_transport_summary = MagicMock(
            side_effect=lambda transport: transport
        )
        controller.refresh_programacao_tracking_for_transport = MagicMock(return_value={})

        result = controller.allocate_lots_to_loading_transport(
            {"TransporteId": "TR-1", "NumeroTransporte": "610"},
            [lot],
            available_lots=[lot],
        )

        add_calls = controller.add_rows.call_args_list
        self.assertEqual(add_calls[0].args[0], "Eventos do Lote")
        self.assertEqual(add_calls[0].args[1][0]["Tipo Evento"], "Separacao")
        self.assertEqual(add_calls[0].args[1][0]["Transporte"], "TR-1")
        link_add = next(
            call.args for call in add_calls
            if call.args[0] == "Transportes do Lote"
        )
        self.assertEqual(link_add[1][0]["LoteId"], "L1")
        self.assertEqual(link_add[1][0]["TransporteId"], "TR-1")
        self.assertEqual(link_add[1][0]["LoteTransporteId"], "L1|TR-1")
        self.assertEqual(link_add[1][0]["TipoOperacao"], "Carregamento")
        self.assertNotIn("Lote", link_add[1][0])
        self.assertNotIn("Peso", link_add[1][0])
        self.assertEqual(result["allocated_count"], 1)

    def test_physical_marking_writes_lot_event(self):
        controller = self._controller()

        result = controller.register_lot_physical_marking(
            {"TransporteId": "TR-1"},
            {"Lote": "L1", "Peso": "10", "Localizacao": "A1"},
        )

        add_call = controller.add_rows.call_args
        self.assertEqual(add_call.args[0], "Eventos do Lote")
        self.assertEqual(add_call.args[1][0]["Tipo Evento"], "MarcacaoFisica")
        self.assertEqual(add_call.args[1][0]["Cor Etiqueta Marcação"], "")
        self.assertEqual(result["event"]["Status"], "Localizado para embarque")

    def test_remove_lots_deletes_separation_and_marking_events(self):
        controller = self._controller()
        controller.delete_rows = MagicMock(side_effect=lambda _table, rows: rows)
        controller._update_loading_transport_summary = MagicMock(
            side_effect=lambda transport: transport
        )
        controller.refresh_programacao_tracking_for_transport = MagicMock(return_value={})
        controller.fetch_rows = MagicMock(
            side_effect=lambda table, **_kwargs: (
                [
                    {
                        "EventoId": "E-SEP",
                        "Lote": "L1",
                        "Transporte": "TR-1",
                        "Tipo Evento": "Separacao",
                        "Status": "Alocado para carregamento",
                    },
                    {
                        "EventoId": "E-MARK",
                        "Lote": "L1",
                        "Transporte": "TR-1",
                        "Tipo Evento": "MarcacaoFisica",
                        "Status": "Localizado para embarque",
                    },
                    {
                        "EventoId": "E-OTHER",
                        "Lote": "L2",
                        "Transporte": "TR-1",
                        "Tipo Evento": "Separacao",
                    },
                ]
                if table == "Eventos do Lote"
                else (
                    [
                        {
                            "LoteTransporteId": "L1|TR-1",
                            "Lote": "L1",
                            "TransporteId": "TR-1",
                        }
                    ]
                    if table == "Transportes do Lote"
                    else []
                )
            )
        )

        result = controller.remove_lots_from_loading_transport(
            {"TransporteId": "TR-1"},
            [{"Lote": "L1"}],
        )

        delete_calls = {
            call.args[0]: call.args[1]
            for call in controller.delete_rows.call_args_list
        }
        self.assertEqual(
            {row["EventoId"] for row in delete_calls["Eventos do Lote"]},
            {"E-SEP", "E-MARK"},
        )
        self.assertEqual(
            [row["LoteTransporteId"] for row in delete_calls["Transportes do Lote"]],
            ["L1|TR-1"],
        )
        self.assertEqual(result["removed_count"], 1)

    def test_plan_loading_lot_removal_expands_re_within_inserted_pool(self):
        controller = self._controller()
        inserted = [
            {"Chave": "L1", "Lotes": "L1", "NF": "123", "TipoNF": "RE", "PesoLote": "10"},
            {"Chave": "L2", "Lotes": "L2", "NF": "123", "TipoNF": "RE", "PesoLote": "20"},
            {"Chave": "L3", "Lotes": "L3", "NF": "999", "TipoNF": "AG", "PesoLote": "30"},
        ]

        plan = controller.plan_loading_lot_removal([inserted[0]], inserted)

        self.assertTrue(plan["expanded_by_invoice"])
        self.assertEqual({row["Lotes"] for row in plan["lots"]}, {"L1", "L2"})
        self.assertEqual(plan["weight"], 30)

    def test_remove_lots_re_expands_and_deletes_all_sibling_events(self):
        controller = self._controller()
        controller.delete_rows = MagicMock(side_effect=lambda _table, rows: rows)
        controller._update_loading_transport_summary = MagicMock(
            side_effect=lambda transport: transport
        )
        controller.refresh_programacao_tracking_for_transport = MagicMock(return_value={})
        controller.fetch_rows = MagicMock(
            side_effect=lambda table, **_kwargs: (
                [
                    {
                        "EventoId": "E-L1",
                        "Lote": "L1",
                        "Transporte": "TR-1",
                        "Tipo Evento": "Separacao",
                        "Status": "Alocado para carregamento",
                    },
                    {
                        "EventoId": "E-L2",
                        "Lote": "L2",
                        "Transporte": "TR-1",
                        "Tipo Evento": "Separacao",
                        "Status": "Alocado para carregamento",
                    },
                    {
                        "EventoId": "E-L3",
                        "Lote": "L3",
                        "Transporte": "TR-1",
                        "Tipo Evento": "Separacao",
                        "Status": "Alocado para carregamento",
                    },
                ]
                if table == "Eventos do Lote"
                else (
                    [
                        {"LoteTransporteId": "L1|TR-1", "Lote": "L1", "TransporteId": "TR-1"},
                        {"LoteTransporteId": "L2|TR-1", "Lote": "L2", "TransporteId": "TR-1"},
                        {"LoteTransporteId": "L3|TR-1", "Lote": "L3", "TransporteId": "TR-1"},
                    ]
                    if table == "Transportes do Lote"
                    else []
                )
            )
        )
        inserted = [
            {"Lote": "L1", "Lotes": "L1", "NF": "123", "TipoNF": "RE", "PesoLote": "10"},
            {"Lote": "L2", "Lotes": "L2", "NF": "123", "TipoNF": "RE", "PesoLote": "20"},
            {"Lote": "L3", "Lotes": "L3", "NF": "999", "TipoNF": "AG", "PesoLote": "30"},
        ]

        result = controller.remove_lots_from_loading_transport(
            {"TransporteId": "TR-1"},
            [inserted[0]],
            inserted_lots=inserted,
        )

        delete_calls = {
            call.args[0]: call.args[1]
            for call in controller.delete_rows.call_args_list
        }
        self.assertEqual(
            {row["EventoId"] for row in delete_calls["Eventos do Lote"]},
            {"E-L1", "E-L2"},
        )
        self.assertEqual(
            {row["Lote"] for row in delete_calls["Transportes do Lote"]},
            {"L1", "L2"},
        )
        self.assertTrue(result["expanded_by_invoice"])
        self.assertEqual(result["removed_count"], 2)

    def test_re_removal_expands_to_all_nf_siblings_from_operational_pool(self):
        """Reproduz o pool real de 'Lotes inseridos', vindo de Lotes Operacionais
        (campos NFAtual/DescricaoMaterial/PesoAtual/StatusFiscal), e nao mais de
        Estoque Atual (campos com espaco). A regra RE deve expandir para todos os
        lotes da mesma NF, preservando a Descricao."""
        controller = self._controller()
        inserted = [
            {
                "Lote": "0795102004",
                "NFAtual": "2060747",
                "DescricaoMaterial": "Chapa de aco",
                "StatusFiscal": "RE",
                "PesoAtual": "1000",
            },
            {
                "Lote": "0795102010",
                "NFAtual": "2060747",
                "DescricaoMaterial": "Chapa de aco",
                "StatusFiscal": "RE",
                "PesoAtual": "2236",
            },
            {
                "Lote": "0795999999",
                "NFAtual": "9999999",
                "DescricaoMaterial": "Outro material",
                "StatusFiscal": "AG",
                "PesoAtual": "500",
            },
        ]
        selected = [inserted[1]]

        plan = controller.plan_loading_lot_removal(selected, inserted)

        self.assertTrue(plan["expanded_by_invoice"])
        self.assertEqual(
            {row["Lote"] for row in plan["lots"]}, {"0795102004", "0795102010"}
        )
        self.assertEqual(plan["weight"], 3236)
        for row in plan["lots"]:
            self.assertEqual(row["DescricaoMaterial"], "Chapa de aco")

    def test_remove_lots_preserves_descricao_material_field(self):
        controller = self._controller()
        controller.delete_rows = MagicMock(side_effect=lambda _table, rows: rows)
        controller._update_loading_transport_summary = MagicMock(
            side_effect=lambda transport: transport
        )
        controller.refresh_programacao_tracking_for_transport = MagicMock(return_value={})
        controller.fetch_rows = MagicMock(
            side_effect=lambda table, **_kwargs: (
                [
                    {
                        "EventoId": "E-L1",
                        "Lote": "L1",
                        "Transporte": "TR-1",
                        "Tipo Evento": "Separacao",
                        "Status": "Alocado para carregamento",
                    },
                ]
                if table == "Eventos do Lote"
                else (
                    [
                        {
                            "LoteTransporteId": "L1|TR-1",
                            "Lote": "L1",
                            "TransporteId": "TR-1",
                            "Material": "Chapa de aco",
                        },
                    ]
                    if table == "Transportes do Lote"
                    else []
                )
            )
        )
        inserted = [
            {"Lote": "L1", "NFAtual": "123", "DescricaoMaterial": "Chapa de aco", "StatusFiscal": "AG", "PesoAtual": "10"},
        ]

        result = controller.remove_lots_from_loading_transport(
            {"TransporteId": "TR-1"},
            [inserted[0]],
            inserted_lots=inserted,
        )

        delete_calls = {
            call.args[0]: call.args[1]
            for call in controller.delete_rows.call_args_list
        }
        self.assertEqual(
            [row["LoteTransporteId"] for row in delete_calls["Transportes do Lote"]],
            ["L1|TR-1"],
        )
        self.assertEqual(result["lots"][0]["DescricaoMaterial"], "Chapa de aco")
        self.assertFalse(
            any(call.args[0] == "Lotes Operacionais" for call in controller.edit_rows.call_args_list)
        )

    def test_lot_availability_gates_block_expedited_without_new_reception(self):
        controller = self._controller()
        controller.fetch_rows = MagicMock(
            side_effect=lambda table, **_kwargs: (
                [
                    {
                        "Lote": "L1",
                        "Tipo Evento": "Recepcao",
                        "Data Evento": "01/07/2026 10:00:00",
                    },
                    {
                        "Lote": "L1",
                        "Tipo Evento": "Saida",
                        "Data Evento": "10/07/2026 10:00:00",
                    },
                    {
                        "Lote": "L2",
                        "Tipo Evento": "Saida",
                        "Data Evento": "10/07/2026 10:00:00",
                    },
                    {
                        "Lote": "L2",
                        "Tipo Evento": "Recepcao",
                        "Data Evento": "15/07/2026 10:00:00",
                    },
                    {
                        "Lote": "L3",
                        "Tipo Evento": "Separacao",
                        "Status": "Alocado para carregamento",
                        "Data Evento": "20/07/2026 10:00:00",
                    },
                ]
                if table == "Eventos do Lote"
                else []
            )
        )

        allocated, out_of_stock = controller._lot_availability_gates(
            lote_keys={"l1", "l2", "l3", "L1", "L2", "L3"}
        )
        self.assertIn("l3", allocated)
        self.assertIn("l1", out_of_stock)
        self.assertNotIn("l2", out_of_stock)

    def test_create_loading_transport_uses_destino_not_cliente(self):
        controller = self._controller()
        controller.prepare_new_row = MagicMock(
            side_effect=lambda _table, values: {"TransporteId": "TR-NEW", **dict(values or {})}
        )

        created = controller.create_loading_transport_for_programacao(
            {"Chave": "PRG-1", "Cliente": "CLI-9, CLI-8", "Nome Cliente": "BBA, OUTRO"},
            "610",
        )

        payload = controller.prepare_new_row.call_args.args[1]
        self.assertEqual(payload["Destino"], "CLI-8, CLI-9")
        self.assertNotIn("Cliente", payload)
        self.assertNotIn("Material", payload)
        self.assertEqual(created["NumeroTransporte"], "610")

    def test_format_client_list_is_alphabetical(self):
        controller = self._controller()
        self.assertEqual(
            controller._format_client_list(["Zeta", "alfa", "Beta", "alfa"]),
            "alfa, Beta, Zeta",
        )
        self.assertEqual(
            controller._programacao_destino_value(
                {"Cliente": "MUBEA, BBA CONTAGEM"}
            ),
            "BBA CONTAGEM, MUBEA",
        )

    def test_available_lots_accepts_multiple_programacao_clients(self):
        controller = self._controller()

        def fetch_rows(table_name, **_kwargs):
            if table_name == "Estoque Atual":
                return [
                    {
                        "Lote": "L1",
                        "Nome Cliente": "CLI-A",
                        "Material": "MAT-1",
                        "Status Fiscal": "AG",
                        "Status Operacional": "Disponivel",
                        "Peso Atual": "10",
                    },
                    {
                        "Lote": "L2",
                        "Nome Cliente": "CLI-B",
                        "Material": "MAT-1",
                        "Status Fiscal": "AG",
                        "Status Operacional": "Disponivel",
                        "Peso Atual": "20",
                    },
                    {
                        "Lote": "L3",
                        "Nome Cliente": "CLI-C",
                        "Material": "MAT-1",
                        "Status Fiscal": "AG",
                        "Status Operacional": "Disponivel",
                        "Peso Atual": "30",
                    },
                ]
            if table_name == "Prioridades Materiais":
                return [{"Programação": "PRG-1", "Material": "MAT-1"}]
            return []

        controller.fetch_rows = MagicMock(side_effect=fetch_rows)
        controller.find_related = MagicMock(
            return_value=[{"Programação": "PRG-1", "Material": "MAT-1"}]
        )

        rows = controller.available_lots_for_programacao(
            {"Chave": "PRG-1", "Cliente": "CLI-A, CLI-B"}
        )
        self.assertEqual([row["Lote"] for row in rows], ["L1", "L2"])

    def test_programacao_related_initial_values_for_material_and_transport(self):
        controller = self._controller()
        controller.get_table = MagicMock(return_value=None)
        programacao = {
            "Chave": "PRG-1",
            "Cliente": "CLI-1",
            "Data de Carregamento": "22/07/2026",
        }

        material = controller.related_initial_values("Prioridades Materiais", programacao)
        transport = controller.related_initial_values("Transportes", programacao)

        self.assertEqual(material["Programação"], "PRG-1")
        self.assertEqual(material["Status"], "Pendente")
        self.assertEqual(transport["TipoOperacao"], "Carregamento")
        self.assertEqual(transport["Status"], "Em montagem")
        self.assertEqual(transport["Destino"], "CLI-1")
        self.assertNotIn("Cliente", transport)
        self.assertEqual(transport["Cor Etiqueta Marcação"], "Amarelo")
        self.assertIn("PRG-1", transport["Observacoes"])

    def test_available_lots_filters_by_selected_client_and_materials(self):
        controller = self._controller()

        def fetch_rows(table_name, **_kwargs):
            if table_name == "Estoque Atual":
                return [
                    {
                        "Lote": "L1",
                        "Nome Cliente": "CLI-A",
                        "Material": "MAT-1",
                        "Status Fiscal": "AG",
                        "Status Operacional": "Disponivel",
                        "Peso Atual": "10",
                    },
                    {
                        "Lote": "L2",
                        "Nome Cliente": "CLI-B",
                        "Material": "MAT-2",
                        "Status Fiscal": "AG",
                        "Status Operacional": "Disponivel",
                        "Peso Atual": "20",
                    },
                ]
            if table_name == "Prioridades Materiais":
                return [{"Programação": "PRG-1", "Material": "MAT-1"}]
            return []

        controller.fetch_rows = MagicMock(side_effect=fetch_rows)
        controller.find_related = MagicMock(
            return_value=[{"Programação": "PRG-1", "Material": "MAT-1"}]
        )

        default_rows = controller.available_lots_for_programacao(
            {"Chave": "PRG-1", "Cliente": "CLI-A"}
        )
        changed_rows = controller.available_lots_for_programacao(
            {"Chave": "PRG-1", "Cliente": "CLI-A"},
            cliente="CLI-B",
            materials=["MAT-2"],
        )

        self.assertEqual([row["Lote"] for row in default_rows], ["L1"])
        self.assertEqual([row["Lote"] for row in changed_rows], ["L2"])

    def test_programacao_materials_uses_find_related(self):
        controller = self._controller()
        controller.find_related = MagicMock(
            return_value=[
                {
                    "Programação": "79a40fb9-fed0-42a5-8c89-feabe737026f",
                    "Material": "100982",
                    "Quantidade Solicitada": "2.150",
                }
            ]
        )

        rows = controller._programacao_materials(
            {"Chave": "79a40fb9-fed0-42a5-8c89-feabe737026f"}
        )

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["Material"], "100982")
        self.assertEqual(controller._to_float(rows[0]["Quantidade Solicitada"]), 2.15)

    def test_allocated_lots_for_transport_returns_separation_events(self):
        controller = self._controller()

        def fetch_rows(table_name, **kwargs):
            if table_name == "Eventos do Lote":
                return [
                    {
                        "EventoId": "S1",
                        "Lote": "L1",
                        "Tipo Evento": "Separacao",
                        "Transporte": "TR-1",
                        "Peso": "10",
                        "Status": "Alocado para carregamento",
                    },
                    {
                        "EventoId": "E1",
                        "Lote": "L2",
                        "Tipo Evento": "Recepcao",
                        "Transporte": "TR-9",
                        "Peso": "5",
                    },
                ]
            return []

        controller.fetch_rows = MagicMock(side_effect=fetch_rows)

        rows = controller.allocated_lots_for_transport({"TransporteId": "TR-1"})

        self.assertEqual([row["Lote"] for row in rows], ["L1"])

    def test_transports_for_lote_uses_keyed_lookup_without_full_scan(self):
        controller = self._controller()

        def fetch_rows(table_name, **kwargs):
            limit = kwargs.get("limit")
            self.assertIsNotNone(limit)
            if table_name == "Transportes do Lote":
                return [
                    {
                        "LoteTransporteId": "O1|TR-1",
                        "Lote": "O1",
                        "TransporteId": "TR-1",
                        "NumeroTransporte": "610",
                        "StatusVinculo": "Ativo",
                    },
                    {
                        "LoteTransporteId": "O9|TR-9",
                        "Lote": "O9",
                        "TransporteId": "TR-9",
                        "StatusVinculo": "Ativo",
                    },
                ]
            if table_name == "Transportes":
                return [
                    {"TransporteId": "TR-1", "NumeroTransporte": "610", "Status": "OK"},
                    {"TransporteId": "TR-9", "NumeroTransporte": "999", "Status": "OK"},
                ]
            return []

        controller.fetch_rows = MagicMock(side_effect=fetch_rows)
        rows = controller.transports_for_lote({"Lote": "O1"})
        self.assertEqual([row["TransporteId"] for row in rows], ["TR-1"])
        for call in controller.fetch_rows.call_args_list:
            self.assertNotEqual(call.kwargs.get("limit"), None)

    def test_allocated_lots_for_transport_includes_discharge_links(self):
        controller = self._controller()

        def fetch_rows(table_name, **kwargs):
            if table_name == "Transportes do Lote":
                return [
                    {
                        "LoteTransporteId": "L1|TR-D",
                        "Lote": "L1",
                        "TransporteId": "TR-D",
                        "NumeroTransporte": "6102599406",
                        "TipoOperacao": "Descarga",
                        "TipoVinculo": "Recepcao SAP",
                        "StatusVinculo": "Ativo",
                        "Material": "155676",
                    },
                    {
                        "LoteTransporteId": "L2|TR-D",
                        "Lote": "L2",
                        "TransporteId": "TR-D",
                        "NumeroTransporte": "6102599406",
                        "TipoOperacao": "Carregamento",
                        "StatusVinculo": "Ativo",
                    },
                    {
                        "LoteTransporteId": "L3|TR-X",
                        "Lote": "L3",
                        "TransporteId": "TR-X",
                        "NumeroTransporte": "999",
                        "TipoOperacao": "Descarga",
                        "StatusVinculo": "Ativo",
                    },
                ]
            return []

        controller.fetch_rows = MagicMock(side_effect=fetch_rows)

        rows = controller.allocated_lots_for_transport(
            {
                "TransporteId": "TR-D",
                "NumeroTransporte": "6102599406",
                "TipoOperacao": "Descarga",
            }
        )

        self.assertEqual([row["Lote"] for row in rows], ["L1"])
        self.assertEqual(rows[0]["TipoOperacao"], "Descarga")

    def test_allocated_lots_for_transport_enriches_nota_fiscal_from_operational(self):
        controller = self._controller()

        def fetch_rows(table_name, **kwargs):
            if table_name == "Transportes do Lote":
                return [
                    {
                        "LoteTransporteId": "O1|TR-D",
                        "Lote": "O1",
                        "LoteId": "O1",
                        "TransporteId": "TR-D",
                        "NumeroTransporte": "610",
                        "TipoOperacao": "Descarga",
                        "StatusVinculo": "Ativo",
                    }
                ]
            if table_name == "Lotes Operacionais":
                return [
                    {
                        "Lote": "O1",
                        "LoteId": "O1",
                        "NFAtual": "2069036",
                        "Material": "296044",
                    }
                ]
            return []

        controller.fetch_rows = MagicMock(side_effect=fetch_rows)

        rows = controller.allocated_lots_for_transport(
            {
                "TransporteId": "TR-D",
                "NumeroTransporte": "610",
                "TipoOperacao": "Descarga",
            }
        )

        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["NotaFiscal"], "2069036")
        self.assertEqual(rows[0]["LoteId"], "O1")

    def test_allocated_lots_for_transport_excludes_discharge_links_on_loading(self):
        controller = self._controller()

        def fetch_rows(table_name, **kwargs):
            if table_name == "Transportes do Lote":
                return [
                    {
                        "LoteTransporteId": "L1|TR-1",
                        "Lote": "L1",
                        "TransporteId": "TR-1",
                        "NumeroTransporte": "610",
                        "TipoOperacao": "Descarga",
                        "StatusVinculo": "Ativo",
                    },
                    {
                        "LoteTransporteId": "L2|TR-1",
                        "Lote": "L2",
                        "TransporteId": "TR-1",
                        "NumeroTransporte": "610",
                        "TipoOperacao": "Carregamento",
                        "StatusVinculo": "Alocado para carregamento",
                    },
                ]
            return []

        controller.fetch_rows = MagicMock(side_effect=fetch_rows)

        rows = controller.allocated_lots_for_transport(
            {
                "TransporteId": "TR-1",
                "NumeroTransporte": "610",
                "TipoOperacao": "Carregamento",
            }
        )

        self.assertEqual([row["Lote"] for row in rows], ["L2"])

    def test_programacao_tracking_updates_programacao_and_materials(self):
        controller = self._controller()
        controller.find_related = MagicMock(
            return_value=[
                {
                    "PrioridadeId": "PM-1",
                    "Programação": "PRG-1",
                    "Material": "MAT-1",
                    "Quantidade Solicitada": "15",
                },
                {
                    "PrioridadeId": "PM-2",
                    "Programação": "PRG-1",
                    "Material": "MAT-2",
                    "Quantidade Solicitada": "8",
                },
            ]
        )

        def fetch_rows(table_name, **_kwargs):
            if table_name == "Programações":
                return [{"Chave": "PRG-1", "Situação": "Em montagem"}]
            if table_name == "Prioridades Materiais":
                return [
                    {
                        "PrioridadeId": "PM-1",
                        "Programação": "PRG-1",
                        "Material": "MAT-1",
                        "Quantidade Solicitada": "15",
                    },
                    {
                        "PrioridadeId": "PM-2",
                        "Programação": "PRG-1",
                        "Material": "MAT-2",
                        "Quantidade Solicitada": "8",
                    },
                ]
            if table_name == "Transportes":
                return [{"TransporteId": "TR-1", "Observacoes": "Programação: PRG-1"}]
            if table_name == "Eventos do Lote":
                return [
                    {
                        "EventoId": "S1",
                        "Lote": "L1",
                        "Tipo Evento": "Separacao",
                        "Transporte": "TR-1",
                        "Peso": "10",
                    },
                    {
                        "EventoId": "S2",
                        "Lote": "L2",
                        "Tipo Evento": "Separacao",
                        "Transporte": "TR-1",
                        "Peso": "5",
                    },
                    {
                        "EventoId": "X1",
                        "Lote": "L1",
                        "Tipo Evento": "Saida",
                        "Transporte": "TR-1",
                        "Peso": "10",
                    },
                ]
            if table_name == "Lotes Operacionais":
                return [
                    {"Lote": "L1", "Material": "MAT-1", "Peso": "10"},
                    {"Lote": "L2", "Material": "MAT-1", "Peso": "5"},
                ]
            return []

        controller.fetch_rows = MagicMock(side_effect=fetch_rows)

        tracking = controller.refresh_programacao_tracking({"Chave": "PRG-1"})

        self.assertEqual(tracking["requested_weight"], 23)
        self.assertEqual(tracking["separated_weight"], 15)
        self.assertEqual(tracking["shipped_weight"], 10)
        material_call = controller.edit_rows.call_args_list[0].args
        programacao_call = controller.edit_rows.call_args_list[1].args
        self.assertEqual(material_call[0], "Prioridades Materiais")
        self.assertEqual(material_call[1][0]["Quantidade Separada"], "15")
        self.assertEqual(material_call[1][0]["Quantidade Expedida"], "10")
        self.assertEqual(material_call[1][0]["Status"], "Expedição parcial")
        self.assertEqual(material_call[1][0]["Status Execução"], "Expedição parcial")
        self.assertEqual(material_call[1][0]["Cor Execução"], "Blue")
        self.assertEqual(programacao_call[0], "Programações")
        self.assertEqual(programacao_call[1][0]["Quantidade Total"], "23")
        self.assertEqual(programacao_call[1][0]["Total Separado"], "15")
        self.assertEqual(programacao_call[1][0]["Total Expedido"], "10")
        self.assertEqual(programacao_call[1][0]["Status Execução"], "Expedição parcial")
        self.assertEqual(programacao_call[1][0]["Color"], "Blue")

    def test_delete_programacao_removes_children_and_transport_events(self):
        controller = self._controller()
        controller.get_table = MagicMock(
            return_value=SimpleNamespace(key_columns=("Chave",))
        )
        controller.find_related = MagicMock(
            return_value=[{"Chave": "PM-1", "Programação": "PRG-1"}]
        )

        def fetch_rows(table_name, **kwargs):
            search = kwargs.get("search_text")
            if table_name == "Prioridades Materiais" and search == "PRG-1":
                return [{"Chave": "PM-1", "Programação": "PRG-1"}]
            if table_name == "Prioridades Materiais":
                return [{"Chave": "PM-1", "Programação": "PRG-1"}]
            if table_name == "Transportes" and search == "PRG-1":
                return [{"TransporteId": "TR-1", "Observacoes": "Programação: PRG-1"}]
            if table_name == "Transportes":
                return [{"TransporteId": "TR-1", "Observacoes": "Programação: PRG-1"}]
            if table_name == "Eventos do Lote" and search == "TR-1":
                return [{"EventoId": "EV-1", "Transporte": "TR-1"}]
            if table_name == "Agendamentos":
                return []
            return []

        controller.fetch_rows = MagicMock(side_effect=fetch_rows)

        controller.delete_programacao({"Chave": "PRG-1"})

        calls = [
            (call.args[0], call.args[1])
            for call in controller._service.delete_rows.call_args_list
        ]
        self.assertIn(("Prioridades Materiais", [{"Chave": "PM-1", "Programação": "PRG-1"}]), calls)
        self.assertIn(("Eventos do Lote", [{"EventoId": "EV-1", "Transporte": "TR-1"}]), calls)
        self.assertIn(
            ("Transportes", [{"TransporteId": "TR-1", "Observacoes": "Programação: PRG-1"}]),
            calls,
        )
        self.assertIn(("Programações", [{"Chave": "PRG-1"}]), calls)

    def test_loading_transports_awaiting_schedule_filters_status(self):
        controller = self._controller()
        controller.fetch_rows = MagicMock(
            return_value=[
                {
                    "TransporteId": "TR-1",
                    "TipoOperacao": "Carregamento",
                    "Status": "Aguardando Agendamento",
                    "DataPrevista": "23/07/2026",
                    "NumeroTransporte": "100",
                },
                {
                    "TransporteId": "TR-2",
                    "TipoOperacao": "Carregamento",
                    "Status": "Separada fisicamente",
                    "NumeroTransporte": "200",
                },
                {
                    "TransporteId": "TR-3",
                    "TipoOperacao": "Descarga",
                    "Status": "Aguardando Agendamento",
                    "NumeroTransporte": "300",
                },
                {
                    "TransporteId": "TR-4",
                    "TipoOperacao": "Descarga",
                    "Status": "Aguardando Agendamento",
                    "Observacoes": "Programação: PRG-1",
                    "NumeroTransporte": "400",
                },
            ]
        )

        rows = controller.loading_transports_awaiting_schedule()

        self.assertEqual({row["TransporteId"] for row in rows}, {"TR-1", "TR-4"})

    def test_release_loading_sets_carregamento_and_awaiting_status(self):
        controller = self._controller()

        result = controller.release_loading_transport_for_scheduling(
            {
                "TransporteId": "TR-1",
                "TipoOperacao": "Descarga",
                "Status": "Aguardando marcação física",
            },
            "22/07/2026",
            transportadora="",
        )

        self.assertEqual(result["Status"], "Aguardando Agendamento")
        self.assertEqual(result["TipoOperacao"], "Carregamento")
        self.assertEqual(result["DataPrevista"], "22/07/2026")

    def test_unrelease_loading_transport_sets_separated_status(self):
        controller = self._controller()
        controller.fetch_rows = MagicMock(return_value=[])

        result = controller.unrelease_loading_transport_from_scheduling(
            {"TransporteId": "TR-1", "Status": "Aguardando Agendamento"}
        )

        self.assertEqual(result["Status"], "Separada fisicamente")
        self.assertEqual(controller.edit_rows.call_args.args[0], "Transportes")

    def test_unrelease_loading_transport_rejects_when_appointment_exists(self):
        controller = self._controller()
        controller.fetch_rows = MagicMock(
            return_value=[{"AgendamentoId": "AG-1", "TransporteId": "TR-1"}]
        )

        with self.assertRaises(ValueError):
            controller.unrelease_loading_transport_from_scheduling(
                {"TransporteId": "TR-1", "Status": "Aguardando Agendamento"}
            )

    def test_assign_loading_transport_fleet_writes_children(self):
        controller = self._controller()
        controller.transportadora_options = MagicMock(
            return_value=[{"key": "12.345", "label": "Transp A — 12.345", "row": {"CNPJ26": "12.345", "Nome": "Transp A"}}]
        )
        controller.motorista_options = MagicMock(
            return_value=[{"key": "111", "label": "Joao — 111", "row": {"CPF": "111", "Nome": "Joao", "CNH": "999"}}]
        )
        controller.veiculo_options = MagicMock(
            return_value=[
                {"key": "V1", "label": "ABC1D23 — Cavalo", "row": {"VeiculoId": "V1", "Placa": "ABC1D23", "TipoVeiculo": "Cavalo"}},
                {"key": "V2", "label": "XYZ9K88 — Carreta", "row": {"VeiculoId": "V2", "Placa": "XYZ9K88", "TipoVeiculo": "Carreta"}},
            ]
        )
        controller._find_cadastro_row = MagicMock(
            side_effect=lambda table, key, value: {
                ("Motoristas", "CPF", "111"): {"CPF": "111", "Nome": "Joao", "CNH": "999"},
                ("Veiculos", "VeiculoId", "V1"): {"VeiculoId": "V1", "Placa": "ABC1D23", "TipoVeiculo": "Cavalo"},
                ("Veiculos", "VeiculoId", "V2"): {"VeiculoId": "V2", "Placa": "XYZ9K88", "TipoVeiculo": "Carreta"},
            }.get((table, key, value), {})
        )

        result = controller.assign_loading_transport_fleet(
            {"TransporteId": "TR-1", "Status": "Aguardando Agendamento"},
            transportadora="Transp A",
            motorista_id="Joao",
            cavalo="ABC1D23",
            carreta1="XYZ9K88",
        )

        self.assertEqual(result["Transportadora"], "12.345")
        self.assertEqual(result["MotoristaId"], "111")
        self.assertEqual(result["VeiculoCavaloAtualId"], "V1")
        tables = [call.args[0] for call in controller.add_rows.call_args_list]
        self.assertIn("TransporteMotoristas", tables)
        self.assertIn("TransporteVeiculos", tables)

    def test_create_discharge_transport_assigns_fleet_from_carreta_atual(self):
        controller = self._controller()
        controller.prepare_new_row = MagicMock(
            side_effect=lambda table, values: {
                "TransporteId": "TR-DESC-1",
                "TransporteMotoristaId": "TM-1",
                "TransporteVeiculoId": "TV-1",
                **dict(values or {}),
            }
        )
        controller.fetch_rows = MagicMock(
            side_effect=lambda table, **_kwargs: {
                "Motoristas": [
                    {
                        "CPF": "103.154.918-84",
                        "Nome": "CARLOS ALBERTO COELHO",
                        "CNH": "1941999058",
                        "Carreta Atual": "EVU-4709",
                        "Cavalo Atual": "GFY3487",
                    }
                ],
            }.get(table, [])
        )
        controller.veiculo_options = MagicMock(
            return_value=[
                {
                    "key": "VEI-CAV",
                    "label": "GFY3487 — Cavalo",
                    "row": {"VeiculoId": "VEI-CAV", "Placa": "GFY3487", "TipoVeiculo": "Cavalo"},
                },
                {
                    "key": "VEI-CAR",
                    "label": "EVU4709 — Carreta",
                    "row": {"VeiculoId": "VEI-CAR", "Placa": "EVU4709", "TipoVeiculo": "Carreta"},
                },
            ]
        )
        controller._find_cadastro_row = MagicMock(
            side_effect=lambda table, key, value: {
                ("Motoristas", "CPF", "103.154.918-84"): {
                    "CPF": "103.154.918-84",
                    "Nome": "CARLOS ALBERTO COELHO",
                    "CNH": "1941999058",
                },
                ("Veiculos", "VeiculoId", "VEI-CAV"): {
                    "VeiculoId": "VEI-CAV",
                    "Placa": "GFY3487",
                    "TipoVeiculo": "Cavalo",
                },
                ("Veiculos", "VeiculoId", "VEI-CAR"): {
                    "VeiculoId": "VEI-CAR",
                    "Placa": "EVU4709",
                    "TipoVeiculo": "Carreta",
                },
                ("Veiculos", "Placa", "EVU4709"): {
                    "VeiculoId": "VEI-CAR",
                    "Placa": "EVU4709",
                    "TipoVeiculo": "Carreta",
                },
                ("Veiculos", "Placa", "GFY3487"): {
                    "VeiculoId": "VEI-CAV",
                    "Placa": "GFY3487",
                    "TipoVeiculo": "Cavalo",
                },
            }.get((table, key, value), {})
        )
        controller.link_sap_imported_lots_to_transport = MagicMock()

        result = controller.create_discharge_transport("6101999999", "EVU4709")

        self.assertEqual(result["MotoristaId"], "103.154.918-84")
        self.assertEqual(result["MotoristaAtualId"], "103.154.918-84")
        self.assertEqual(result["VeiculoCavaloAtualId"], "VEI-CAV")
        self.assertEqual(result["VeiculoCarreta1AtualId"], "VEI-CAR")
        tables = [call.args[0] for call in controller.add_rows.call_args_list]
        self.assertEqual(tables.count("Transportes"), 1)
        self.assertIn("TransporteMotoristas", tables)
        self.assertGreaterEqual(tables.count("TransporteVeiculos"), 1)

        motorista_rows = [
            call.args[1]
            for call in controller.add_rows.call_args_list
            if call.args[0] == "TransporteMotoristas"
        ][0]
        self.assertEqual(motorista_rows[0]["MotoristaId"], "103.154.918-84")
        self.assertEqual(motorista_rows[0]["NomeMotorista"], "CARLOS ALBERTO COELHO")

        vehicle_batches = [
            call.args[1]
            for call in controller.add_rows.call_args_list
            if call.args[0] == "TransporteVeiculos"
        ]
        positions = {
            row["Posicao"]
            for batch in vehicle_batches
            for row in batch
        }
        self.assertIn("Carreta 1", positions)
        self.assertIn("Cavalo", positions)
        controller.link_sap_imported_lots_to_transport.assert_called_once()

    def test_create_discharge_transport_without_motorista_still_stores_carreta(self):
        controller = self._controller()
        controller.prepare_new_row = MagicMock(
            side_effect=lambda table, values: {
                "TransporteId": "TR-DESC-2",
                "TransporteVeiculoId": "TV-2",
                **dict(values or {}),
            }
        )
        controller.fetch_rows = MagicMock(return_value=[])
        controller.veiculo_options = MagicMock(return_value=[])
        controller._find_cadastro_row = MagicMock(return_value={})
        controller.link_sap_imported_lots_to_transport = MagicMock()

        result = controller.create_discharge_transport("6101888888", "ZZZ9Z99")

        self.assertEqual(result["VeiculoCarreta1AtualId"], "ZZZ9Z99")
        self.assertFalse(result.get("MotoristaId"))
        tables = [call.args[0] for call in controller.add_rows.call_args_list]
        self.assertIn("TransporteVeiculos", tables)
        self.assertNotIn("TransporteMotoristas", tables)


class TerminalControllerLoadingRemovalCacheIntegrationTest(unittest.TestCase):
    """Exercita o caminho real de cache (sem mockar fetch_rows/add_rows/delete_rows).

    Os testes acima mockam a camada de persistencia e por isso nao detectam bugs
    no cache (ex.: chave de linha usada para gravar um evento diferente da usada
    para excluir), que era a causa real dos lotes nao saírem de "Lotes inseridos
    na carga" apos a retirada.
    """

    def setUp(self):
        self.database = MemoryDatabase()
        self.cache = AppSheetCacheRepository(self.database)
        # O backend real (PostgresTerminalClient) apenas ecoa add/edit/delete;
        # toda a persistencia de fato ocorre na camada de cache exercida aqui.
        client = MagicMock()
        client.add.side_effect = lambda _table, rows: [dict(row) for row in rows]
        client.edit.side_effect = lambda _table, rows: [dict(row) for row in rows]
        client.delete.side_effect = lambda _table, rows: [dict(row) for row in rows]
        self.service = TerminalService(client, cache=self.cache)
        container = SimpleNamespace(config={"current_user": {"CPF": "123"}})
        self.controller = TerminalController(container)
        self.controller._service = self.service
        self.controller.refresh_programacao_tracking_for_transport = MagicMock(
            return_value={}
        )

    def tearDown(self):
        self.database.close()

    def test_remove_after_allocate_clears_events_and_transport_reference(self):
        transport = {"TransporteId": "TR-1", "NumeroTransporte": "610"}
        lot = {
            "Lote": "L1",
            "LoteId": "L1",
            "SapRef": "L1",
            "NFAtual": "2060747",
            "DescricaoMaterial": "Chapa de aco",
            "StatusFiscal": "RE",
            "PesoAtual": "1000",
            "LocalizacaoAtual": "A1",
        }
        self.cache.replace_table("Lotes Operacionais", [dict(lot)])
        self.cache.replace_table("Transportes do Lote", [])

        allocation = self.controller.allocate_lots_to_loading_transport(
            transport,
            [lot],
            available_lots=[lot],
        )
        self.assertEqual(allocation["allocated_count"], 1)

        allocated_before = self.controller.allocated_lots_for_transport(transport)
        self.assertEqual([row["Lote"] for row in allocated_before], ["L1"])
        links_before = self.controller.fetch_rows("Transportes do Lote", limit=None)
        self.assertEqual(links_before[0]["LoteTransporteId"], "L1|TR-1")
        self.assertEqual(links_before[0]["TransporteId"], "TR-1")

        result = self.controller.remove_lots_from_loading_transport(
            transport,
            allocated_before,
            inserted_lots=allocated_before,
        )

        self.assertEqual(result["removed_count"], 1)
        self.assertGreaterEqual(result["deleted_events"], 1)

        allocated_after = self.controller.allocated_lots_for_transport(transport)
        self.assertEqual(allocated_after, [])

        remaining_events = [
            row
            for row in self.controller.fetch_rows("Eventos do Lote", limit=None)
            if row.get("Lote") == "L1"
        ]
        self.assertEqual(remaining_events, [])

        links_after = self.controller.fetch_rows("Transportes do Lote", limit=None)
        self.assertEqual(links_after, [])
        operational_after = self.controller.fetch_rows("Lotes Operacionais", limit=None)
        self.assertEqual(operational_after[0]["DescricaoMaterial"], "Chapa de aco")


if __name__ == "__main__":
    unittest.main()
