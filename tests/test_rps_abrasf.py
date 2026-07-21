import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock
from xml.etree import ElementTree as ET

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from app.automation.nfse.abrasf_api_service import AbrasfApiClient, AbrasfApiError
from app.models.entities.service_invoice_issue_request import ServiceInvoiceIssueRequest
from app.models.entities.service_recipient import ServiceRecipient
from app.services.dps_builder import ProviderConfig
from app.services.rps_builder import (
    abrasf_optante_simples,
    build_gerar_nfse_xml,
    format_item_lista_servico,
    next_rps_number,
)
from app.services.rps_signer import sign_rps_xml


class RpsBuilderTest(unittest.TestCase):
    def setUp(self):
        self.provider = ProviderConfig(
            cnpj="25284506000443",
            municipal_registration="12345",
            name="TRANSPORTES SAO GERALDO LTDA",
            municipality_code="3136207",
            series="1",
            regime_simples="3",
            aliquota_iss="2.00",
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

    def test_next_rps_number(self):
        self.assertEqual(next_rps_number(0), "1")
        self.assertEqual(next_rps_number(41), "42")

    def test_format_item_lista(self):
        self.assertEqual(format_item_lista_servico("16.02"), "16.02")
        self.assertEqual(format_item_lista_servico("1602"), "16.02")

    def test_optante_simples_mapping(self):
        self.assertEqual(abrasf_optante_simples("3"), "1")
        self.assertEqual(abrasf_optante_simples("1"), "2")

    def test_build_gerar_nfse_structure(self):
        recipient = ServiceRecipient(
            document="17469701006612",
            name="ARCELORMITTAL BRASIL S/A",
            address_street="Rua Teste",
            address_number="100",
            address_district="Centro",
            address_state="MG",
            address_zip="35930000",
            municipality_code="3136207",
        )
        built = build_gerar_nfse_xml(
            self.request,
            self.provider,
            n_rps="42",
            recipient=recipient,
            competence=date(2026, 6, 1),
        )
        self.assertEqual(built.number, "42")
        self.assertEqual(built.series, "1")
        root = ET.fromstring(built.xml)
        ns = {"a": "http://www.abrasf.org.br/nfse.xsd"}
        inf = root.find("a:Rps/a:InfDeclaracaoPrestacaoServico", ns)
        self.assertIsNotNone(inf)
        self.assertTrue(inf.get("Id", "").startswith("rps"))
        self.assertEqual(
            inf.find("a:Servico/a:ItemListaServico", ns).text,
            "16.02",
        )
        self.assertEqual(
            inf.find("a:Servico/a:CodigoTributacaoMunicipio", ns).text,
            "16.02",
        )
        self.assertEqual(inf.find("a:OptanteSimplesNacional", ns).text, "1")
        self.assertEqual(
            inf.find("a:Prestador/a:CpfCnpj/a:Cnpj", ns).text,
            "25284506000443",
        )
        self.assertEqual(
            inf.find("a:TomadorServico/a:RazaoSocial", ns).text,
            "ARCELORMITTAL BRASIL S/A",
        )

    def test_sign_rps_inserts_signature(self):
        built = build_gerar_nfse_xml(self.request, self.provider, n_rps="1")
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
        signed = sign_rps_xml(
            built.xml, certificate_pem=cert_path, private_key_pem=key_path
        )
        self.assertIn("Signature", signed)
        self.assertIn("InfDeclaracaoPrestacaoServico", signed)

    def test_parse_gerar_nfse_success_response(self):
        client = AbrasfApiClient(("cert.pem", "key.pem"), minimum_interval=0)
        # Formato real EL: GerarNfseResponse aninhado + outputXML em CDATA
        payload = """<?xml version="1.0" encoding="UTF-8"?>
<GerarNfseResposta xmlns="http://www.abrasf.org.br/nfse.xsd">
  <ListaNfse>
    <CompNfse>
      <Nfse>
        <InfNfse>
          <Numero>12345</Numero>
          <CodigoVerificacao>ABCD1234</CodigoVerificacao>
        </InfNfse>
      </Nfse>
    </CompNfse>
  </ListaNfse>
</GerarNfseResposta>"""
        soap = f"""<?xml version="1.0"?>
<S:Envelope xmlns:S="http://schemas.xmlsoap.org/soap/envelope/">
  <S:Body>
    <ns2:GerarNfseResponse xmlns:ns2="http://nfse.abrasf.org.br">
      <ns2:GerarNfseResponse>
        <outputXML><![CDATA[{payload}]]></outputXML>
      </ns2:GerarNfseResponse>
    </ns2:GerarNfseResponse>
  </S:Body>
</S:Envelope>"""
        result = client._parse_gerar_nfse_response(soap)
        self.assertEqual(result.nfse_number, "12345")
        self.assertEqual(result.access_key, "ABCD1234")
        client.close()

    def test_parse_soap_fault(self):
        client = AbrasfApiClient(("cert.pem", "key.pem"), minimum_interval=0)
        soap = """<?xml version="1.0"?>
<S:Envelope xmlns:S="http://schemas.xmlsoap.org/soap/envelope/">
  <S:Body>
    <S:Fault>
      <faultcode>S:Server</faultcode>
      <faultstring>Unmarshalling Error: Unexpected element</faultstring>
    </S:Fault>
  </S:Body>
</S:Envelope>"""
        with self.assertRaises(AbrasfApiError) as ctx:
            client._parse_gerar_nfse_response(soap)
        self.assertIn("SOAP Fault", str(ctx.exception))
        self.assertIn("Unmarshalling", str(ctx.exception))
        client.close()

    def test_parse_gerar_nfse_error_messages(self):
        client = AbrasfApiClient(("cert.pem", "key.pem"), minimum_interval=0)
        payload = """<?xml version="1.0" encoding="UTF-8"?>
<GerarNfseResposta xmlns="http://www.abrasf.org.br/nfse.xsd">
  <ListaMensagemRetorno>
    <MensagemRetorno>
      <Codigo>E160</Codigo>
      <Mensagem>RPS ja informado</Mensagem>
    </MensagemRetorno>
  </ListaMensagemRetorno>
</GerarNfseResposta>"""
        soap = f"""<?xml version="1.0"?>
<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/">
  <s:Body>
    <GerarNfseResponse xmlns="http://nfse.abrasf.org.br">
      <outputXML>{payload.replace("<", "&lt;").replace(">", "&gt;")}</outputXML>
    </GerarNfseResponse>
  </s:Body>
</s:Envelope>"""
        with self.assertRaises(AbrasfApiError) as ctx:
            client._parse_gerar_nfse_response(soap)
        self.assertIn("E160", str(ctx.exception))
        client.close()

    def test_gerar_nfse_posts_soap(self):
        client = AbrasfApiClient(
            ("cert.pem", "key.pem"),
            endpoint="https://example.test/nfse/NfseWSService",
            minimum_interval=0,
        )
        payload = """<?xml version="1.0"?><GerarNfseResposta xmlns="http://www.abrasf.org.br/nfse.xsd">
        <ListaNfse><CompNfse><Nfse><InfNfse>
        <Numero>9</Numero><CodigoVerificacao>XYZ</CodigoVerificacao>
        </InfNfse></Nfse></CompNfse></ListaNfse></GerarNfseResposta>"""
        response = MagicMock()
        response.status_code = 200
        response.text = f"""<?xml version="1.0"?>
        <soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">
          <soap:Body><GerarNfseResponse xmlns="http://nfse.abrasf.org.br">
            <outputXML><![CDATA[{payload}]]></outputXML>
          </GerarNfseResponse></soap:Body></soap:Envelope>"""
        client.session.post = MagicMock(return_value=response)
        result = client.gerar_nfse("<GerarNfseEnvio/>")
        self.assertEqual(result.nfse_number, "9")
        args, kwargs = client.session.post.call_args
        self.assertEqual(args[0], "https://example.test/nfse/NfseWSService")
        body = kwargs["data"].decode("utf-8")
        self.assertIn("GerarNfse", body)
        self.assertIn("nfseDadosMsg", body)
        self.assertIn("<![CDATA[", body)
        self.assertIn("GerarNfseEnvio", body)
        client.close()

    def test_empty_gerar_response_message(self):
        client = AbrasfApiClient(("cert.pem", "key.pem"), minimum_interval=0)
        soap = (
            "<?xml version='1.0' encoding='UTF-8'?>"
            '<S:Envelope xmlns:S="http://schemas.xmlsoap.org/soap/envelope/">'
            "<S:Body>"
            '<ns2:GerarNfseResponse xmlns:ns2="http://nfse.abrasf.org.br"/>'
            "</S:Body></S:Envelope>"
        )
        with self.assertRaises(AbrasfApiError) as ctx:
            client._parse_gerar_nfse_response(soap)
        self.assertIn("GerarNfseResponse vazio", str(ctx.exception))
        client.close()


if __name__ == "__main__":
    unittest.main()
