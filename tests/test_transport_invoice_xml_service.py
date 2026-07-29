import tempfile
import unittest
from pathlib import Path

from app.services.transport_invoice_xml_service import TransportInvoiceXmlService

KEY = "31260712345678000123550010000001231000001234"
XML = f"""<?xml version="1.0" encoding="UTF-8"?>
<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe">
  <NFe><infNFe Id="NFe{KEY}">
    <ide><cUF>31</cUF><natOp>VENDA</natOp><mod>55</mod><serie>1</serie><nNF>123</nNF><dhEmi>2026-07-17T10:00:00-03:00</dhEmi></ide>
    <emit><CNPJ>12345678000123</CNPJ><xNome>EMITENTE SA</xNome><IE>123</IE><enderEmit><xLgr>Rua A</xLgr><nro>1</nro><xBairro>Centro</xBairro><cMun>3106200</cMun><xMun>Belo Horizonte</xMun><UF>MG</UF><CEP>30100000</CEP></enderEmit></emit>
    <dest><CNPJ>00987654000100</CNPJ><xNome>DESTINATARIO SA</xNome><enderDest><xLgr>Rua B</xLgr><nro>2</nro><xBairro>Industrial</xBairro><cMun>3136206</cMun><xMun>Joao Monlevade</xMun><UF>MG</UF><CEP>35930000</CEP></enderDest></dest>
    <det nItem="1"><prod><cProd>MAT1</cProd><xProd>Material</xProd><NCM>7201</NCM><CFOP>5102</CFOP><uCom>KG</uCom><qCom>10</qCom><vUnCom>2</vUnCom><vProd>20</vProd></prod></det>
    <total><ICMSTot><vProd>20</vProd><vFrete>1</vFrete><vSeg>0</vSeg><vDesc>0</vDesc><vIPI>0</vIPI><vICMS>3</vICMS><vNF>21</vNF></ICMSTot></total>
    <transp><transporta><CNPJ>11111111000111</CNPJ><xNome>TRANSPORTADORA</xNome></transporta><veicTransp><placa>ABC1D23</placa><UF>MG</UF></veicTransp><vol><qVol>2</qVol><pesoL>9</pesoL><pesoB>10</pesoB></vol></transp>
  </infNFe></NFe>
</nfeProc>"""


class TransportInvoiceXmlServiceTests(unittest.TestCase):
    def test_imports_xml_and_keeps_transport_reference(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / f"{KEY}.xml"
            path.write_text(XML, encoding="utf-8")
            service = TransportInvoiceXmlService(
                {"xml_folder": folder},
                row_provider=lambda _table: [],
            )
            values = service.import_by_access_key(
                {"TransporteId": "TRN-1", "TipoOperacao": "Descarga"},
                KEY,
            )

        self.assertEqual(values["TransporteId"], "TRN-1")
        self.assertEqual(values["Numero"], "123")
        self.assertEqual(values["EmitenteNome"], "EMITENTE SA")
        self.assertEqual(values["EmitenteMunicipioCodigo"], "3106200")
        self.assertEqual(values["DestinatarioCEP"], "35930000")
        self.assertEqual(values["ValorTotal"], "21")
        self.assertEqual(values["PesoBruto"], 10.0)
        self.assertEqual(values["XMLStatus"], "Importado")
        self.assertEqual(values["NotaFiscalId"], KEY)
        self.assertEqual(values["ChaveAcesso"], KEY)
        self.assertIn("MAT1", values["ItensJSON"])

    def test_creates_pending_note_when_xml_is_not_available(self):
        service = TransportInvoiceXmlService({}, row_provider=lambda _table: [])
        values = service.import_by_access_key({"TransporteId": "TRN-2"}, KEY)
        self.assertEqual(values["XMLStatus"], "Pendente")
        self.assertEqual(values["Numero"], "123")
        self.assertEqual(values["NotaFiscalId"], KEY)

    def test_ignores_unavailable_xml_notes_table(self):
        def unavailable(_table):
            raise RuntimeError(
                "Tabela 'XML Notas Fiscais' nao aceita sincronizacao remota legado."
            )

        service = TransportInvoiceXmlService({}, row_provider=unavailable)
        values = service.import_by_access_key({"TransporteId": "TRN-3"}, KEY)

        self.assertEqual(values["XMLStatus"], "Pendente")
        self.assertEqual(values["ChaveAcesso"], KEY)
        self.assertEqual(values["NotaFiscalId"], KEY)


if __name__ == "__main__":
    unittest.main()
