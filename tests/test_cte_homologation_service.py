from __future__ import annotations

import json

from app.repositories.erp_foundation_repository import ErpFoundationRepository
from app.services.cte_emission_service import CteEmissionService
from app.services.cte_homologation_service import CteHomologationError, CteHomologationService
from app.services.fiscal_emission_service import FiscalEmissionService
from tests.helpers import MemoryDatabase


def _services(tmp_path):
    database = MemoryDatabase()
    repository = ErpFoundationRepository(database)
    cte = CteEmissionService(repository)
    fiscal = FiscalEmissionService(repository, output_root=tmp_path)
    homologation = CteHomologationService(repository, fiscal)
    return database, repository, cte, homologation


def _profile(cte: CteEmissionService) -> int:
    return cte.create_profile(
        {
            "name": "Perfil homologacao BA",
            "uf": "BA",
            "issuer_cnpj": "12345678000190",
            "issuer_state_registration": "123456789",
            "series": "7",
            "cfop": "5353",
            "cst": "00",
            "modal": "01",
            "service_type": "0",
            "cte_type": "0",
            "origin_municipality_code": "2927408",
            "destination_municipality_code": "3550308",
            "service_taker_role": "remetente",
            "active": 1,
        }
    )


def _document(cte: CteEmissionService, profile_id: int) -> int:
    return cte.create_manual_draft(
        {
            "profile_id": profile_id,
            "sender_document": "12.345.678/0001-90",
            "recipient_document": "98.765.432/0001-10",
            "freight_value": "1250,55",
            "cargo_value": "8000",
            "gross_weight": "10000",
            "volumes": "12",
        }
    )


def test_validate_profile_reports_missing_cte_homologation_fields(tmp_path):
    database, repository, _cte, homologation = _services(tmp_path)
    try:
        profile_id = repository.create(
            "erp_cte_profiles",
            {
                "name": "Incompleto",
                "profile_scope": "branch",
                "user_id": "",
                "invoice_reuse_policy": "block_same_branch",
                "environment": "homologacao",
                "uf": "",
                "issuer_cnpj": "123",
                "issuer_state_registration": "",
                "series": "",
                "cfop": "",
                "cst": "",
                "modal": "",
                "service_type": "",
                "cte_type": "",
                "globalized": "0",
                "origin_municipality_code": "",
                "destination_municipality_code": "",
                "service_taker_id": None,
                "service_taker_role": "remetente",
                "freight_components_json": "",
                "default_payload_json": "",
                "active": 1,
            },
        )

        result = homologation.validate_profile(profile_id)

        assert result["valid"] is False
        assert any("issuer_cnpj" in error for error in result["errors"])
        assert any("origin_municipality_code" in error for error in result["errors"])
    finally:
        database.close()


def test_prepare_homologation_assigns_branch_series_number_and_xml(tmp_path):
    database, repository, cte, homologation = _services(tmp_path)
    try:
        profile_id = _profile(cte)
        document_id = _document(cte, profile_id)

        result = homologation.prepare_homologation_document(document_id, profile_id=profile_id)
        document = repository.find_by_id("erp_transport_fiscal_documents", document_id)
        series = repository.list_records("erp_fiscal_series")[0]
        attempts = repository.list_records("erp_fiscal_emission_attempts")

        assert result["status"] == "Preparado"
        assert result["document_number"] == "1"
        assert document["document_number"] == "1"
        assert document["series"] == "7"
        assert document["status"] == "Preparado"
        assert document["validation_status"] == "Validado"
        assert document["xml_path"]
        assert series["next_number"] == 2
        assert attempts[0]["status"] == "Preparado"
        assert (tmp_path / "CT-e" / "1_request.xml").is_file()
    finally:
        database.close()


def test_prepare_homologation_does_not_consume_number_twice(tmp_path):
    database, repository, cte, homologation = _services(tmp_path)
    try:
        profile_id = _profile(cte)
        document_id = _document(cte, profile_id)

        homologation.prepare_homologation_document(document_id, profile_id=profile_id)
        homologation.prepare_homologation_document(document_id, profile_id=profile_id)
        document = repository.find_by_id("erp_transport_fiscal_documents", document_id)
        series = repository.list_records("erp_fiscal_series")[0]

        assert document["document_number"] == "1"
        assert series["next_number"] == 2
    finally:
        database.close()


def test_register_authorized_homologation_response_updates_protocol_and_attempt(tmp_path):
    database, repository, cte, homologation = _services(tmp_path)
    try:
        profile_id = _profile(cte)
        document_id = _document(cte, profile_id)
        homologation.prepare_homologation_document(document_id, profile_id=profile_id)

        result = homologation.register_homologation_response(
            document_id,
            {"cstat": "100", "reason": "Autorizado", "protocol": "135790", "access_key": "351"},
        )
        document = repository.find_by_id("erp_transport_fiscal_documents", document_id)

        assert result["accepted"] is True
        assert document["status"] == "Emitido"
        assert document["validation_status"] == "Autorizado"
        assert document["protocol"] == "135790"
        assert document["access_key"] == "351"
    finally:
        database.close()


def test_reprocess_rejected_cte_clears_rejection_and_prepares_again(tmp_path):
    database, repository, cte, homologation = _services(tmp_path)
    try:
        profile_id = _profile(cte)
        document_id = _document(cte, profile_id)
        homologation.prepare_homologation_document(document_id, profile_id=profile_id)
        homologation.register_homologation_response(
            document_id,
            {"cstat": "539", "reason": "Duplicidade de CT-e em homologacao"},
        )

        result = homologation.reprocess_rejected_document(document_id, profile_id=profile_id)
        document = repository.find_by_id("erp_transport_fiscal_documents", document_id)
        payload = json.loads(document["payload_json"])

        assert result["status"] == "Preparado"
        assert document["status"] == "Preparado"
        assert document["rejection_code"] == ""
        assert document["rejection_message"] == ""
        assert payload["service_taker_document"] == "12345678000190"
    finally:
        database.close()


def test_reprocess_non_rejected_cte_is_blocked(tmp_path):
    database, _repository, cte, homologation = _services(tmp_path)
    try:
        profile_id = _profile(cte)
        document_id = _document(cte, profile_id)

        try:
            homologation.reprocess_rejected_document(document_id, profile_id=profile_id)
        except CteHomologationError as error:
            assert "rejeitado" in str(error)
        else:
            raise AssertionError("Expected CteHomologationError")
    finally:
        database.close()
