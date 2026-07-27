"""Testes dos paineis de filtro avancado (Clientes, Motoristas, Transportes, Eventos)."""

from PySide6.QtWidgets import QApplication

from app.ui.components.view_filter_panels import (
    ChecklistFilterPanel,
    ClientesFilterPanel,
    EventosLoteFilterPanel,
    MotoristasFilterPanel,
    TransportadoresFilterPanel,
    TransportesFilterPanel,
    TransportesTerminalFilterPanel,
    VeiculosFilterPanel,
    create_filter_panel,
)


def _ensure_app():
    return QApplication.instance() or QApplication([])


def test_create_filter_panel_factory():
    _ensure_app()
    assert isinstance(create_filter_panel("Clientes"), ClientesFilterPanel)
    assert isinstance(create_filter_panel("Motoristas"), MotoristasFilterPanel)
    assert isinstance(
        create_filter_panel("Transportes Terminal"), TransportesTerminalFilterPanel
    )
    assert isinstance(create_filter_panel("Eventos do Lote"), EventosLoteFilterPanel)
    assert isinstance(create_filter_panel("Transportadores"), TransportadoresFilterPanel)
    assert isinstance(create_filter_panel("Transportes"), TransportesFilterPanel)
    assert isinstance(create_filter_panel("Veiculos"), VeiculosFilterPanel)
    assert isinstance(create_filter_panel("Checklist Normalizado"), ChecklistFilterPanel)
    assert isinstance(
        create_filter_panel("Checklist Entrada Operacional"), ChecklistFilterPanel
    )
    from app.ui.components.view_filter_panels import AmbShellFilterPanel

    assert isinstance(create_filter_panel("Homologacoes"), AmbShellFilterPanel)
    assert isinstance(create_filter_panel("Notas Fiscais Transporte"), AmbShellFilterPanel)
    assert isinstance(create_filter_panel("Produtos"), AmbShellFilterPanel)
    assert create_filter_panel("Outra Tabela") is None


def test_clientes_filter_panel():
    _ensure_app()
    panel = ClientesFilterPanel()
    panel.set_catalog_options(
        {
            "clientes": ["JAL", "BMB"],
            "cidades": ["Belo Horizonte", "Contagem"],
            "ufs": ["MG", "SP"],
        }
    )
    panel.cliente.setEditText("JAL")
    panel.uf.setEditText("MG")

    rows = [
        {"CLIENTE": "JAL", "CNPJ": "11", "Cidade": "Contagem", "UF": "MG", "CEP": "1"},
        {
            "CLIENTE": "BMB",
            "CNPJ": "22",
            "Cidade": "Belo Horizonte",
            "UF": "MG",
            "CEP": "2",
        },
        {"CLIENTE": "ACME", "CNPJ": "33", "Cidade": "São Paulo", "UF": "SP", "CEP": "3"},
    ]
    filtered = panel.apply_to_rows(rows)
    assert len(filtered) == 1
    assert filtered[0]["CLIENTE"] == "JAL"


def test_motoristas_filter_panel():
    _ensure_app()
    panel = MotoristasFilterPanel()
    panel.set_catalog_options(
        {
            "nomes": ["João", "Maria"],
            "empresas": ["Nephos", "Expedire"],
            "situacoes": ["Ativo", "Inativo"],
        }
    )
    panel.empresa.setEditText("Nephos")
    panel.situacao.setEditText("Ativo")

    rows = [
        {
            "Nome": "João",
            "CPF": "1",
            "Empresa": "Nephos",
            "Situação Motorista": "Ativo",
            "Vencimento CNH": "2027-01-01",
        },
        {
            "Nome": "Maria",
            "CPF": "2",
            "Empresa": "Expedire",
            "Situação Motorista": "Ativo",
            "Vencimento CNH": "2026-06-01",
        },
    ]
    filtered = panel.apply_to_rows(rows)
    assert len(filtered) == 1
    assert filtered[0]["Nome"] == "João"


def test_transportes_terminal_filter_panel():
    _ensure_app()
    panel = TransportesTerminalFilterPanel()
    panel.set_catalog_options(
        {
            "status": ["Programado", "Em pátio"],
            "operacoes": ["Entrada", "Saída"],
            "transportadoras": ["TransA"],
            "destinos": ["Cliente X"],
            "motoristas": ["João"],
        }
    )
    panel.status.set_selected_values(["Programado"])
    panel.transporte.setText("6102")

    rows = [
        {
            "Transporte": "6102599406",
            "Status Transporte": "Programado",
            "Operacoes": "Saída",
            "Transportadora": "TransA",
            "Destino": "Cliente X",
            "Motorista": "João",
            "Data Prevista": "2026-07-20",
        },
        {
            "Transporte": "9999",
            "Status Transporte": "Em pátio",
            "Operacoes": "Entrada",
            "Transportadora": "TransB",
            "Destino": "Cliente Y",
            "Motorista": "Maria",
            "Data Prevista": "2026-07-21",
        },
    ]
    filtered = panel.apply_to_rows(rows)
    assert len(filtered) == 1
    assert filtered[0]["Transporte"] == "6102599406"


