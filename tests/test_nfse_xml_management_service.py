import unittest
from datetime import date

from app.services.nfse_xml_management_service import NfseXmlManagementService


class NfseXmlManagementServiceTest(unittest.TestCase):
    def test_extracts_management_fields_from_description(self):
        xml = b"""<?xml version="1.0" encoding="UTF-8"?>
<NFSe xmlns="http://www.sped.fazenda.gov.br/nfse">
  <infNFSe Id="NFS31362071225284506000443260000003883926060002972288">
    <nNFSe>2600000038839</nNFSe>
    <dhProc>2026-06-01T15:43:48-03:00</dhProc>
    <emit><CNPJ>25284506000443</CNPJ><xNome>TRANSPORTES SAO GERALDO LTDA</xNome></emit>
    <DPS>
      <infDPS>
        <dCompet>2026-06-01</dCompet>
        <toma><CNPJ>17469701006612</CNPJ><xNome>CLIENTE TESTE</xNome></toma>
        <serv><cServ>
          <cTribNac>160201</cTribNac>
          <xDescServ>NOTA FISCAL; 2051949, DATADA DE; 25.05.2026. CODIGO DE TRANSPORTE NUMERO; 6102555395 CENTRO: 9840 PLACA DO VEICULO ABC1D23 DEVOLUCAO</xDescServ>
          <cIntContrib>1602</cIntContrib>
        </cServ></serv>
        <valores><vServPrest><vServ>894.24</vServ></vServPrest></valores>
      </infDPS>
    </DPS>
    <valores><vLiq>867.41</vLiq><vISSQN>26.83</vISSQN></valores>
  </infNFSe>
</NFSe>"""

        parsed = NfseXmlManagementService().parse_content(xml, "NFSe_38839.xml")

        self.assertEqual(parsed.customer_invoice, "2051949")
        self.assertEqual(parsed.customer_invoice_issue_date, date(2026, 5, 25))
        self.assertEqual(parsed.transport_code, "6102555395")
        self.assertEqual(parsed.center, "9840")
        self.assertEqual(parsed.vehicle_plate, "ABC1D23")
        self.assertEqual(parsed.management_group, "Transportes")
        self.assertEqual(parsed.management_tag, "Devolucao")
        self.assertEqual(parsed.nfse_number, "38839")
        self.assertEqual(parsed.nfse_access_key, "31362071225284506000443260000003883926060002972288")

    def test_classifies_service_1104_as_warehouse(self):
        xml = b"""<?xml version="1.0" encoding="UTF-8"?>
<NFSe xmlns="http://www.sped.fazenda.gov.br/nfse">
  <infNFSe Id="NFS12345678901234567890123456789012345678901234567890">
    <nNFSe>100</nNFSe>
    <DPS><infDPS><serv><cServ>
      <cTribNac>1104</cTribNac>
      <xDescServ>ARMAZENAGEM NOTA FISCAL 123456 TRANSPORTE 6100000000</xDescServ>
    </cServ></serv></infDPS></DPS>
  </infNFSe>
</NFSe>"""

        parsed = NfseXmlManagementService().parse_content(xml)

        self.assertEqual(parsed.management_group, "Armazem")
        self.assertEqual(parsed.management_tag, "Armazem")


if __name__ == "__main__":
    unittest.main()
