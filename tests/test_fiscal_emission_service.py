from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.repositories.erp_foundation_repository import ErpFoundationRepository
from app.services.erp_foundation_service import ErpFoundationService
from app.services.fiscal_emission_service import FiscalEmissionService
from app.services.fiscal_soap_client import FiscalSoapResponse
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.serialization import pkcs12
from cryptography.x509.oid import NameOID
from tests.helpers import MemoryDatabase


def build_test_pfx(path, password: str = "123456") -> None:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    subject = issuer = x509.Name(
        [
            x509.NameAttribute(NameOID.COUNTRY_NAME, "BR"),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Expedire Teste"),
            x509.NameAttribute(NameOID.COMMON_NAME, "EXPEDIRE TESTE:12345678000190"),
        ]
    )
    now = datetime.now(UTC)
    cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1))
        .not_valid_after(now + timedelta(days=30))
        .sign(key, hashes.SHA256())
    )
    pfx = pkcs12.serialize_key_and_certificates(
        name=b"expedire-test",
        key=key,
        cert=cert,
        cas=None,
        encryption_algorithm=serialization.BestAvailableEncryption(password.encode()),
    )
    path.write_bytes(pfx)


def make_services(tmp_path):
    database = MemoryDatabase()
    repository = ErpFoundationRepository(database)
    erp = ErpFoundationService(repository)
    fiscal = FiscalEmissionService(repository, output_root=tmp_path)
    return erp, fiscal


class FakeSoapClient:
    def __init__(self, **_kwargs):
        pass

    def call(self, _endpoint, _xml):
        return FiscalSoapResponse(
            status_code=200,
            content=b"<ret><cStat>100</cStat><xMotivo>Autorizado</xMotivo><nProt>123</nProt><chCTe>351</chCTe></ret>",
            cstat="100",
            reason="Autorizado",
            protocol="123",
            access_key="351",
        )


def test_inspect_and_install_a1_certificate(tmp_path):
    pfx_path = tmp_path / "cert.pfx"
    build_test_pfx(pfx_path)
    _erp, fiscal = make_services(tmp_path)

    info = fiscal.inspect_certificate(pfx_path, "123456")
    certificate_id = fiscal.install_certificate(
        label="A1 Homologacao",
        certificate_path=pfx_path,
        password="123456",
        password_env="EXPEDIRE_TEST_CERT_PASSWORD",
    )

    assert info.holder_document == "12345678000190"
    assert certificate_id


def test_validate_payload_required_fields_for_cte(tmp_path):
    _erp, fiscal = make_services(tmp_path)

    errors = fiscal.validate_document_payload(
        "CT-e",
        {"issuer_cnpj": "12345678000190"},
    )

    assert any("cfop" in error for error in errors)
    assert any("freight_value" in error for error in errors)


def test_prepare_homologation_document_generates_signed_xml(tmp_path):
    pfx_path = tmp_path / "cert.pfx"
    build_test_pfx(pfx_path)
    erp, fiscal = make_services(tmp_path)
    fiscal.install_certificate(
        label="A1 Homologacao",
        certificate_path=pfx_path,
        password="123456",
    )
    document_id = erp.create_record(
        "transport_fiscal_document",
        {
            "document_number": "CTE-0001",
            "document_type": "CT-e",
            "environment": "homologacao",
            "series": "1",
            "issuer_cnpj": "12345678000190",
        },
    )
    payload = {
        "issuer_cnpj": "12345678000190",
        "issuer_state_registration": "123456",
        "uf": "BA",
        "municipality_code": "2927408",
        "cfop": "5353",
        "service_taker_document": "12345678000190",
        "sender_document": "12345678000190",
        "recipient_document": "12345678000190",
        "origin_municipality_code": "2927408",
        "destination_municipality_code": "3550308",
        "freight_value": "1000.00",
    }

    result = fiscal.prepare_homologation_document(
        document_id,
        payload,
        certificate_password="123456",
    )

    assert result["status"] == "Preparado"
    assert result["request_xml_path"]
    assert result["signed_xml_path"]
    assert "Signature" in (tmp_path / "CT-e" / "CTE-0001_signed.xml").read_text(encoding="utf-8")