def test_eventos_lote_filter_panel():
    _ensure_app()
    panel = EventosLoteFilterPanel()
    panel.set_catalog_options(
        {
            "tipos_evento": ["Entrada", "Saída"],
            "status": ["OK", "NOK"],
            "origens": ["SAP", "Manual"],
            "localizacoes": ["Pátio A"],
        }
    )
    panel.tipo_evento.setEditText("Entrada")
    panel.lote.setText("L1")

    rows = [
        {
            "Lote": "L123",
            "Tipo Evento": "Entrada",
            "Status": "OK",
            "Origem": "SAP",
            "Transporte": "T1",
            "Localizacao": "Pátio A",
            "Data Evento": "2026-07-10",
        },
        {
            "Lote": "L999",
            "Tipo Evento": "Saída",
            "Status": "OK",
            "Origem": "Manual",
            "Transporte": "T2",
            "Localizacao": "Pátio B",
            "Data Evento": "2026-07-11",
        },
    ]
    filtered = panel.apply_to_rows(rows)
    assert len(filtered) == 1
    assert filtered[0]["Lote"] == "L123"


def test_transportadores_filter_panel():
    _ensure_app()
    panel = TransportadoresFilterPanel()
    panel.set_catalog_options(
        {"nomes": ["TransA", "TransB"], "municipios": ["BH"], "ufs": ["MG", "SP"]}
    )
    panel.nome.setEditText("TransA")
    panel.uf.setEditText("MG")
    rows = [
        {"Nome": "TransA", "CNPJ26": "1", "Mun": "BH", "UF": "MG", "Email": "a@x.com"},
        {"Nome": "TransB", "CNPJ26": "2", "Mun": "SP", "UF": "SP", "Email": "b@x.com"},
    ]
    filtered = panel.apply_to_rows(rows)
    assert len(filtered) == 1
    assert filtered[0]["Nome"] == "TransA"


def test_transportes_filter_panel():
    _ensure_app()
    panel = TransportesFilterPanel()
    panel.set_catalog_options(
        {
            "tipos_operacao": ["Entrada", "Saída"],
            "status": ["Aberto", "Fechado"],
            "transportadoras": ["TransA", "TransB"],
            "destinos": ["Cliente X", "Cliente Y"],
            "motoristas": ["João", "Maria"],
        }
    )
    panel.tipo_operacao.set_selected_values(["Saída", "Entrada"])
    panel.status.set_selected_values(["Aberto"])
    panel.transporte.setText("6102")
    rows = [
        {
            "NumeroTransporte": "6102599",
            "TipoOperacao": "Saída",
            "Status": "Aberto",
            "Transportadora": "TransA",
            "Destino": "Cliente X",
            "MotoristaId": "João",
            "DataPrevista": "2026-07-20",
            "DataAgendamento": "2026-07-19",
        },
        {
            "NumeroTransporte": "9999",
            "TipoOperacao": "Entrada",
            "Status": "Fechado",
            "Transportadora": "TransB",
            "Destino": "Cliente Y",
            "MotoristaId": "Maria",
            "DataPrevista": "2026-07-21",
            "DataAgendamento": "2026-07-22",
        },
    ]
    filtered = panel.apply_to_rows(rows)
    assert len(filtered) == 1
    assert filtered[0]["NumeroTransporte"] == "6102599"

    panel.clear_filters()
    panel.status.set_selected_values(["Aberto", "Fechado"])
    filtered = panel.apply_to_rows(rows)
    assert len(filtered) == 2


def test_veiculos_and_checklist_filter_panels():
    _ensure_app()
    veiculos = VeiculosFilterPanel()
    veiculos.set_catalog_options(
        {
            "tipos": ["Cavalo", "Carreta"],
            "marcas": ["Volvo"],
            "status": ["Ativo"],
            "proprietarios": ["Nephos"],
            "carrocerias": ["Grade"],
        }
    )
    veiculos.placa.setText("ABC")
    veiculos.tipo.setEditText("Cavalo")
    vrows = [
        {
            "Placa": "ABC1D23",
            "TipoVeiculo": "Cavalo",
            "Marca": "Volvo",
            "Status": "Ativo",
            "ProprietarioNome": "Nephos",
            "TipoCarroceria": "Grade",
        },
        {
            "Placa": "XYZ9Z99",
            "TipoVeiculo": "Carreta",
            "Marca": "Randon",
            "Status": "Ativo",
            "ProprietarioNome": "Outro",
            "TipoCarroceria": "Baú",
        },
    ]
    assert len(veiculos.apply_to_rows(vrows)) == 1

    checklist = ChecklistFilterPanel()
    checklist.set_catalog_options(
        {
            "tipos": ["Entrada", "Saída"],
            "status": ["Concluído"],
            "resultados": ["OK", "NOK"],
            "responsaveis": ["Operador"],
        }
    )
    checklist.tipo.setEditText("Entrada")
    checklist.resultado.setEditText("OK")
    crows = [
        {
            "Transporte": "T1",
            "Tipo Checklist": "Entrada",
            "Status": "Concluído",
            "Resultado": "OK",
            "Responsavel": "Operador",
            "Data": "2026-07-10",
        },
        {
            "Transporte": "T2",
            "Tipo Checklist": "Saída",
            "Status": "Concluído",
            "Resultado": "NOK",
            "Responsavel": "Operador",
            "Data": "2026-07-11",
        },
    ]
    filtered = checklist.apply_to_rows(crows)
    assert len(filtered) == 1
    assert filtered[0]["Transporte"] == "T1"
