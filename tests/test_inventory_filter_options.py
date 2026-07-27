from app.services.appsheet.terminal_service import TerminalService


class _FakeCache:
    def __init__(self, tables: dict[str, list[dict]]):
        self.tables = tables

    def has_table(self, table_name: str) -> bool:
        return table_name in self.tables

    def list_rows(self, table_name: str, *, limit=None):
        rows = list(self.tables.get(table_name, []))
        if limit is not None:
            return rows[:limit]
        return rows


def test_inventory_filter_options_from_stock_statuses():
    cache = _FakeCache(
        {
            "Clientes": [
                {"CLIENTE": "JAL", "CNPJ": "1"},
                {"CLIENTE": "BMB", "CNPJ": "2"},
                {"CLIENTE": "jal", "CNPJ": "3"},
            ],
            "Produtos": [
                {"Material": "151381", "Descrição": "Bobina A"},
                {"Material": "127326", "Descrição": "Chapa B"},
            ],
            "Lotes Operacionais": [
                {
                    "StatusOperacional": "OK",
                    "StatusFiscal": "AG",
                    "NomeCliente": "ARMAZEM TSGJML",
                },
                {
                    "StatusOperacional": "NOK",
                    "StatusFiscal": "RE",
                    "NomeCliente": "BBA CONTAGEM",
                },
                {
                    "StatusOperacional": "OK",
                    "StatusFiscal": "AG",
                    "NomeCliente": "ARMAZEM TSGJML",
                },
                {
                    "StatusOperacional": "Em transito",
                    "StatusFiscal": "RE",
                    "NomeCliente": "MUBEA",
                },
            ],
        }
    )
    service = TerminalService.__new__(TerminalService)
    service.cache = cache
    service.manifest = None
    service._advanced_filter_options_cache = {}
    service._inventory_filter_options_cache = None

    options = TerminalService.inventory_filter_options(service)
    assert options["status_fiscal"] == ["AG", "RE"]
    assert options["status_operacional"] == ["Em transito", "NOK", "OK"]
    assert options["clientes"] == ["BMB", "JAL"]
    assert options["materiais"] == ["127326", "151381"]
    assert options["descricoes"] == ["Bobina A", "Chapa B"]
