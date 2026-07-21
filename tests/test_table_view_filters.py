from app.services.appsheet.table_views import filter_columns_for


def test_filter_columns_prefer_mapped():
    columns = ["Status", "Modelo", "Cor", "Tipo", "Outro"]
    assert filter_columns_for("Agendamentos", columns) == [
        "Status",
        "Modelo",
        "Cor",
        "Tipo",
    ]


def test_filter_columns_auto_detect():
    columns = ["Nome", "Status", "Cliente", "Valor"]
    assert filter_columns_for("Tabela Desconhecida", columns) == [
        "Status",
        "Cliente",
    ]


def test_filter_columns_keyword_fallback():
    columns = ["Nome", "Situação atual", "Tipo carga"]
    result = filter_columns_for("Outra", columns)
    assert "Situação atual" in result
    assert "Tipo carga" in result
