"""Predicados de consulta server-side para tabelas grandes."""

from datetime import date

from app.services.appsheet.server_query_filters import (
    has_active_query_filters,
    is_server_side_filter_table,
    normalize_query_limit,
    panel_filters_to_column_predicates,
    query_source_table,
)


def test_server_side_tables_and_sources():
    assert is_server_side_filter_table("Estoque Atual")
    assert is_server_side_filter_table("Lotes Operacionais")
    assert query_source_table("Estoque Atual") == "Lotes Operacionais"
    assert query_source_table("Transportes Terminal") == "Transportes"
    assert query_source_table("Eventos do Lote") == "Eventos do Lote"


def test_normalize_query_limit_caps():
    assert normalize_query_limit(None) == 500
    assert normalize_query_limit(50) == 50
    assert normalize_query_limit(99999) == 50000


def test_normalize_query_limit_pages_estoque_and_lotes():
    # Estoque/Lotes tambem paginam em 500; Carregar mais avanca o offset.
    assert normalize_query_limit(None, table_name="Estoque Atual") == 500
    assert normalize_query_limit(None, table_name="Lotes Operacionais") == 500
    assert normalize_query_limit(500, table_name="Estoque Atual") == 500
    assert normalize_query_limit(999999, table_name="Estoque Atual") == 50000
    assert normalize_query_limit(None, table_name="Eventos do Lote") == 500


def test_normalize_query_offset():
    from app.services.appsheet.server_query_filters import normalize_query_offset

    assert normalize_query_offset(None) == 0
    assert normalize_query_offset(-10) == 0
    assert normalize_query_offset(500) == 500
    assert normalize_query_offset("12") == 12


def test_estoque_panel_predicates():
    preds = panel_filters_to_column_predicates(
        "Estoque Atual",
        {
            "status_fiscal": "RE",
            "cliente": "Arcelor",
            "material": "123",
            "recebimento_de": date(2026, 1, 1),
            "recebimento_ate": date(2026, 7, 31),
        },
    )
    ops = {p["op"] for p in preds}
    assert "eq" in ops
    assert "contains" in ops
    assert "date_range" in ops
    fiscal = next(p for p in preds if "StatusFiscal" in p["columns"])
    assert fiscal["value"] == "RE"


def test_estoque_panel_predicates_multi_select():
    preds = panel_filters_to_column_predicates(
        "Estoque Atual",
        {
            "status_fiscal": ["AG", "RE"],
            "status_operacional": ["OK"],
            "cliente": ["Arcelor", "JAL"],
        },
    )
    fiscal = next(p for p in preds if "StatusFiscal" in p["columns"])
    assert fiscal["op"] == "in"
    assert fiscal["values"] == ["AG", "RE"]
    # Um unico valor selecionado continua no formato escalar (eq/contains).
    operacional = next(p for p in preds if "StatusOperacional" in p["columns"])
    assert operacional["op"] == "eq"
    assert operacional["value"] == "OK"
    cliente = next(p for p in preds if "NomeCliente" in p["columns"])
    assert cliente["op"] == "in"
    assert cliente["values"] == ["Arcelor", "JAL"]


def test_has_active_query_filters():
    assert not has_active_query_filters({})
    assert not has_active_query_filters({"status": "", "cliente": None})
    assert has_active_query_filters({"status": "Aberto"})


def test_transportes_panel_predicates_multi_and_dates():
    preds = panel_filters_to_column_predicates(
        "Transportes",
        {
            "status": ["Aberto", "Em andamento"],
            "tipo_operacao": ["Saída"],
            "transportadora": ["TransA"],
            "data_de": date(2026, 7, 1),
            "data_ate": date(2026, 7, 31),
            "agendamento_de": date(2026, 7, 10),
            "agendamento_ate": date(2026, 7, 20),
        },
    )
    ops = {p["op"] for p in preds}
    assert "in" in ops
    assert "date_range" in ops
    status = next(p for p in preds if "Status" in p["columns"])
    assert status["values"] == ["Aberto", "Em andamento"]
    date_cols = [tuple(p["columns"]) for p in preds if p["op"] == "date_range"]
    assert any("DataPrevista" in cols for cols in date_cols)
    assert any("DataAgendamento" in cols for cols in date_cols)
