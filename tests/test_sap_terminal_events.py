import unittest

from app.automation.sap.terminal_api_service import SapTerminalResponseRow
from app.core.event_bus import EventBus
from app.core.events import EXPEDIRE_TERMINAL_ROWS_ADDED
from app.services.sap_terminal_event_service import SapTerminalEventService


class FakeSapClient:
    def __init__(self, rows):
        self.rows = rows
        self.submitted = []
        self.calls = []

    def submit(self, items):
        batch = list(items)
        self.calls.append(batch)
        self.submitted.extend(batch)
        return self.rows


class FakeTerminalService:
    def __init__(self, existing=None, rows_by_table=None):
        self.existing = existing or []
        self.rows_by_table = rows_by_table or {}
        self.added = []
        self.edited = []

    def fetch_rows(self, table_name, *, limit=None, search_text=""):
        self.last_fetch = (table_name, limit, search_text)
        if table_name in self.rows_by_table:
            rows = list(self.rows_by_table[table_name])
        else:
            rows = list(self.existing)
        if search_text:
            needle = str(search_text).strip().casefold()
            rows = [
                row
                for row in rows
                if any(needle in str(value or "").casefold() for value in row.values())
            ]
        if limit is not None:
            return rows[: int(limit)]
        return rows

    def _rows_matching_values(self, table_name, columns, values, *, limit):
        needles = {str(value or "").strip().casefold() for value in values if str(value or "").strip()}
        rows = self.fetch_rows(table_name, limit=None)
        matched = []
        for row in rows:
            for column in columns:
                value = str(row.get(column) or "").strip().casefold()
                if value and (value in needles or any(needle in value for needle in needles)):
                    matched.append(row)
                    break
            if len(matched) >= limit:
                break
        return matched

    def add_rows(self, table_name, rows):
        self.added.append((table_name, rows))
        return rows

    def edit_rows(self, table_name, rows):
        self.edited.append((table_name, rows))
        return rows


