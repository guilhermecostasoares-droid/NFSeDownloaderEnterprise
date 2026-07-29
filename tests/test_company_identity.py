from app.core.company_identity import (
    cnpj_branch_order,
    cnpj_prefix_fallback,
    cnpj_root,
    documents_share_company_root,
    generate_branch_id,
    generate_company_id,
)


def test_generates_opaque_company_and_branch_ids():
    company_id = generate_company_id()
    branch_id = generate_branch_id()

    assert company_id.startswith("cmp_")
    assert branch_id.startswith("br_")
    assert company_id != generate_company_id()
    assert branch_id != generate_branch_id()


def test_cnpj_root_prefers_official_eight_digit_root():
    assert cnpj_root("12.345.678/0001-99") == "12345678"
    assert cnpj_branch_order("12.345.678/0002-70") == "0002"
    assert documents_share_company_root(
        "12.345.678/0001-99",
        "12.345.678/0002-70",
    )


def test_cnpj_prefix_fallback_supports_partial_documents():
    assert cnpj_root("12.345") == "12345"
    assert cnpj_prefix_fallback("12.345.999/0001-00") == "12345"
    assert documents_share_company_root("12.345", "12.345.999/0001-00")
