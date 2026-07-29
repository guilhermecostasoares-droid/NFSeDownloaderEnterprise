import base64
import gzip

from app.services.sefaz_cte_distribution_service import SefazCteDistributionService

CTE = b'<cteProc xmlns="http://www.portalfiscal.inf.br/cte"><CTe/></cteProc>'


class FakeCertificate:
    def __init__(self, _path, _password):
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


def response_xml(document=CTE):
    encoded = base64.b64encode(gzip.compress(document)).decode()
    return (
        '<soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope">'
        '<soap:Body><retDistDFeInt xmlns="http://www.portalfiscal.inf.br/cte">'
        "<cStat>138</cStat><xMotivo>Documento localizado</xMotivo>"
        "<ultNSU>12</ultNSU><maxNSU>12</maxNSU><loteDistDFeInt>"
        f'<docZip NSU="12" schema="procCTe_v4.00.xsd">{encoded}</docZip>'
        "</loteDistDFeInt></retDistDFeInt></soap:Body></soap:Envelope>"
    ).encode()


def test_cte_distribution_downloads_documents_by_last_nsu():
    session = FakeSession(FakeResponse(response_xml()))
    service = SefazCteDistributionService(
        {
            "certificate_path": "certificate.pfx",
            "sefaz_cte_distribution": {"endpoint": "https://cte.example/ws"},
        },
        "secret",
        session=session,
        certificate_factory=FakeCertificate,
    )

    batch = service.fetch_by_last_nsu(
        issuer_cnpj="12.345.678/0001-23",
        last_nsu="11",
        environment="homologacao",
        uf_code="31",
    )

    assert batch.last_nsu == "12"
    assert batch.max_nsu == "12"
    assert batch.documents[0].content == CTE
    assert b"<ultNSU>000000000000011</ultNSU>" in session.request[1]["data"]
    assert session.request[1]["cert"] == ("certificate.pem", "key.pem")
