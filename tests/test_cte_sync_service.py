import json
from pathlib import Path

import pytest
from app.repositories.erp_foundation_repository import ErpFoundationRepository
from app.services.cte_sync_service import CteSyncError, CteSyncService
from tests.helpers import MemoryDatabase

KEY = "31260712345678000123570010000001231000001234"
CTE_XML = f"""<?xml version="1.0" encoding="UTF-8"?>
<cteProc xmlns="http://www.portalfiscal.inf.br/cte">
  <CTe><infCte Id="CTe{KEY}">
    <ide><cUF>31</cUF><mod>57</mod><serie>1</serie><nCT>123</nCT><dhEmi>2026-07-17T10:00:00-03:00</dhEmi></ide>
    <emit><CNPJ>12345678000123</CNPJ><xNome>TRANSPORTADORA SA</xNome></emit>
    <vPrest><vTPrest>1500.00</vTPrest></vPrest>
  </infCte></CTe>
  <protCTe><infProt><chCTe>{KEY}</chCTe><cStat>100</cStat><xMotivo>Autorizado</xMotivo><nProt>131000000000001</nProt></infProt></protCTe>
</cteProc>"""


def _service():
    database = MemoryDatabase()
    repository = ErpFoundationRepository(database)
    service = CteSyncService(repository, {})
    return database, repository, service


def test_sync_issued_ctes_imports_xml_and_updates_state(tmp_path):
    database, repository, service = _service()
    try:
        xml_path = Path(tmp_path) / f"{KEY}.xml"
        xml_path.write_text(CTE_XML, encoding="utf-8")

        result = service.sync_issued_ctes(
            {
                "issuer_cnpj": "12.345.678/0001-23",
                "environment": "homologacao",
                "series": "1",
                "date_from": "2026-07-01",
                "date_to": "2026-07-31",
                "xml_folder": str(tmp_path),
            }
        )
        documents = repository.list_records("erp_transport_fiscal_documents")
        states = repository.list_records("erp_cte_sync_states")
        payload = json.loads(documents[0]["payload_json"])

        assert result["imported_count"] == 1
        assert documents[0]["document_number"] == "123"
        assert documents[0]["access_key"] == KEY
        assert documents[0]["protocol"] == "131000000000001"
        assert payload["issuer_name"] == "TRANSPORTADORA SA"
        assert states[0]["status"] == "Concluido"
    finally:
        database.close()


def test_sync_issued_ctes_is_idempotent_by_access_key(tmp_path):
    database, repository, service = _service()
    try:
        xml_path = Path(tmp_path) / f"{KEY}.xml"
        xml_path.write_text(CTE_XML, encoding="utf-8")
        options = {
            "issuer_cnpj": "12345678000123",
            "environment": "homologacao",
            "series": "1",
            "xml_folder": str(tmp_path),
        }

        service.sync_issued_ctes(options)
        service.sync_issued_ctes(options)
        documents = repository.list_records("erp_transport_fiscal_documents")

        assert len(documents) == 1
        assert documents[0]["access_key"] == KEY
    finally:
        database.close()


def test_sync_issued_ctes_limits_xml_folder_scan(tmp_path):
    database, _repository, service = _service()
    try:
        (Path(tmp_path) / "a.xml").write_text(CTE_XML, encoding="utf-8")
        (Path(tmp_path) / "b.xml").write_text(CTE_XML, encoding="utf-8")

        with pytest.raises(CteSyncError, match="excede o limite"):
            service.sync_issued_ctes(
                {
                    "issuer_cnpj": "12345678000123",
                    "environment": "homologacao",
                    "series": "1",
                    "xml_folder": str(tmp_path),
                    "xml_scan_limit": "1",
                }
            )
    finally:
        database.close()
