from __future__ import annotations

import pytest
from app.services.fiscal_soap_client import FiscalSoapClient
from app.services.fiscal_webservice_catalog import (
    FiscalEndpoint,
    FiscalEndpointError,
    resolve_fiscal_endpoint,
)


def test_resolve_cte_authorization_endpoint_for_ba_uses_svrs_homologation():
    endpoint = resolve_fiscal_endpoint(
        document_type="CT-e",
        operation="authorize",
        uf="BA",
        environment="homologacao",
    )

    assert endpoint.provider == "SVRS"
    assert "cte-homologacao.svrs.rs.gov.br" in endpoint.url
    assert "CTeRecepcaoSincV4" in endpoint.url


def test_resolve_mdfe_close_endpoint():
    endpoint = resolve_fiscal_endpoint(
        document_type="MDF-e",
        operation="close",
        uf="BA",
        environment="homologacao",
    )

    assert endpoint.provider == "SVRS"
    assert endpoint.operation == "close"
    assert "MDFeRecepcaoEvento" in endpoint.url


def test_resolve_nfe_query_with_override():
    endpoint = resolve_fiscal_endpoint(
        document_type="NF-e",
        operation="query",
        uf="BA",
        environment="homologacao",
        provider="BA",
        overrides={
            "NF-e.query.BA.homologacao.BA": "https://homologacao.example.test/{service}.asmx"
        },
    )

    assert endpoint.provider == "BA"
    assert endpoint.url == "https://homologacao.example.test/NFeConsultaProtocolo4.asmx"


def test_resolve_mg_nfe_homologation_endpoint_from_official_sef_mg_pattern():
    endpoint = resolve_fiscal_endpoint(
        document_type="NF-e",
        operation="authorize",
        uf="MG",
        environment="homologacao",
    )

    assert endpoint.provider == "MG"
    assert endpoint.url == "https://hnfe.fazenda.mg.gov.br/nfe2/services/NFeAutorizacao4"


def test_resolve_mg_nfce_homologation_endpoint_from_official_sef_mg_pattern():
    endpoint = resolve_fiscal_endpoint(
        document_type="NFC-e",
        operation="status",
        uf="MG",
        environment="homologacao",
    )

    assert endpoint.provider == "MG"
    assert endpoint.url == "https://hnfce.fazenda.mg.gov.br/nfce/services/NFeStatusServico4"


def test_resolve_mg_cte_os_authorization_uses_os_service():
    endpoint = resolve_fiscal_endpoint(
        document_type="CT-e OS",
        operation="authorize",
        uf="MG",
        environment="homologacao",
    )

    assert endpoint.provider == "MG"
    assert endpoint.url == "https://hcte.fazenda.mg.gov.br/cte/services/CTeRecepcaoOSV4"


def test_resolve_mg_mdfe_uses_svrs_authorizer():
    endpoint = resolve_fiscal_endpoint(
        document_type="MDF-e",
        operation="authorize",
        uf="MG",
        environment="homologacao",
    )

    assert endpoint.provider == "SVRS"
    assert "mdfe-homologacao.svrs.rs.gov.br" in endpoint.url


@pytest.mark.parametrize("document_type", ["CIOT", "SOT"])
def test_provider_routed_documents_require_external_provider(document_type):
    with pytest.raises(FiscalEndpointError):
        resolve_fiscal_endpoint(
            document_type=document_type,
            operation="authorize",
            uf="BA",
            environment="homologacao",
        )


def test_soap_envelope_uses_document_message_name():
    endpoint = FiscalEndpoint(
        document_type="CT-e",
        operation="authorize",
        environment="homologacao",
        uf="BA",
        provider="SVRS",
        url="https://example.test/ws",
        soap_action="http://www.portalfiscal.inf.br/cte/wsdl/CTeRecepcaoSincV4/cTeRecepcaoSincV4",
        namespace="http://www.portalfiscal.inf.br/cte/wsdl/CTeRecepcaoSincV4",
    )

    envelope = FiscalSoapClient._envelope(endpoint, "<cteProc/>").decode()

    assert "<cteDadosMsg><cteProc/></cteDadosMsg>" in envelope
    assert "cTeRecepcaoSincV4" in envelope
