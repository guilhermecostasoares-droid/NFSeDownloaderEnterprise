from app.services.appsheet.estoque_atual import build_estoque_atual_rows


def test_estoque_atual_uses_only_lotes_operacionais():
    rows = build_estoque_atual_rows(
        lambda table: {
            "Lotes Operacionais": [
                {
                    "Lote": "L001",
                    "NFAtual": "2060748",
                    "Material": "MAT-1",
                    "DescricaoMaterial": "Bobina",
                    "NomeCliente": "BBA",
                    "PesoAtual": "10",
                    "PesoRecebido": "10",
                    "StatusOperacional": "OK",
                    "StatusFiscal": "RE",
                    "LocalizacaoAtual": "Patio",
                }
            ],
            "Base de Lotes": [
                {"Lote": "SHOULD-NOT-APPEAR", "Quantidade": "99"},
            ],
        }.get(table, [])
    )

    assert len(rows) == 1
    assert rows[0]["Lote"] == "L001"
    assert rows[0]["NF"] == "2060748"
    assert rows[0]["Peso Atual"] == "10"


def test_estoque_atual_empty_without_operacionais():
    rows = build_estoque_atual_rows(
        lambda table: {
            "Base de Lotes": [{"Lote": "L001", "Quantidade": "10"}],
        }.get(table, [])
    )
    assert rows == []