class SapTerminalEventServiceTests(unittest.TestCase):
    def test_invoice_added_triggers_consult_and_uploads_lots(self):
        bus = EventBus()
        bus.clear()
        response_rows = [
            SapTerminalResponseRow(
                status="OK",
                error="",
                data={
                    "NotaFiscal": "001330088",
                    "Status": "OK",
                    "Transporte": "6101731874",
                    "Remessa": "0839056710",
                    "AgRe": "RE",
                    "Material": "000000000000107338",
                    "Lote": "0000006932",
                    "DataNotaFiscal": "2023-08-14",
                    "Quantidade": "1.200",
                    "DataRecebimento": "2023-10-09",
                    "StatusNotaFiscal": "RECEBIDA",
                    "Placa": "TOR-0006",
                },
            )
        ]
        api = FakeSapClient(response_rows)
        terminal = FakeTerminalService(
            rows_by_table={
                "Transportes": [
                    {
                        "TransporteId": "6101731874",
                        "TipoOperacao": "Descarga",
                        "NumeroTransporte": "6101731874",
                        "VeiculoCarreta1Id": "TOR0006",
                    }
                ],
                "Notas Fiscais Transporte": [
                    {"NotaFiscalId": "NFE-1", "TransporteId": "6101731874", "Numero": "1330088"}
                ],
                "Motoristas": [
                    {
                        "CPF": "123",
                        "Nome": "Joao",
                        "Carreta Atual": "TOR0006",
                        "Cavalo Atual": "CAV1234",
                    }
                ],
                "Veiculos": [{"Placa": "TOR0006", "Carreta 2": "TR20000"}],
                "Janelas de Descarga": [{"Row Id": "J1", "Hora": "08:00", "Disponivel?": "Sim"}],
            }
        )
        service = SapTerminalEventService(
            {
                "sap_terminal_api": {
                    "enabled": True,
                    "auto_consult_on_invoice_add": True,
                    "upload_consulted_lots": True,
                    "sap_lots_table": "Lotes Operacionais",
                }
            },
            event_bus=bus,
            terminal_service=terminal,
            api_client=api,
        )
        service.register()

        bus.publish(
            EXPEDIRE_TERMINAL_ROWS_ADDED,
            {
                "table_name": "Notas Fiscais Transporte",
                "rows": [{"Numero": "1330088", "TransporteId": "6101731874"}],
            },
        )

        self.assertEqual(api.submitted[0].operation, "C")
        self.assertEqual(api.submitted[0].invoice_number, "1330088")
        self.assertEqual(api.submitted[0].plate, "TOR0006")
        self.assertEqual(terminal.added[0][0], "Lotes Operacionais")
        uploaded = terminal.added[0][1][0]
        self.assertEqual(uploaded["NFAtual"], "1330088")
        self.assertEqual(uploaded["Lote"], "0000006932")
        self.assertEqual(uploaded["Material"], "107338")
        self.assertEqual(uploaded["StatusFiscal"], "RECEBIDA")
        self.assertEqual(terminal.added[1][0], "Notas Fiscais do Lote")
        link = terminal.added[1][1][0]
        self.assertEqual(link["LoteNotaFiscalId"], "0000006932|1330088")
        self.assertEqual(link["NotaFiscalId"], "NFE-1")
        self.assertEqual(link["LoteId"], "0000006932")
        self.assertNotIn("NF", link)
        self.assertNotIn("Material", link)
        # Transportes edit vem depois dos lotes/vinculos (+ possivel EhAtual)
        transport_edits = [item for item in terminal.edited if item[0] == "Transportes"]
        self.assertTrue(transport_edits)
        transport_update = transport_edits[0][1][0]
        self.assertEqual(transport_update["MotoristaId"], "123")
        self.assertEqual(transport_update["MotoristaAtualId"], "123")
        self.assertEqual(transport_update["VeiculoCavaloId"], "CAV1234")
        self.assertEqual(transport_update["VeiculoCavaloAtualId"], "CAV1234")
        self.assertEqual(transport_update["VeiculoCarreta1Id"], "TOR0006")
        self.assertEqual(transport_update["VeiculoCarreta2Id"], "TR20000")
        added_tables = [item[0] for item in terminal.added]
        self.assertIn("TransporteMotoristas", added_tables)
        self.assertIn("TransporteVeiculos", added_tables)
        motorista_hist = next(item[1][0] for item in terminal.added if item[0] == "TransporteMotoristas")
        self.assertEqual(motorista_hist["MotoristaId"], "123")
        self.assertEqual(motorista_hist["NomeMotorista"], "Joao")
        vehicle_hist = next(item[1] for item in terminal.added if item[0] == "TransporteVeiculos")
        positions = {row["Posicao"] for row in vehicle_hist}
        self.assertIn("Cavalo", positions)
        self.assertIn("Carreta 1", positions)

    def test_second_invoice_does_not_repeat_vehicle_assignment(self):
        bus = EventBus()
        bus.clear()
        api = FakeSapClient(
            [
                SapTerminalResponseRow(
                    status="OK",
                    data={
                        "NotaFiscal": "001330089",
                        "Status": "OK",
                        "Transporte": "6101731874",
                        "Material": "000000000000107338",
                        "Lote": "0000006933",
                        "Placa": "TOR-0006",
                    },
                )
            ]
        )
        terminal = FakeTerminalService(
            rows_by_table={
                "Transportes": [
                    {
                        "TransporteId": "6101731874",
                        "TipoOperacao": "Descarga",
                        "VeiculoCarreta1Id": "TOR0006",
                    }
                ],
                "Notas Fiscais Transporte": [
                    {"NotaFiscalId": "NFE-1", "TransporteId": "6101731874", "Numero": "1330088"},
                    {"NotaFiscalId": "NFE-2", "TransporteId": "6101731874", "Numero": "1330089"},
                ],
                "Motoristas": [
                    {"CPF": "123", "Carreta Atual": "TOR0006", "Cavalo Atual": "CAV1234"}
                ],
            }
        )
        service = SapTerminalEventService(
            {
                "sap_terminal_api": {
                    "enabled": True,
                    "auto_consult_on_invoice_add": True,
                    "upload_consulted_lots": True,
                }
            },
            event_bus=bus,
            terminal_service=terminal,
            api_client=api,
        )
        service.register()

        bus.publish(
            EXPEDIRE_TERMINAL_ROWS_ADDED,
            {
                "table_name": "Notas Fiscais Transporte",
                "rows": [{"Numero": "1330089", "TransporteId": "6101731874"}],
            },
        )

        self.assertEqual(api.submitted[0].operation, "C")
        transport_edits = [item for item in terminal.edited if item[0] == "Transportes"]
        self.assertEqual(transport_edits, [])

    def test_consult_uses_transport_number_not_internal_transport_id(self):
        bus = EventBus()
        bus.clear()
        api = FakeSapClient(
            [
                SapTerminalResponseRow(
                    status="OK",
                    data={
                        "NotaFiscal": "001912881",
                        "Status": "OK",
                        "Material": "000000000000107338",
                        "Lote": "0000006932",
                    },
                )
            ]
        )
        terminal = FakeTerminalService(
            rows_by_table={
                "Transportes": [
                    {
                        "TransporteId": "45211605649199412402",
                        "TipoOperacao": "Descarga",
                        "NumeroTransporte": "6102252118",
                        "VeiculoCarreta1Id": "TSG0001",
                    }
                ],
                "Notas Fiscais Transporte": [
                    {
                        "NotaFiscalId": "NFE-1",
                        "TransporteId": "45211605649199412402",
                        "Numero": "1912881",
                    }
                ],
            }
        )
        service = SapTerminalEventService(
            {
                "sap_terminal_api": {
                    "enabled": True,
                    "auto_consult_on_invoice_add": True,
                    "upload_consulted_lots": True,
                }
            },
            event_bus=bus,
            terminal_service=terminal,
            api_client=api,
        )
        service.register()

        bus.publish(
            EXPEDIRE_TERMINAL_ROWS_ADDED,
            {
                "table_name": "Notas Fiscais Transporte",
                "rows": [{"Numero": "1912881", "TransporteId": "45211605649199412402"}],
            },
        )

        self.assertEqual(api.submitted[0].transport, "6102252118")
        uploaded = terminal.added[0][1][0]
        self.assertEqual(uploaded["NumeroTransporteSap"], "6102252118")
        self.assertNotIn("Transportes", uploaded)

    def test_consult_many_submits_all_invoices_in_one_sap_call(self):
        api = FakeSapClient(
            [
                SapTerminalResponseRow(
                    status="OK",
                    data={"NotaFiscal": "001000001", "Status": "OK"},
                ),
                SapTerminalResponseRow(
                    status="OK",
                    data={"NotaFiscal": "001000002", "Status": "OK"},
                ),
            ]
        )
        terminal = FakeTerminalService(rows_by_table={"Notas Fiscais Transporte": []})
        service = SapTerminalEventService(
            {"sap_terminal_api": {"enabled": True, "upload_consulted_lots": True}},
            event_bus=EventBus(),
            terminal_service=terminal,
            api_client=api,
        )

        service.handle_consult_many(
            [
                {
                    "NotaFiscalId": "NFE-1",
                    "Numero": "1000001",
                    "transport_record": {
                        "TipoOperacao": "Descarga",
                        "NumeroTransporte": "12918579",
                        "VeiculoCarreta1Id": "TSG0001",
                    },
                },
                {
                    "NotaFiscalId": "NFE-2",
                    "Numero": "1000002",
                    "transport_record": {
                        "TipoOperacao": "Descarga",
                        "NumeroTransporte": "12918579",
                        "VeiculoCarreta1Id": "TSG0001",
                    },
                },
            ]
        )

        self.assertEqual(len(api.calls), 1)
        self.assertEqual(len(api.calls[0]), 2)
        self.assertEqual([item.invoice_number for item in api.calls[0]], ["1000001", "1000002"])
        self.assertTrue(all(item.transport == "12918579" for item in api.calls[0]))

    def test_consult_updates_existing_lot_by_lote_key(self):
        response = SapTerminalResponseRow(
            status="OK",
            error="",
            data={
                "NotaFiscal": "001330088",
                "Status": "OK",
                "Transporte": "6101731874",
                "Material": "000000000000107338",
                "Lote": "0000006932",
                "Quantidade": "2.000",
            },
        )
        terminal = FakeTerminalService(
            rows_by_table={
                "Lotes Operacionais": [
                    {
                        "Lote": "0000006932",
                        "LoteId": "0000006932",
                        "_RowNumber": 7,
                        "PesoAtual": "1.000",
                    }
                ],
                "Notas Fiscais do Lote": [
                    {
                        "LoteNotaFiscalId": "0000006932|1330088",
                        "LoteId": "0000006932",
                        "NotaFiscalId": "1330088",
                    }
                ],
            }
        )
        service = SapTerminalEventService(
            {"sap_terminal_api": {"enabled": True}},
            event_bus=EventBus(),
            terminal_service=terminal,
            api_client=FakeSapClient([response]),
        )

        service.upload_consulted_lots([response])

        lot_edits = [item for item in terminal.edited if item[0] == "Lotes Operacionais"]
        lot_adds = [item for item in terminal.added if item[0] == "Lotes Operacionais"]
        self.assertEqual(lot_adds, [])
        self.assertTrue(lot_edits)
        self.assertEqual(lot_edits[0][1][0]["_RowNumber"], 7)
        self.assertEqual(lot_edits[0][1][0]["PesoAtual"], "2.000")
        link_tables = {item[0] for item in terminal.added + terminal.edited}
        self.assertIn("Notas Fiscais do Lote", link_tables)
        self.assertIn("Transportes do Lote", link_tables)

    def test_resolves_homologation_endpoint_from_environment(self):
        url = SapTerminalEventService._settings_url(
            {
                "environment": "homologacao",
                "homologation_url": "https://homolog.example/sap",
                "production_url": "https://prod.example/sap",
            }
        )

        self.assertEqual(url, "https://homolog.example/sap")

    def test_production_environment_requires_endpoint(self):
        with self.assertRaisesRegex(ValueError, "producao"):
            SapTerminalEventService._settings_url(
                {
                    "environment": "producao",
                    "homologation_url": "https://homolog.example/sap",
                    "production_url": "",
                }
            )

    def test_builds_authorization_header_from_settings(self):
        headers = SapTerminalEventService._settings_headers(
            {"authorization_header": "Basic TOKEN"}
        )

        self.assertEqual(headers["Authorization"], "Basic TOKEN")

    def test_builds_basic_authorization_when_only_token_is_configured(self):
        headers = SapTerminalEventService._settings_headers(
            {"authorization_header": "TOKEN"}
        )

        self.assertEqual(headers["Authorization"], "Basic TOKEN")


if __name__ == "__main__":
    unittest.main()
