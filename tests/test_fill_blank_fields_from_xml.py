import tempfile
import unittest
from datetime import date
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.controllers.management_controller import ManagementController
from app.models.entities.service_invoice_record import ServiceInvoiceRecord


SAMPLE_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<NFSe xmlns="http://www.sped.fazenda.gov.br/nfse">
  <infNFSe Id="NFS31362071225284506000443260000003895826060002972288">
    <nNFSe>2600000038958</nNFSe>
    <cVerif>3d50abcaf</cVerif>
    <dhProc>2026-06-01T15:43:48-03:00</dhProc>
    <emit><CNPJ>25284506000443</CNPJ><xNome>TRANSPORTES SAO GERALDO LTDA</xNome></emit>
    <DPS>
      <infDPS>
        <dCompet>2026-06-01</dCompet>
        <toma><CNPJ>17469701006612</CNPJ><xNome>CLIENTE TESTE</xNome></toma>
        <serv><cServ>
          <cTribNac>160201</cTribNac>
          <xDescServ>NOTA FISCAL; 2054221, DATADA DE; 25.05.2026. CODIGO DE TRANSPORTE NUMERO; 6102562151 CENTRO: 9840 PLACA DO VEICULO ABC1D23 DEVOLUCAO</xDescServ>
          <cIntContrib>1602</cIntContrib>
        </cServ></serv>
        <valores><vServPrest><vServ>747.29</vServ></vServPrest></valores>
      </infDPS>
    </DPS>
    <valores><vLiq>747.29</vLiq><vISSQN>23.11</vISSQN></valores>
  </infNFSe>
</NFSe>"""


class FillBlankFieldsFromXmlTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.xml_folder = Path(self.temp_dir.name)
        self.xml_path = self.xml_folder / "NFSe_38958.xml"
        self.xml_path.write_bytes(SAMPLE_XML)

        self.repo = MagicMock()
        config = MagicMock()
        config.get = lambda key, default=None: (
            str(self.xml_folder) if key == "xml_folder" else default
        )
        container = SimpleNamespace(
            service_invoice_repository=self.repo,
            config=config,
        )
        self.controller = ManagementController(container)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_fills_only_blank_fields_and_persists(self):
        record = ServiceInvoiceRecord(
            id=10,
            customer_invoice="2054221",
            nfse_number="38958",
            verification_code="3d50abcaf",
            issue_date=date(2026, 6, 1),
            transport_code="6102562151",
            net_value=747.29,
            iss_value=23.11,
            service_value=0.0,
            customer_name="",
            customer_document="",
            customer_invoice_issue_date=None,
            nfse_access_key="",
            center="",
            vehicle_plate="",
            xml_path="",
        )

        self.assertTrue(self.controller.fill_blank_fields_from_xml(record))
        self.repo.update_management_fields.assert_called_once()
        record_id, values = self.repo.update_management_fields.call_args.args
        self.assertEqual(record_id, 10)
        self.assertEqual(values["customer_name"], "CLIENTE TESTE")
        self.assertEqual(values["customer_document"], "17469701006612")
        self.assertEqual(values["customer_invoice_issue_date"], date(2026, 5, 25))
        self.assertEqual(values["service_value"], 747.29)
        self.assertEqual(values["center"], "9840")
        self.assertEqual(values["vehicle_plate"], "ABC1D23")
        self.assertIn("xml_path", values)
        self.assertNotIn("customer_invoice", values)
        self.assertNotIn("transport_code", values)
        self.assertNotIn("net_value", values)

    def test_filtered_stats(self):
        with_xml = ServiceInvoiceRecord(
            id=1,
            nfse_number="38958",
            customer_name="",
            service_value=0.0,
        )
        without_xml = ServiceInvoiceRecord(id=2, nfse_number="99999", customer_name="")
        already_filled = ServiceInvoiceRecord(
            id=3,
            nfse_number="38958",
            customer_name="JA PREENCHIDO",
            customer_document="17469701006612",
            customer_invoice="2054221",
            customer_invoice_issue_date=date(2026, 5, 25),
            nfse_access_key="31362071225284506000443260000003895826060002972288",
            verification_code="3d50abcaf",
            issue_date=date(2026, 6, 1),
            municipal_service="1602",
            national_service="160201",
            service_value=747.29,
            net_value=747.29,
            iss_value=23.11,
            transport_code="6102562151",
            center="9840",
            vehicle_plate="ABC1D23",
            model="Devolucao",
            management_group="Transportes",
            management_tag="Devolucao",
            description="x",
            xml_path=str(self.xml_path),
        )

        stats = self.controller.fill_filtered_blank_fields_from_xml(
            [with_xml, without_xml, already_filled]
        )
        self.assertEqual(stats["updated"], 1)
        self.assertEqual(stats["skipped_no_xml"], 1)
        self.assertEqual(stats["skipped_no_blank"], 1)
        self.assertEqual(stats["errors"], 0)


if __name__ == "__main__":
    unittest.main()
