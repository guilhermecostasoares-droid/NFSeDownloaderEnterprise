from __future__ import annotations

import pytest
from app.services.fiscal_official_xml_builder import (
    FiscalXmlBuilderError,
    build_official_operation_xml,
)


def test_build_nfe_status_xml_for_mg_homologation():
    xml = build_official_operation_xml(
        document_type="NF-e",
        operation="status",
        payload={"environment": "homologacao", "cuf": "31"},
    )

    assert "<consStatServ" in xml
    assert "<tpAmb>2</tpAmb>" in xml
    assert "<cUF>31</cUF>" in xml
    assert "<xServ>STATUS</xServ>" in xml


def test_build_nfce_query_xml():
    xml = build_official_operation_xml(
        document_type="NFC-e",
        operation="query",
        payload={"access_key": "3" * 44},
    )

    assert "<consSitNFe" in xml
    assert f"<chNFe>{'3' * 44}</chNFe>" in xml


def test_build_cte_inutilization_xml():
    xml = build_official_operation_xml(
        document_type="CT-e",
        operation="inutilize",
        payload={
            "cuf": "31",
            "year": "26",
            "issuer_cnpj": "12345678000190",
            "series": "1",
            "number_start": "10",
            "number_end": "12",
            "justification": "Falha operacional em homologacao",
        },
    )

    assert "<inutCTe" in xml
    assert "<mod>57</mod>" in xml
    assert "<nCTIni>10</nCTIni>" in xml


def test_build_nfe_cancel_event_xml():
    xml = build_official_operation_xml(
        document_type="NF-e",
        operation="cancel",
        payload={
            "cuf": "31",
            "issuer_cnpj": "12345678000190",
            "access_key": "3" * 44,
            "protocol": "123",
            "justification": "Cancelamento de teste em homologacao",
        },
    )

    assert "<envEvento" in xml
    assert "<tpEvento>110111</tpEvento>" in xml
    assert "<nProt>123</nProt>" in xml


def test_build_mdfe_close_event_xml():
    xml = build_official_operation_xml(
        document_type="MDF-e",
        operation="close",
        payload={
            "cuf": "31",
            "issuer_cnpj": "12345678000190",
            "access_key": "3" * 44,
            "municipality_code": "3106200",
            "close_date": "2026-07-27",
        },
    )

    assert "<envEventoMDFe" in xml
    assert "<tpEvento>110112</tpEvento>" in xml
    assert "<evEncMDFe>" in xml


def test_builder_rejects_missing_required_fields():
    with pytest.raises(FiscalXmlBuilderError):
        build_official_operation_xml(
            document_type="NF-e",
            operation="query",
            payload={},
        )

