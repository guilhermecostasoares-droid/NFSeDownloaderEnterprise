import json
from pathlib import Path

from app.repositories.erp_foundation_repository import ErpFoundationRepository
from app.services.cte_emission_service import CteEmissionError, CteEmissionService
from tests.helpers import MemoryDatabase
from tests.test_transport_invoice_xml_service import KEY, XML


def _service(tmp_path):
    database = MemoryDatabase()
    repository = ErpFoundationRepository(database)
    service = CteEmissionService(repository, {"xml_folder": str(tmp_path)})
    return database, repository, service


def _write_xml(folder: Path, key: str, xml: str):
    path = folder / f"{key}.xml"
    path.write_text(xml, encoding="utf-8")
    return path


def _xml_variant(key: str, number: str, weight: str, volumes: str, total: str):
    return (
        XML.replace(KEY, key)
        .replace("<nNF>123</nNF>", f"<nNF>{number}</nNF>")
        .replace("<vNF>21</vNF>", f"<vNF>{total}</vNF>")
        .replace("<qVol>2</qVol>", f"<qVol>{volumes}</qVol>")
        .replace("<pesoB>10</pesoB>", f"<pesoB>{weight}</pesoB>")
    )


def _profile(service):
    return service.create_profile(
        {
            "name": "Padrao MG",
            "uf": "MG",
            "issuer_cnpj": "12345678000123",
            "issuer_state_registration": "123456789",
            "series": "1",
            "cfop": "5353",
            "cst": "00",
            "modal": "01",
            "service_type": "0",
            "cte_type": "0",
            "globalized": "1",
            "service_taker_role": "remetente",
            "origin_municipality_code": "3106200",
            "destination_municipality_code": "3136206",
            "active": 1,
        }
    )


def test_manual_cte_draft_uses_profile_defaults_and_taker_role(tmp_path):
    database, repository, service = _service(tmp_path)
    try:
        profile_id = _profile(service)
        document_id = service.create_manual_draft(
            {
                "profile_id": profile_id,
                "sender_document": "12.345.678/0001-23",
                "recipient_document": "00.987.654/0001-00",
                "freight_value": "1500,00",
                "cargo_value": "21000",
                "gross_weight": "10000",
                "volumes": "20",
            }
        )
        document = repository.find_by_id("erp_transport_fiscal_documents", document_id)
        payload = json.loads(document["payload_json"])

        assert document["document_type"] == "CT-e"
        assert document["source_type"] == "manual"
        assert payload["cfop"] == "5353"
        assert payload["globalized"] == "1"
        assert payload["service_taker_document"] == "12345678000123"
    finally:
        database.close()


def test_batch_cte_creates_one_document_per_invoice_and_allocates_by_invoice_weight(tmp_path):
    database, repository, service = _service(tmp_path)
    try:
        key2 = KEY[:25] + "000000456" + KEY[34:43] + "5"
        _write_xml(tmp_path, KEY, _xml_variant(KEY, "123", "10", "2", "21"))
        _write_xml(tmp_path, key2, _xml_variant(key2, "456", "30", "6", "63"))
        profile_id = _profile(service)

        result = service.create_batch_from_nfe_keys(
            [KEY, key2],
            {
                "profile_id": profile_id,
                "mode": "one_per_invoice",
                "allocation_method": "invoice_weight",
                "total_freight_value": "400",
                "transport_number": "TR-900",
                "vehicle_plate": "ABC1D23",
                "general_observations": "Observacao aplicada a todos os CT-es.",
            },
        )
        links = repository.list_records("erp_cte_linked_invoices")
        document = repository.find_by_id("erp_transport_fiscal_documents", result["created_documents"][0])
        payload = json.loads(document["payload_json"])

        assert result["invoice_count"] == 2
        assert len(result["created_documents"]) == 2
        assert sorted(link["allocated_freight"] for link in links) == [100.0, 300.0]
        assert {link["sender_document_source"] for link in links} == {"terminal_notas_fiscais"}
        assert {link["sender_document_id"] for link in links} == {KEY, key2}
        assert repository.list_records("erp_cte_batch_jobs")[0]["status"] == "Criado"
        assert payload["transport_number"] == "TR-900"
        assert payload["vehicle_plate"] == "ABC1D23"
        assert "Observacao aplicada" in document["notes"]
    finally:
        database.close()


def test_batch_preview_consults_nfe_xml_and_autofills_required_data(tmp_path):
    database, _repository, service = _service(tmp_path)
    try:
        _write_xml(tmp_path, KEY, _xml_variant(KEY, "123", "10", "2", "21"))
        profile_id = _profile(service)

        result = service.preview_batch_from_nfe_keys(
            KEY,
            {
                "profile_id": profile_id,
                "mode": "one_per_invoice",
                "allocation_method": "invoice_weight",
                "total_freight_value": "",
            },
        )

        assert result["invoice_count"] == 1
        assert result["total_freight_value"] == 1.0
        assert result["cargo_value"] == 21.0
        assert result["gross_weight"] == 10.0
        assert result["volumes"] == 2.0
        assert result["autofill"]["service_taker_document"] == "12345678000123"
        assert result["autofill"]["vehicle_plate"] == "ABC1D23"
        assert result["items"][0]["xml_status"] == "Importado"
        assert result["items"][0]["recipient_city"] == "Joao Monlevade"
    finally:
        database.close()


