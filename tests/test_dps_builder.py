import gzip
import unittest
from datetime import date
from unittest.mock import MagicMock
from xml.etree import ElementTree as ET

from app.automation.nfse.adn_api_service import AdnApiClient
from app.models.entities.service_invoice_issue_request import ServiceInvoiceIssueRequest
from app.models.entities.service_recipient import ServiceRecipient
from app.services.dps_builder import (
    ProviderConfig,
    build_dps_id,
    build_dps_xml,
    next_dps_number,
)


class DpsBuilderTest(unittest.TestCase):
    def setUp(self):
        self.provider = ProviderConfig(
            cnpj="25284506000443",
            municipal_registration="12345",
            name="TRANSPORTES SAO GERALDO LTDA",
            municipality_code="3136207",
            environment="homologacao",
            series="1",
        )
        self.request = ServiceInvoiceIssueRequest(
            source_row=2,
            customer_invoice="2051949",
            customer_document="17469701006612",
            municipal_service="16.02",
            national_service="160201",
            service_value=894.24,
            transport_code="6102555395",
            description="NOTA FISCAL REFERENTE A PRESTACAO DE SERVICO",
        )

    def test_next_dps_number_padding(self):
        self.assertEqual(next_dps_number(0), "100000000000001")
        self.assertEqual(next_dps_number(41), "100000000000042")
        self.assertFalse(next_dps_number(41).startswith("0"))

    def test_build_dps_id_length(self):
        dps_id = build_dps_id(
            municipality_code="3136207",
            cnpj="25284506000443",
            series="1",
            n_dps="100000000000042",
        )
        self.assertEqual(len(dps_id), 45)
        self.assertTrue(dps_id.startswith("DPS31362072"))

    def test_build_dps_xml_structure(self):
        recipient = ServiceRecipient(
            document="17469701006612",
            name="ARCELORMITTAL BRASIL S/A",
            municipal_registration="999",
            address_street="Rua Teste",
            address_number="100",
            address_district="Centro",
            address_zip="35930000",
            municipality_code="3136207",
        )
        built = build_dps_xml(
            self.request,
            self.provider,
            n_dps="42",
            recipient=recipient,
            competence=date(2026, 6, 1),
        )
        self.assertEqual(built.n_dps, "100000000000042")
        self.assertIn('Id="DPS', built.xml)
        root = ET.fromstring(built.xml)
        ns = {"n": "http://www.sped.fazenda.gov.br/nfse"}
        self.assertEqual(root.find("n:infDPS/n:tpAmb", ns).text, "2")
        self.assertEqual(root.find("n:infDPS/n:nDPS", ns).text, "100000000000042")
        self.assertEqual(
            root.find("n:infDPS/n:prest/n:CNPJ", ns).text, "25284506000443"
        )
        self.assertEqual(
            root.find("n:infDPS/n:toma/n:CNPJ", ns).text, "17469701006612"
        )
        self.assertEqual(
            root.find("n:infDPS/n:serv/n:cServ/n:cTribNac", ns).text, "160201"
        )
        self.assertEqual(
            root.find("n:infDPS/n:valores/n:vServPrest/n:vServ", ns).text, "894.24"
        )
        # Signature must not be present before signing
        self.assertIsNone(
            root.find("{http://www.w3.org/2000/09/xmldsig#}Signature")
        )


class AdnSubmitDpsTest(unittest.TestCase):
    def test_gzip_b64_roundtrip(self):
        encoded = AdnApiClient._gzip_b64("<DPS>ok</DPS>")
        raw = AdnApiClient._decode_document(encoded.encode())
        self.assertIn(b"<DPS>ok</DPS>", raw)

    def test_format_sefin_errors(self):
        message = AdnApiClient._format_sefin_errors(
            {
                "erros": [
                    {
                        "Codigo": "E0001",
                        "Descricao": "Rejeicao",
                        "Complemento": "campo x",
                    }
                ]
            }
        )
        self.assertIn("E0001", message)
        self.assertIn("Rejeicao", message)

    def test_signed_xml_has_no_namespace_prefixes(self):
        from cryptography import x509
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.x509.oid import NameOID
        from datetime import datetime, timedelta, timezone
        from pathlib import Path
        import tempfile

        from app.services.dps_signer import sign_dps_xml

        request = ServiceInvoiceIssueRequest(
            2, "2051949", "17469701006612", "16.02", "160201", 894.24, "1", "DESC"
        )
        built = build_dps_xml(
            request,
            ProviderConfig(cnpj="25284506000443", environment="homologacao"),
            n_dps="1",
        )
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        subject = issuer = x509.Name(
            [x509.NameAttribute(NameOID.COMMON_NAME, "TEST 25284506000443")]
        )
        cert = (
            x509.CertificateBuilder()
            .subject_name(subject)
            .issuer_name(issuer)
            .public_key(key.public_key())
            .serial_number(1)
            .not_valid_before(datetime.now(timezone.utc) - timedelta(days=1))
            .not_valid_after(datetime.now(timezone.utc) + timedelta(days=1))
            .sign(key, hashes.SHA256())
        )
        td = Path(tempfile.mkdtemp())
        cert_path = td / "c.pem"
        key_path = td / "k.pem"
        cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
        key_path.write_bytes(
            key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
        signed = sign_dps_xml(
            built.xml, certificate_pem=cert_path, private_key_pem=key_path
        )
        self.assertNotIn("ds:", signed)
        self.assertNotIn("ns0:", signed)
        self.assertIn('<Signature xmlns="http://www.w3.org/2000/09/xmldsig#">', signed)

    def test_submit_dps_posts_payload(self):
        client = AdnApiClient(("cert.pem", "key.pem"), minimum_interval=0)
        response = MagicMock()
        response.status_code = 201
        response.headers = {}
        response.json.return_value = {
            "chaveAcesso": "3136207" + "0" * 43,
            "idDps": "DPS123",
            "nfseXmlGZipB64": AdnApiClient._gzip_b64(
                b"""<?xml version="1.0"?><NFSe xmlns="http://www.sped.fazenda.gov.br/nfse">
                <infNFSe Id="NFS31362071225284506000443260000003883926060002972288">
                <nNFSe>2600000038839</nNFSe></infNFSe></NFSe>"""
            ),
        }
        response.ok = True
        client.session.post = MagicMock(return_value=response)
        client._last_request_at = 0

        result = client.submit_dps("<DPS/>")
        self.assertTrue(result["access_key"].startswith("3136207"))
        self.assertTrue(result["nfse_xml"].startswith(b"<?xml") or b"<NFSe" in result["nfse_xml"])
        client.session.post.assert_called_once()
        args, kwargs = client.session.post.call_args
        self.assertIn("/nfse", args[0])
        self.assertIn("dpsXmlGZipB64", kwargs["json"])
        client.close()


if __name__ == "__main__":
    unittest.main()
