"""Testes das opcoes de catalogo dos filtros avancados."""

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


def test_clientes_filter_options():
    cache = _FakeCache(
        {
            "Clientes": [
                {"CLIENTE": "JAL", "Cidade": "Contagem", "UF": "MG"},
                {"CLIENTE": "BMB", "Cidade": "BH", "UF": "MG"},
                {"CLIENTE": "jal", "Cidade": "SP", "UF": "SP"},
            ]
        }
    )
    service = TerminalService.__new__(TerminalService)
    service.cache = cache
    service.manifest = None
    service._advanced_filter_options_cache = {}
    service._inventory_filter_options_cache = None

    options = TerminalService.advanced_filter_options(service, "Clientes")
    assert options["clientes"] == ["BMB", "JAL"]
    assert options["cidades"] == ["BH", "Contagem", "SP"]
    assert options["ufs"] == ["MG", "SP"]


def test_motoristas_filter_options():
    cache = _FakeCache(
        {
            "Motoristas": [
                {"Nome": "João", "Empresa": "Nephos", "Situação Motorista": "Ativo"},
                {"Nome": "Maria", "Empresa": "Expedire", "Situação Motorista": "Inativo"},
            ]
        }
    )
    service = TerminalService.__new__(TerminalService)
    service.cache = cache
    service.manifest = None
    service._advanced_filter_options_cache = {}
    service._inventory_filter_options_cache = None

    options = TerminalService.advanced_filter_options(service, "Motoristas")
    assert options["nomes"] == ["João", "Maria"]
    assert options["empresas"] == ["Expedire", "Nephos"]
    assert options["situacoes"] == ["Ativo", "Inativo"]


def test_inventory_filter_options_still_works_via_advanced():
    cache = _FakeCache(
        {
            "Clientes": [{"CLIENTE": "JAL"}],
            "Produtos": [{"Material": "151381", "Descrição": "Bobina A"}],
            "Lotes Operacionais": [
                {
                    "StatusOperacional": "OK",
                    "StatusFiscal": "AG",
                    "NomeCliente": "ARMAZEM TSGJML",
                },
                {
                    "StatusOperacional": "Em transito",
                    "StatusFiscal": "RE",
                    "NomeCliente": "BBA CONTAGEM",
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
    assert options["status_operacional"] == ["Em transito", "OK"]
    assert options["clientes"] == ["JAL"]
    assert options["materiais"] == ["151381"]


def test_new_tables_filter_options():
    cache = _FakeCache(
        {
            "Transportadores": [
                {"Nome": "TransA", "Mun": "BH", "UF": "MG"},
                {"Nome": "TransB", "Mun": "SP", "UF": "SP"},
            ],
            "Transportes": [
                {
                    "TipoOperacao": "Saída",
                    "Status": "Aberto",
                    "Transportadora": "TransA",
                    "Destino": "Cliente X",
                    "MotoristaId": "João",
                }
            ],
            "Veiculos": [
                {
                    "TipoVeiculo": "Cavalo",
                    "Marca": "Volvo",
                    "Status": "Ativo",
                    "ProprietarioNome": "Nephos",
                    "TipoCarroceria": "Grade",
                }
            ],
            "Checklist Normalizado": [
                {
                    "Tipo Checklist": "Entrada",
                    "Status": "Concluído",
                    "Resultado": "OK",
                    "Responsavel": "Operador",
                }
            ],
        }
    )
    service = TerminalService.__new__(TerminalService)
    service.cache = cache
    service.manifest = None
    service._advanced_filter_options_cache = {}
    service._inventory_filter_options_cache = None

    transportadores = TerminalService.advanced_filter_options(service, "Transportadores")
    assert transportadores["nomes"] == ["TransA", "TransB"]
    assert transportadores["ufs"] == ["MG", "SP"]

    transportes = TerminalService.advanced_filter_options(service, "Transportes")
    assert transportes["tipos_operacao"] == ["Saída"]
    assert transportes["transportadoras"] == ["TransA"]

    veiculos = TerminalService.advanced_filter_options(service, "Veiculos")
    assert veiculos["tipos"] == ["Cavalo"]
    assert veiculos["marcas"] == ["Volvo"]

    checklist = TerminalService.advanced_filter_options(
        service, "Checklist Normalizado"
    )
    assert checklist["tipos"] == ["Entrada"]
    assert checklist["resultados"] == ["OK"]


def test_generic_filter_options_for_equipment_tables():
    cache = _FakeCache(
        {
            "Homologacoes": [
                {
                    "EstadoDecisao": "Aprovado",
                    "Prioridade": "ALTA",
                    "Responsavel": "GA AM",
                },
                {
                    "EstadoDecisao": "Pendente",
                    "Criticidade": "MEDIA",
                    "Operador": "Joao",
                },
            ]
        }
    )
    service = TerminalService.__new__(TerminalService)
    service.cache = cache
    service.manifest = None
    service._advanced_filter_options_cache = {}
    service._inventory_filter_options_cache = None

    options = TerminalService.advanced_filter_options(service, "Homologacoes")
    assert options["status"] == ["Aprovado", "Pendente"]
    assert "ALTA" in options["prioridades"]
    assert "GA AM" in options["responsaveis"]
    assert "Joao" in options["responsaveis"]