def test_suggest_cte_profile_from_installed_certificate(tmp_path):
    database, repository, service = _service(tmp_path)
    try:
        certificate_id = repository.create(
            "erp_fiscal_certificates",
            {
                "label": "A1 Transportadora",
                "certificate_path": str(tmp_path / "cert.pfx"),
                "password_env": "EXPEDIRE_TEST_CERT_PASSWORD",
                "subject": "CN=TRANSPORTADORA TESTE:12345678000190",
                "issuer": "CN=AC TESTE",
                "serial_number": "123",
                "holder_document": "12.345.678/0001-90",
                "valid_from": "2026-01-01T00:00:00+00:00",
                "valid_until": "2027-01-01T00:00:00+00:00",
                "environment": "homologacao",
                "active": 1,
            },
        )

        suggestion = service.suggest_profile_from_certificate(certificate_id)

        assert suggestion["name"] == "CT-e - A1 Transportadora"
        assert suggestion["issuer_cnpj"] == "12345678000190"
        assert suggestion["environment"] == "homologacao"
        assert suggestion["uf"] == "MG"
        assert suggestion["series"] == "1"
        assert suggestion["modal"] == "01"
        assert suggestion["service_taker_role"] == "remetente"
        payload = json.loads(suggestion["default_payload_json"])
        assert payload["certificate_id"] == certificate_id
    finally:
        database.close()


def test_import_sender_invoice_by_key_adds_linked_invoice_from_xml(tmp_path):
    database, repository, service = _service(tmp_path)
    try:
        _write_xml(tmp_path, KEY, _xml_variant(KEY, "123", "10", "2", "21"))

        result = service.import_sender_invoice_by_nfe_key(KEY)
        rows = repository.list_records("erp_cte_linked_invoices")
        payload = json.loads(rows[0]["payload_json"])

        assert result["created"] is True
        assert result["id"] == rows[0]["id"]
        assert rows[0]["cte_document_id"] is None
        assert rows[0]["access_key"] == KEY
        assert rows[0]["invoice_number"] == "123"
        assert rows[0]["issuer_name"] == "EMITENTE SA"
        assert rows[0]["recipient_name"] == "DESTINATARIO SA"
        assert rows[0]["total_amount"] == 21.0
        assert rows[0]["gross_weight"] == 10.0
        assert rows[0]["volumes"] == 2.0
        assert rows[0]["allocated_freight"] == 1.0
        assert rows[0]["fiscal_rule_result"] == "imported_waiting_cte_link"
        assert payload["xml_status"] == "Importado"
        assert payload["issuer_municipality_code"] == "3106200"
    finally:
        database.close()


def test_import_sender_invoice_by_key_updates_existing_row(tmp_path):
    database, repository, service = _service(tmp_path)
    try:
        _write_xml(tmp_path, KEY, _xml_variant(KEY, "123", "10", "2", "21"))

        first = service.import_sender_invoice_by_nfe_key(KEY)
        second = service.import_sender_invoice_by_nfe_key(KEY)
        rows = repository.list_records("erp_cte_linked_invoices")

        assert first["created"] is True
        assert second["created"] is False
        assert len(rows) == 1
    finally:
        database.close()


def test_batch_create_keeps_cte_as_pending_draft_until_authorization_return(tmp_path):
    database, repository, service = _service(tmp_path)
    try:
        _write_xml(tmp_path, KEY, _xml_variant(KEY, "123", "10", "2", "21"))
        profile_id = _profile(service)

        result = service.create_batch_from_nfe_keys(
            KEY,
            {
                "profile_id": profile_id,
                "mode": "one_per_invoice",
                "allocation_method": "invoice_weight",
                "total_freight_value": "100",
            },
        )
        document = repository.find_by_id("erp_transport_fiscal_documents", result["created_documents"][0])

        assert document["status"] == "Rascunho"
        assert document["validation_status"] == "Pendente"
        assert document["protocol"] == ""
        assert document["access_key"] == ""
    finally:
        database.close()


def test_batch_cte_blocks_same_invoice_reuse_in_same_branch_by_default(tmp_path):
    database, repository, service = _service(tmp_path)
    try:
        _write_xml(tmp_path, KEY, _xml_variant(KEY, "123", "10", "2", "21"))
        profile_id = _profile(service)

        service.create_batch_from_nfe_keys(
            [KEY],
            {
                "profile_id": profile_id,
                "mode": "one_per_invoice",
                "allocation_method": "invoice_weight",
                "total_freight_value": "100",
            },
        )

        try:
            service.create_batch_from_nfe_keys(
                [KEY],
                {
                    "profile_id": profile_id,
                    "mode": "one_per_invoice",
                    "allocation_method": "invoice_weight",
                    "total_freight_value": "100",
                },
            )
        except CteEmissionError as error:
            assert "ja esta vinculada a outro CT-e nesta filial" in str(error)
        else:
            raise AssertionError("Esperava bloqueio fiscal para reuso da NF-e na mesma filial.")
        assert len(repository.list_records("erp_transport_fiscal_documents")) == 1
        assert repository.list_records("erp_cte_batch_jobs")[0]["status"] == "Erro"
    finally:
        database.close()


