from app.services.appsheet.fiscal_status import (
    coerce_status_fiscal_ag_re,
    is_armazem_tsgjml,
    legacy_status_fiscal_to_operacional,
    status_fiscal_for_cliente,
    tipo_estoque_label_from_status_fiscal,
)


def test_status_fiscal_ag_for_armazem_tsgjml():
    assert is_armazem_tsgjml("ARMAZÉM TSGJML")
    assert is_armazem_tsgjml("Armazem TSG JML")
    assert status_fiscal_for_cliente("ARMAZÉM TSGJML") == "AG"
    assert tipo_estoque_label_from_status_fiscal("AG") == "Remessa"


def test_status_fiscal_re_for_other_clients():
    assert not is_armazem_tsgjml("BBA CONTAGEM")
    assert status_fiscal_for_cliente("BBA CONTAGEM") == "RE"
    assert status_fiscal_for_cliente("MUBEA", cliente_codigo="999") == "RE"
    assert tipo_estoque_label_from_status_fiscal("RE") == "Faturado"


def test_status_fiscal_by_armazem_code():
    assert status_fiscal_for_cliente(
        "QUALQUER",
        cliente_codigo="1071465",
        armazem_codes={"1071465"},
    ) == "AG"


def test_coerce_status_fiscal_only_ag_re():
    assert coerce_status_fiscal_ag_re("AG") == "AG"
    assert coerce_status_fiscal_ag_re("RE") == "RE"
    assert coerce_status_fiscal_ag_re("Bloqueado", fallback="RE") == "RE"
    assert coerce_status_fiscal_ag_re("Liberado", fallback="Tipo NF AG") == "AG"
    assert coerce_status_fiscal_ag_re("Venda") == "RE"
    assert coerce_status_fiscal_ag_re("Remessa para Armazenagem") == "AG"


def test_legacy_bloqueado_liberado_map_to_operacional():
    assert legacy_status_fiscal_to_operacional("Bloqueado") == "NOK"
    assert legacy_status_fiscal_to_operacional("Liberado") == "OK"
    assert legacy_status_fiscal_to_operacional("RE") == ""