def test_call_official_webservice_records_attempt_without_network(tmp_path):
    pfx_path = tmp_path / "cert.pfx"
    build_test_pfx(pfx_path)
    database = MemoryDatabase()
    repository = ErpFoundationRepository(database)
    erp = ErpFoundationService(repository)
    fiscal = FiscalEmissionService(
        repository,
        output_root=tmp_path,
        soap_client_factory=FakeSoapClient,
    )
    fiscal.install_certificate(
        label="A1 Homologacao",
        certificate_path=pfx_path,
        password="123456",
    )
    document_id = erp.create_record(
        "transport_fiscal_document",
        {
            "document_number": "CTE-0002",
            "document_type": "CT-e",
            "environment": "homologacao",
        },
    )
    xml_path = tmp_path / "cte.xml"
    xml_path.write_text("<cteProc/>", encoding="utf-8")

    result = fiscal.call_official_webservice(
        document_id,
        "authorize",
        uf="BA",
        certificate_password="123456",
        xml_path=str(xml_path),
    )
    record = erp.find_record("transport_fiscal_document", document_id)

    assert result["protocol"] == "123"
    assert result["access_key"] == "351"
    assert record["protocol"] == "123"
    assert record["access_key"] == "351"


def test_production_webservice_requires_explicit_release(tmp_path):
    pfx_path = tmp_path / "cert.pfx"
    build_test_pfx(pfx_path)
    database = MemoryDatabase()
    repository = ErpFoundationRepository(database)
    erp = ErpFoundationService(repository)
    fiscal = FiscalEmissionService(
        repository,
        output_root=tmp_path,
        config={"fiscal_webservices": {"allow_production": True}},
        soap_client_factory=FakeSoapClient,
    )
    fiscal.install_certificate(
        label="A1 Producao",
        certificate_path=pfx_path,
        password="123456",
        environment="producao",
    )
    fiscal.config = {}
    document_id = repository.create(
        "erp_transport_fiscal_documents",
        {
            "document_number": "CTE-0003",
            "document_type": "CT-e",
            "environment": "producao",
        },
    )
    xml_path = tmp_path / "cte.xml"
    xml_path.write_text("<cteProc/>", encoding="utf-8")

    try:
        fiscal.call_official_webservice(
            document_id,
            "authorize",
            uf="BA",
            certificate_password="123456",
            xml_path=str(xml_path),
        )
    except Exception as error:
        assert "producao esta bloqueado" in str(error)
    else:
        raise AssertionError("Esperava bloqueio de producao sem liberacao explicita.")


def test_production_webservice_passes_release_flag_to_client(tmp_path):
    pfx_path = tmp_path / "cert.pfx"
    build_test_pfx(pfx_path)
    database = MemoryDatabase()
    repository = ErpFoundationRepository(database)
    seen_kwargs = {}

    class CapturingSoapClient(FakeSoapClient):
        def __init__(self, **kwargs):
            seen_kwargs.update(kwargs)

    fiscal = FiscalEmissionService(
        repository,
        output_root=tmp_path,
        config={"fiscal_webservices": {"allow_production": True}},
        soap_client_factory=CapturingSoapClient,
    )
    fiscal.install_certificate(
        label="A1 Producao",
        certificate_path=pfx_path,
        password="123456",
        environment="producao",
    )
    document_id = repository.create(
        "erp_transport_fiscal_documents",
        {
            "document_number": "CTE-0004",
            "document_type": "CT-e",
            "environment": "producao",
        },
    )
    xml_path = tmp_path / "cte.xml"
    xml_path.write_text("<cteProc/>", encoding="utf-8")

    result = fiscal.call_official_webservice(
        document_id,
        "authorize",
        uf="BA",
        certificate_password="123456",
        xml_path=str(xml_path),
    )

    assert result["protocol"] == "123"
    assert seen_kwargs["allow_production"] is True
