import unittest
from datetime import date
from unittest.mock import Mock

import requests
from app.automation.sap.terminal_api_service import (
    SapTerminalApiClient,
    SapTerminalApiError,
    SapTerminalConfig,
    SapTerminalItem,
)


class SapTerminalApiTests(unittest.TestCase):
    def test_builds_receipt_payload_with_sap_formats(self):
        payload = SapTerminalApiClient.build_payload(
            [
                SapTerminalItem(
                    operation="R",
                    operation_date=date(2026, 7, 17),
                    invoice_number="1330088",
                    transport="6101731874",
                    plate="AAA-1234",
                    invoice_date="2026-07-01",
                    ag_re="re",
                    material="107338",
                    batch="0000006932",
                    quantity="1,2",
                    unit="kg",
                )
            ],
            SapTerminalConfig(node="BMG-TERMINAL"),
        )

        row = payload["Rows"][0]
        self.assertEqual(payload["Origem"], "TERMINAL")
        self.assertEqual(row["Operacao"], "R")
        self.assertEqual(row["DataOperacao"], "20260717")
        self.assertEqual(row["NotaFiscal"], "001330088")
        self.assertEqual(row["Placa"], "AAA-1234")
        self.assertEqual(row["Material"], "000000000000107338")
        self.assertEqual(row["Quantidade"], "1.20")
        self.assertEqual(row["UnidadeMedida"], "KG")

    def test_formats_plate_with_hyphen_for_sap(self):
        payload = SapTerminalApiClient.build_payload(
            [
                SapTerminalItem(
                    operation="C",
                    operation_date="20260717",
                    invoice_number="1912881",
                    transport="6102252118",
                    plate="TSG0001",
                )
            ]
        )

        self.assertEqual(payload["Rows"][0]["Placa"], "TSG-0001")

    def test_builds_block_payload(self):
        payload = SapTerminalApiClient.build_payload(
            [
                SapTerminalItem(
                    operation="B",
                    operation_date="20260717",
                    invoice_number="1330088",
                    ag_re="RE",
                    material="107338",
                    batch="0000006932",
                    quantity=2,
                    unit="TO",
                    block=True,
                    block_reason="003",
                    observation="Etiqueta ilegivel",
                )
            ]
        )

        row = payload["Rows"][0]
        self.assertEqual(row["Bloquear"], "X")
        self.assertEqual(row["MotivoBloqueio"], "003")
        self.assertEqual(row["Observacao"], "Etiqueta ilegivel")

    def test_rejects_mixed_operations(self):
        with self.assertRaises(SapTerminalApiError):
            SapTerminalApiClient.build_payload(
                [
                    SapTerminalItem(operation="M"),
                    SapTerminalItem(operation="C", operation_date="20260717", invoice_number="1"),
                ]
            )

    def test_rejects_missing_required_field(self):
        with self.assertRaisesRegex(SapTerminalApiError, "Transporte"):
            SapTerminalApiClient.build_payload(
                [
                    SapTerminalItem(
                        operation="R",
                        operation_date="20260717",
                        invoice_number="1330088",
                        plate="AAA-1234",
                        invoice_date="20260701",
                        ag_re="RE",
                        material="107338",
                        batch="0000006932",
                        quantity="1.2",
                        unit="KG",
                    )
                ]
            )

    def test_raises_on_sap_nok_response(self):
        response = requests.Response()
        response.status_code = 200
        response._content = b'{"Rows":[{"Status":"NOK","Erro":"Existe mais de uma Operacao"}]}'
        session = requests.Session()
        session.post = Mock(return_value=response)
        client = SapTerminalApiClient(session=session)

        with self.assertRaisesRegex(SapTerminalApiError, "Existe mais"):
            client.submit([SapTerminalItem(operation="M")])

    def test_unauthorized_error_reports_authorization_header_presence(self):
        response = requests.Response()
        response.status_code = 401
        response._content = b"Unauthorized"
        session = requests.Session()
        session.post = Mock(return_value=response)
        client = SapTerminalApiClient(
            session=session,
            headers={"Authorization": "Basic TOKEN"},
        )

        with self.assertRaises(SapTerminalApiError) as context:
            client.submit(
                [
                    SapTerminalItem(
                        operation="C",
                        operation_date="20260717",
                        invoice_number="1912881",
                    )
                ]
            )

        message = str(context.exception)
        self.assertIn('"Authorization": "Basic ***presente***"', message)
        self.assertNotIn("Basic TOKEN", message)

    def test_returns_consult_rows(self):
        response = requests.Response()
        response.status_code = 200
        response._content = (
            b'{"Rows":[{"NotaFiscal":"001330088","Status":"OK",'
            b'"Transporte":"6101731874","StatusNotaFiscal":"RECEBIDA"}]}'
        )
        session = requests.Session()
        session.post = Mock(return_value=response)
        client = SapTerminalApiClient(session=session)

        rows = client.consult_invoice(
            invoice_number="1330088",
            transport="6101731874",
            operation_date="20260717",
        )

        self.assertEqual(rows[0].status, "OK")
        self.assertEqual(rows[0].data["StatusNotaFiscal"], "RECEBIDA")


if __name__ == "__main__":
    unittest.main()
