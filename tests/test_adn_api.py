import base64
import gzip
import json
import unittest
from datetime import date
from unittest.mock import Mock

import requests
from app.automation.nfse.adn_api_service import AdnApiClient, PfxCertificate
from app.automation.nfse.invoice_utils import find_invoice, xml_identity
from app.models.entities.invoice_request import InvoiceRequest

ACCESS_KEY = "1234567890123456789012" + "0000000038839" + "123456789012345"
NFSE_XML = f"""<?xml version="1.0" encoding="UTF-8"?>
<NFSe xmlns="http://www.sped.fazenda.gov.br/nfse">
  <infNFSe Id="NFS{ACCESS_KEY}">
    <nNFSe>38839</nNFSe>
    <dhProc>2026-06-01T10:20:30-03:00</dhProc>
  </infNFSe>
</NFSe>""".encode()


class AdnApiTests(unittest.TestCase):
    def test_extract_cnpj_prefers_common_name(self):
        subject = (
            "CN=TRANSPORTES SAO GERALDO LTDA:25284506000443,"
            "OU=videoconferencia,OU=29118636000114,OU=RFB e-CNPJ A1,"
            "O=ICP-Brasil,C=BR"
        )
        self.assertEqual(PfxCertificate._extract_cnpj(subject), "25284506000443")

    def test_parses_compressed_json_batch(self):
        encoded = base64.b64encode(gzip.compress(NFSE_XML)).decode()
        payload = json.dumps(
            {
                "ultNSU": 18,
                "maxNSU": 30,
                "documentos": [{"NSU": 18, "xmlDFe": encoded}],
            }
        ).encode()
        batch = AdnApiClient._parse_batch(payload, "application/json", 0)
        self.assertEqual(batch.last_nsu, 18)
        self.assertEqual(batch.max_nsu, 30)
        self.assertEqual(batch.documents[0].content, NFSE_XML)

    def test_extracts_identity_and_matches_spreadsheet(self):
        identity = xml_identity(NFSE_XML)
        self.assertEqual(identity["number"], "38839")
        self.assertEqual(identity["access_key"], ACCESS_KEY)
        self.assertEqual(identity["issue_date"], date(2026, 6, 1))
        invoice = InvoiceRequest("000038839", 4, date(2026, 6, 1))
        self.assertIs(find_invoice([invoice], identity), invoice)

    def test_single_json_document_is_supported(self):
        encoded = base64.b64encode(NFSE_XML).decode()
        batch = AdnApiClient._parse_batch(
            json.dumps({"nsu": 7, "xml": encoded}).encode(),
            "application/json",
            6,
        )
        self.assertEqual(batch.documents[0].nsu, 7)
        self.assertEqual(batch.documents[0].content, NFSE_XML)

    def test_parses_nfse_query_response_field(self):
        encoded = base64.b64encode(gzip.compress(NFSE_XML)).decode()
        payload = json.dumps(
            {
                "tipoAmbiente": "PRODUCAO",
                "chaveAcesso": ACCESS_KEY,
                "nfseXmlGZipB64": encoded,
                "erros": [],
            }
        ).encode()
        batch = AdnApiClient._parse_batch(payload, "application/json", 0)
        self.assertEqual(len(batch.documents), 1)
        self.assertEqual(batch.documents[0].content, NFSE_XML)

    def test_retries_after_api_rate_limit(self):
        limited = requests.Response()
        limited.status_code = 429
        limited.headers["Retry-After"] = "2"
        success = requests.Response()
        success.status_code = 200
        success._content = b"ok"

        client = AdnApiClient(("certificate.pem", "key.pem"), minimum_interval=0)
        client.session.get = Mock(side_effect=[limited, success])
        waits = []
        client._wait = waits.append

        response = client._get("https://example.invalid/test")

        self.assertIs(response, success)
        self.assertEqual(waits[0], 2.0)
        self.assertAlmostEqual(waits[1], 5.0, places=1)
        self.assertEqual(client.minimum_interval, 5.0)
        self.assertEqual(client.session.get.call_count, 2)
        client.close()


if __name__ == "__main__":
    unittest.main()
