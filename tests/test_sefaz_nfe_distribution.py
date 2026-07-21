import base64
import gzip
import unittest

from app.services.sefaz_nfe_distribution_service import (
    SefazNfeDistributionError,
    SefazNfeDistributionService,
)


KEY = "31260712345678000123550010000001231000001234"
NFE = f"""<nfeProc xmlns="http://www.portalfiscal.inf.br/nfe">
<NFe><infNFe Id="NFe{KEY}"><ide><nNF>123</nNF></ide></infNFe></NFe>
</nfeProc>""".encode()


class FakeCertificate:
    def __init__(self, _path, _password):
        self.cnpj = "11111111000111"
        self.cert_files = ("certificate.pem", "key.pem")

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None


class FakeResponse:
    def __init__(self, content, status_code=200):
        self.content = content
        self.status_code = status_code
        self.ok = status_code < 400
        self.text = content.decode(errors="replace")


class FakeSession:
    def __init__(self, response):
        self.response = response
        self.request = None

    def post(self, url, **kwargs):
        self.request = (url, kwargs)
        return self.response

    def close(self):
        pass


def response_xml(document=None, *, status="138", reason="Documento localizado"):
    doc_zip = ""
    if document is not None:
        encoded = base64.b64encode(gzip.compress(document)).decode()
        doc_zip = f'<docZip NSU="1" schema="procNFe_v4.00.xsd">{encoded}</docZip>'
    return (
        '<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope">'
        "<soap:Body><retDistDFeInt xmlns=\"http://www.portalfiscal.inf.br/nfe\">"
        f"<cStat>{status}</cStat><xMotivo>{reason}</xMotivo><loteDistDFeInt>{doc_zip}"
        "</loteDistDFeInt></retDistDFeInt></soap:Body></soap:Envelope>"
    ).encode()


class SefazNfeDistributionTests(unittest.TestCase):
    def service(self, response):
        session = FakeSession(FakeResponse(response))
        service = SefazNfeDistributionService(
            {
                "certificate_path": "certificate.pfx",
                "sefaz_nfe_distribution": {"enabled": True, "author_uf_code": "31"},
            },
            "secret",
            session=session,
            certificate_factory=FakeCertificate,
        )
        return service, session

    def test_downloads_and_decompresses_full_nfe(self):
        service, session = self.service(response_xml(NFE))
        document = service.fetch_by_access_key(KEY)

        self.assertEqual(document.content, NFE)
        payload = session.request[1]["data"]
        self.assertIn(KEY.encode(), payload)
        self.assertIn(
            b'<distDFeInt xmlns="http://www.portalfiscal.inf.br/nfe" versao="1.01">',
            payload,
        )
        self.assertNotIn(b"ns0:", payload)
        self.assertNotIn(b"ns1:", payload)
        self.assertNotIn(b"ns2:", payload)
        self.assertEqual(session.request[1]["cert"], ("certificate.pem", "key.pem"))

    def test_reports_when_only_summary_is_available(self):
        summary = (
            f'<resNFe xmlns="http://www.portalfiscal.inf.br/nfe"><chNFe>{KEY}</chNFe></resNFe>'
        ).encode()
        service, _session = self.service(response_xml(summary))
        with self.assertRaisesRegex(SefazNfeDistributionError, "somente o resumo"):
            service.fetch_by_access_key(KEY)

    def test_reports_document_not_found_for_certificate(self):
        service, _session = self.service(
            response_xml(status="137", reason="Nenhum documento localizado")
        )
        with self.assertRaisesRegex(SefazNfeDistributionError, "nao foi localizada"):
            service.fetch_by_access_key(KEY)


if __name__ == "__main__":
    unittest.main()