def test_batch_cte_allows_same_invoice_reuse_when_profile_rule_allows(tmp_path):
    database, repository, service = _service(tmp_path)
    try:
        _write_xml(tmp_path, KEY, _xml_variant(KEY, "123", "10", "2", "21"))
        profile_id = service.create_profile(
            {
                "name": "Padrao MG flexivel",
                "uf": "MG",
                "issuer_cnpj": "12345678000123",
                "issuer_state_registration": "123456789",
                "series": "1",
                "cfop": "5353",
                "cst": "00",
                "modal": "01",
                "service_type": "0",
                "cte_type": "0",
                "globalized": "1",
                "service_taker_role": "remetente",
                "origin_municipality_code": "3106200",
                "destination_municipality_code": "3136206",
                "invoice_reuse_policy": "allow_same_branch",
                "active": 1,
            }
        )

        for amount in ("100", "150"):
            service.create_batch_from_nfe_keys(
                [KEY],
                {
                    "profile_id": profile_id,
                    "mode": "one_per_invoice",
                    "allocation_method": "invoice_weight",
                    "total_freight_value": amount,
                },
            )
        links = repository.list_records("erp_cte_linked_invoices")

        assert len(links) == 2
        assert {link["fiscal_rule_result"] for link in links} == {"allowed_by_policy"}
    finally:
        database.close()


def test_batch_cte_equal_invoice_weights_split_freight_equally(tmp_path):
    database, repository, service = _service(tmp_path)
    try:
        key2 = KEY[:25] + "000000457" + KEY[34:43] + "6"
        key3 = KEY[:25] + "000000458" + KEY[34:43] + "7"
        _write_xml(tmp_path, KEY, _xml_variant(KEY, "123", "10000", "2", "10000"))
        _write_xml(tmp_path, key2, _xml_variant(key2, "457", "10000", "2", "10000"))
        _write_xml(tmp_path, key3, _xml_variant(key3, "458", "10000", "2", "10000"))
        profile_id = _profile(service)

        result = service.create_batch_from_nfe_keys(
            [KEY, key2, key3],
            {
                "profile_id": profile_id,
                "mode": "one_per_invoice",
                "allocation_method": "invoice_weight",
                "total_freight_value": "900",
            },
        )
        links = repository.list_records("erp_cte_linked_invoices")

        assert len(result["created_documents"]) == 3
        assert sorted(link["allocated_freight"] for link in links) == [300.0, 300.0, 300.0]
    finally:
        database.close()


def test_batch_cte_uses_user_edited_freight_values(tmp_path):
    database, repository, service = _service(tmp_path)
    try:
        key2 = KEY[:25] + "000000459" + KEY[34:43] + "8"
        _write_xml(tmp_path, KEY, _xml_variant(KEY, "123", "10", "2", "20"))
        _write_xml(tmp_path, key2, _xml_variant(key2, "459", "30", "6", "60"))
        profile_id = _profile(service)

        result = service.create_batch_from_nfe_keys(
            [KEY, key2],
            {
                "profile_id": profile_id,
                "mode": "one_per_invoice",
                "allocation_method": "invoice_weight",
                "total_freight_value": "400",
                "freight_values_text": f"{KEY}|123|10|2|200\n{key2}|459|30|6|250",
            },
        )
        links = repository.list_records("erp_cte_linked_invoices")
        batch = repository.list_records("erp_cte_batch_jobs")[0]

        assert len(result["created_documents"]) == 2
        assert sorted(link["allocated_freight"] for link in links) == [200.0, 250.0]
        assert batch["total_freight_value"] == 450.0
    finally:
        database.close()


def test_batch_cte_can_group_all_invoices_in_single_document_by_volume(tmp_path):
    database, repository, service = _service(tmp_path)
    try:
        key2 = KEY[:25] + "000000789" + KEY[34:43] + "8"
        _write_xml(tmp_path, KEY, _xml_variant(KEY, "123", "10", "2", "20"))
        _write_xml(tmp_path, key2, _xml_variant(key2, "789", "10", "6", "60"))
        profile_id = _profile(service)

        result = service.create_batch_from_nfe_keys(
            f"{KEY}\n{key2}",
            {
                "profile_id": profile_id,
                "mode": "single_cte",
                "allocation_method": "volume",
                "total_freight_value": "800",
            },
        )
        document = repository.find_by_id("erp_transport_fiscal_documents", result["created_documents"][0])
        payload = json.loads(document["payload_json"])
        links = repository.list_records("erp_cte_linked_invoices")

        assert len(result["created_documents"]) == 1
        assert document["source_type"] == "cte_batch"
        assert payload["cargo_value"] == 80.0
        assert len(payload["linked_documents"]) == 2
        assert sorted(link["allocated_freight"] for link in links) == [200.0, 600.0]
    finally:
        database.close()
