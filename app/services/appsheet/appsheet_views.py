"""Catalogo de views operacionais do Expedire."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.services.appsheet.amb_workspace import (
    AMB_SHELL_SPECS,
    MATERIAIS_EM_TRANSITO_TABLE,
)
from app.services.appsheet.checklists_operacionais import OPERATIONAL_CHECKLIST_SPECS
from app.services.appsheet.data_policy import (
    is_active_terminal_table,
    is_eliminated_terminal_table,
)
from app.services.appsheet.equipamentos_indicadores import (
    ALERTAS_PREVENTIVA_TABLE,
    EQUIPAMENTOS_INDICADORES_TABLE,
    PECAS_CRITICAS_ALERTAS_TABLE,
)
from app.services.appsheet.inventario_rotativo import INVENTARIO_ROTATIVO_TABLE
from app.services.appsheet.reconciliacao_sap import (
    RECONCILIACAO_SAP_TABLE,
    SAP_FIORI_OPERACOES_TABLE,
)

ViewKind = Literal[
    "home",
    "calendar",
    "grouped_list",
    "table",
    "gallery",
    "placeholder",
]


@dataclass(slots=True, frozen=True)
class AppSheetView:
    id: str
    label: str
    icon: str
    kind: ViewKind
    table: str | None = None
    group_column: str | None = None
    display_columns: tuple[str, ...] = ()
    title_column: str | None = None
    sync_tables: tuple[str, ...] = ()
    gallery_targets: tuple[tuple[str, str, str], ...] = ()
    # (label, table_name, icon_hint)


APPSHEET_VIEWS: tuple[AppSheetView, ...] = (
    AppSheetView(
        id="home",
        label="Home",
        icon="HOME",
        kind="home",
        sync_tables=("Transportes", "Motoristas"),
    ),
    AppSheetView(
        id="programacoes",
        label="Programações",
        icon="📅",
        kind="calendar",
        table="Programações",
        title_column="Nome Cliente",
        display_columns=(
            "Cliente",
            "Data de Carregamento",
            "Status Execução",
            "Quantidade Total",
            "Total Separado",
            "Total Expedido",
        ),
        sync_tables=("Programações", "Prioridades Materiais", "Produtos", "Estoque Atual"),
    ),
    AppSheetView(
        id="transportes_unificados",
        label="Transportes",
        icon="TR",
        kind="table",
        table="Transportes",
        display_columns=(
            "TipoOperacao", "NumeroTransporte", "Status", "DataPrevista",
            "DataAgendamento", "Transportadora", "MotoristaId", "MotoristaAtualId",
            "VeiculoCavaloAtualId", "VeiculoCarreta1AtualId", "Destino",
            "Cor Etiqueta Marcação", "PesoPrevisto", "Volumes",
        ),
        sync_tables=(
            "Transportes", "Notas Fiscais Transporte", "Lotes Operacionais",
            "Transportes do Lote",
            "Fotos Transporte", "Clientes", "Transportadores", "Users",
            "Operadores Ativos",
        ),
    ),
    AppSheetView(
        id="veiculos_unificados",
        label="Veiculos",
        icon="VEI",
        kind="table",
        table="Veiculos",
        display_columns=(
            "TipoVeiculo", "Placa", "Renavam", "Chassi", "Marca", "Modelo",
            "TaraKg", "PBTKg", "TipoCarroceria", "ProprietarioNome",
            "DUTNumero", "DUTDataEmissao", "Status",
        ),
        sync_tables=("Veiculos",),
    ),
    AppSheetView(
        id="notas_fiscais_transporte",
        label="Notas Fiscais",
        icon="NFE",
        kind="table",
        table="Notas Fiscais Transporte",
        display_columns=(
            "Numero", "Serie", "ChaveAcesso", "TransporteId", "DataEmissao",
            "EmitenteNome", "DestinatarioNome", "ValorTotal", "PesoBruto",
            "Volumes", "XMLStatus", "Status",
        ),
        sync_tables=(
            "Notas Fiscais Transporte",
            "Transportes",
            "Lotes Operacionais",
            "Notas Fiscais do Lote",
        ),
    ),
    AppSheetView(
        id="operadores_ativos",
        label="Operadores",
        icon="OPER",
        kind="table",
        table="Operadores Ativos",
        display_columns=(
            "Nome", "CPF", "Email", "Celular", "Funcao", "VencimentoCNH", "Ativo",
        ),
        sync_tables=("Users", "Operadores Ativos"),
    ),
    AppSheetView(
        id="cargas_programadas",
        label="Cargas Programadas",
        icon="📋",
        kind="grouped_list",
        table="Agendamentos",
        group_column="Data prevista",
        title_column="Programação",
        display_columns=(
            "Programação",
            "Cor",
            "Data prevista",
            "Transporte",
            "Clientes",
            "Transportadora",
            "Status",
        ),
        sync_tables=("Agendamentos",),
    ),
    AppSheetView(
        id="estoque_atual",
        label="Gestão de Estoque",
        icon="EST",
        kind="table",
        table="Estoque Atual",
        display_columns=(
            "Lote",
            "NF",
            "Nome Cliente",
            "Produto",
            "Material",
            "Status Fiscal",
            "Peso Atual",
            "Peso Expedido",
            "Status Operacional",
            "Localizacao Atual",
            "Carregamento",
            "Transporte Entrada",
        ),
        sync_tables=(
            "Lotes Operacionais",
            "Eventos do Lote",
            "Clientes",
            "Localização",
            "Estoque Atual",
        ),
    ),
    AppSheetView(
        id="transportes_terminal",
        label="Transportes Terminal",
        icon="TRT",
        kind="table",
        table="Transportes Terminal",
        display_columns=(
            "Transporte",
            "Operacoes",
            "Status Transporte",
            "Data Prevista",
            "Motorista",
            "Transportadora",
            "Cavalo",
            "Carreta",
            "Destino",
            "Qtd Lotes",
            "Qtd NFs",
            "Qtd Saidas",
        ),
        sync_tables=(
            "Agendamentos",
            "Lotes Operacionais",
            "Eventos do Lote",
            "Transportes",
            "Transportes Terminal",
        ),
    ),
    AppSheetView(
        id="transportes_carregamentos",
        label="Transportes de carregamentos",
        icon="🚛",
        kind="table",
        table="Agendamentos",
        group_column="Data/Hora",
        display_columns=(
            "Nome Motorista",
            "Transporte",
            "Status",
            "Transportadora",
            "Cavalo",
            "Carreta 1",
            "Tipo da carreta",
            "Destino",
            "Data/Hora",
            "Operador",
        ),
        sync_tables=("Agendamentos",),
    ),
    AppSheetView(
        id="eventos_lote",
        label="Eventos do Lote",
        icon="EVT",
        kind="table",
        table="Eventos do Lote",
        display_columns=(
            "Lote",
            "Tipo Evento",
            "Data Evento",
            "Status",
            "Origem",
            "Transporte",
            "Localizacao",
            "CodigoEtiqueta",
            "Peso",
            "Observacao",
        ),
        sync_tables=("Eventos do Lote",),
    ),
    AppSheetView(
        id="checklist_normalizado",
        label="Checklists",
        icon="CHK",
        kind="table",
        table="Checklist Normalizado",
        display_columns=(
            "Transporte",
            "Tipo Checklist",
            "Data",
            "Responsavel",
            "Status",
            "Resultado",
            "Pendencias",
        ),
        sync_tables=(
            *(spec.table_name for spec in OPERATIONAL_CHECKLIST_SPECS),
            "Checklist Normalizado",
        ),
    ),
    *(
        AppSheetView(
            id=f"checklist_operacional_{spec.checklist_type.casefold()}",
            label=spec.label,
            icon="CHK",
            kind="table",
            table=spec.table_name,
            display_columns=(
                "TransporteId",
                "DataHora",
                "Responsavel",
                "Motorista",
                "PlacaCavalo",
                "PlacaCarreta",
                "ResultadoGeral",
                "Pendencias",
                "PDFArquivo",
                "Status",
            ),
            sync_tables=(spec.table_name, "Transportes"),
        )
        for spec in OPERATIONAL_CHECKLIST_SPECS
    ),
    AppSheetView(
        id="gestao_janelas",
        label="Gestão de Janelas",
        icon="JAN",
        kind="table",
        table="Janelas",
        display_columns=(
            "Dia",
            "Janelas Dia",
            "Disponivel?",
            "Janela Reservada",
            "Operação Reserva",
            "Motivo Bloqueio",
            "InicioPrevisto",
            "FimPrevisto",
            "TipoOperacao",
            "Status",
        ),
        sync_tables=("Janelas", "Agendamentos", "Transportes"),
    ),
    AppSheetView(
        id="janelas_carregamento",
        label="Janelas Carregamento",
        icon="JCAR",
        kind="table",
        table="Janelas de carregamento",
        display_columns=(
            "Data / Hora",
            "Dia",
            "Hora",
            "Status",
            "Disponivel?",
            "Agendada?",
            "Tipo de Veículo",
            "Operação Agendamento",
            "Motivo Bloqueio",
        ),
        sync_tables=("Janelas de carregamento", "Agendamentos", "Transportes"),
    ),
    AppSheetView(
        id="movimentacoes_internas",
        label="Movimentações Internas",
        icon="MOV",
        kind="table",
        table="Movimentações Internas",
        display_columns=("Motorista", "Quantidade Movimentada", "Row ID"),
        sync_tables=("Movimentações Internas", "Lotes Movimentações Internas"),
    ),
    AppSheetView(
        id="inventarios_rotativos",
        label="Inventários Rotativos",
        icon="INV",
        kind="table",
        table="Inventários Rotativos",
        display_columns=(
            "Inventário",
            "Data de Início",
            "Data de Término",
            "Volumes",
            "Row ID",
        ),
        sync_tables=("Inventários Rotativos", "Controle de Inventários", "Quadras Inventário"),
    ),
    AppSheetView(
        id="controle_inventarios",
        label="Controle de Inventários",
        icon="CINV",
        kind="table",
        table="Controle de Inventários",
        display_columns=("Inventário", "Data", "Status", "Chave"),
        sync_tables=("Controle de Inventários",),
    ),
    AppSheetView(
        id="prioridades_materiais",
        label="Prioridades Materiais",
        icon="PRI",
        kind="table",
        table="Prioridades Materiais",
        display_columns=(
            "Programação",
            "Material",
            "Info1",
            "Status Execução",
            "Status Fiscal",
            "Quantidade Solicitada",
            "Quantidade Separada",
            "Quantidade Expedida",
        ),
        sync_tables=("Prioridades Materiais", "Produtos", "Estoque Atual"),
    ),
    AppSheetView(
        id="produtos",
        label="Produtos",
        icon="PROD",
        kind="table",
        table="Produtos",
        display_columns=("Material", "Descrição", "Cliente", "Aço", "Bitola", "GV", "NQ"),
        sync_tables=("Produtos",),
    ),
    AppSheetView(
        id="motoristas",
        label="Motoristas",
        icon="MOT",
        kind="table",
        table="Motoristas",
        display_columns=(
            "Nome",
            "CPF",
            "CNH",
            "Empresa",
            "Situação Motorista",
            "Vencimento CNH",
            "Vencimento credencial",
        ),
        sync_tables=("Motoristas",),
    ),
    AppSheetView(
        id="cavalos",
        label="Cavalos",
        icon="CAV",
        kind="table",
        table="Cavalos",
        display_columns=("Cavalo", "Empresa", "Status", "Situação", "Renavam", "Tara", "Vencimentos"),
        sync_tables=("Cavalos",),
    ),
    AppSheetView(
        id="carretas",
        label="Carretas",
        icon="CAR",
        kind="table",
        table="Carretas",
        display_columns=(
            "Carreta",
            "Carreta 2",
            "Empresa",
            "Modelo",
            "Classe Veículo",
            "Nº de eixos",
            "Status",
            "Tara",
        ),
        sync_tables=("Carretas",),
    ),
    AppSheetView(
        id="transportadores",
        label="Transportadores",
        icon="TRANS",
        kind="table",
        table="Transportadores",
        display_columns=("Nome", "CNPJ26", "Email", "Mun", "UF", "IE"),
        sync_tables=("Transportadores",),
    ),
    AppSheetView(
        id="equipamentos",
        label="Equipamentos",
        icon="EQ",
        kind="table",
        table="Equipamentos",
        display_columns=(
            "Codigo",
            "Tipo",
            "Descricao",
            "Status",
            "Criticidade",
            "LocalizacaoAtual",
            "Responsavel",
            "HorimetroAtual",
            "ProximaPreventiva",
        ),
        sync_tables=("Equipamentos",),
    ),
    AppSheetView(
        id="equipamentos_manutencoes",
        label="Manutencoes",
        icon="MAN",
        kind="table",
        table="Manutencoes",
        display_columns=(
            "EquipamentoId",
            "TipoManutencao",
            "DataAbertura",
            "DataConclusao",
            "Horimetro",
            "Fornecedor",
            "Responsavel",
            "Status",
            "Custo",
        ),
        sync_tables=("Equipamentos", "Manutencoes"),
    ),
    AppSheetView(
        id="equipamentos_homologacoes",
        label="Homologacoes",
        icon="HOM",
        kind="table",
        table="Homologacoes",
        display_columns=(
            "EquipamentoId",
            "DataSubmissao",
            "EstadoDecisao",
            "Responsavel",
            "DataAprovacao",
            "Validade",
            "GatilhoRehomologacao",
            "Status",
        ),
        sync_tables=("Equipamentos", "Homologacoes", "Documentos"),
    ),
    AppSheetView(
        id="equipamentos_inspecoes",
        label="Inspecoes",
        icon="INSP",
        kind="table",
        table="Inspecoes",
        display_columns=(
            "EquipamentoId",
            "DataInspecao",
            "Operador",
            "Horimetro",
            "ChecklistOk",
            "Status",
            "NaoConformidades",
            "PrazoAcao",
        ),
        sync_tables=("Equipamentos", "Users", "Operadores Ativos", "Inspecoes"),
    ),
    AppSheetView(
        id="equipamentos_checklists_empilhadeiras",
        label="Checklists Empilhadeiras",
        icon="CHK",
        kind="table",
        table="Checklists Empilhadeiras",
        display_columns=(
            "EquipamentoId",
            "DataHora",
            "Filial",
            "Operador",
            "Horimetro",
            "Responsavel",
            "ResultadoGeral",
            "PDFArquivo",
        ),
        sync_tables=("Equipamentos", "Users", "Operadores Ativos", "Checklists Empilhadeiras"),
    ),
    AppSheetView(
        id="equipamentos_pecas_criticas",
        label="Pecas Criticas",
        icon="PEC",
        kind="table",
        table="Pecas Criticas",
        display_columns=(
            "EquipamentoId",
            "CodigoPeca",
            "Descricao",
            "Criticidade",
            "EstoqueAtual",
            "EstoqueMinimo",
            "PontoReposicao",
            "Fornecedor",
            "Status",
        ),
        sync_tables=("Equipamentos", "Pecas Criticas"),
    ),
    AppSheetView(
        id="equipamentos_operadores",
        label="Operadores",
        icon="OPER",
        kind="table",
        table="Operadores Ativos",
        display_columns=(
            "Nome",
            "CPF",
            "Email",
            "Celular",
            "Funcao",
            "VencimentoCNH",
            "Ativo",
        ),
        sync_tables=("Users", "Operadores Ativos"),
    ),
    AppSheetView(
        id="equipamentos_documentos",
        label="Documentos de Equipamentos",
        icon="DOC",
        kind="table",
        table="Documentos",
        display_columns=(
            "EquipamentoId",
            "TipoDocumento",
            "Descricao",
            "Arquivo",
            "DataEmissao",
            "DataValidade",
            "Status",
        ),
        sync_tables=("Equipamentos", "Documentos"),
    ),
    AppSheetView(
        id="equipamentos_movimentacoes",
        label="Movimentacoes de Equipamentos",
        icon="MOV",
        kind="table",
        table="Movimentacoes",
        display_columns=(
            "EquipamentoId",
            "DataHora",
            "Origem",
            "Destino",
            "Operador",
            "Motivo",
            "Status",
        ),
        sync_tables=("Equipamentos", "Users", "Operadores Ativos", "Movimentacoes"),
    ),
    AppSheetView(
        id="clientes",
        label="Clientes",
        icon="CLI",
        kind="table",
        table="Clientes",
        display_columns=("CLIENTE", "CNPJ", "Cidade", "UF", "Endereço", "CEP"),
        sync_tables=("Clientes",),
    ),
    AppSheetView(
        id="cadastros",
        label="Cadastros",
        icon="CAD",
        kind="gallery",
        table=None,
        sync_tables=(),
        gallery_targets=(
            ("Carretas", "Veiculos", "🚛"),
            ("Cavalos", "Veiculos", "🚚"),
            ("Clientes", "Clientes", "🤝"),
            ("Motoristas", "Motoristas", "MOT"),
            ("Transportadores", "Transportadores", "🚌"),
        ),
    ),
    AppSheetView(
        id="usuarios",
        label="Colaboradores",
        icon="USR",
        kind="table",
        table="Users",
        display_columns=(
            "Nome",
            "Email",
            "Usuário",
            "Função",
            "Filial",
            "CPF",
            "Celular",
        ),
        sync_tables=("Users",),
    ),
    AppSheetView(
        id="homologacao_terminal",
        label="Homologacao operacional",
        icon="HML",
        kind="table",
        table="Homologacao Expedire",
        display_columns=(
            "Frente",
            "Status",
            "Evidencia",
            "Pendencia",
            "Prioridade",
        ),
        sync_tables=(
            "Estoque Atual",
            "Transportes Terminal",
            "Checklist Normalizado",
            "Requisitos AMB2026 Expedire",
            "Homologacao Expedire",
        ),
    ),
    AppSheetView(
        id="requisitos_amb2026_terminal",
        label="Requisitos AMB2026",
        icon="REQ",
        kind="table",
        table="Requisitos AMB2026 Expedire",
        display_columns=(
            "RequisitoId",
            "Categoria",
            "Status Cliente",
            "Prioridade",
            "Descricao",
            "Acao Expedire",
        ),
        sync_tables=("Requisitos AMB2026 Expedire",),
    ),
)

_AMB_SHELL_VIEWS: list[AppSheetView] = [
    AppSheetView(
        id=spec.view_id,
        label=spec.label,
        icon=spec.icon,
        kind="table",
        table=spec.table_name,
        display_columns=spec.display_columns,
        sync_tables=(spec.table_name,),
    )
    for spec in AMB_SHELL_SPECS
]
_AMB_SHELL_VIEWS.append(
    AppSheetView(
        id="materiais_em_transito",
        label="Materiais em Transito",
        icon="TRN",
        kind="table",
        table=MATERIAIS_EM_TRANSITO_TABLE,
        display_columns=(
            "NumeroTransporte",
            "Status",
            "Origem",
            "Destino",
            "Motorista",
            "Transportadora",
            "Placas",
            "Qtd NFs",
            "Peso Previsto",
            "Data Prevista",
            "Divergencia",
        ),
        sync_tables=(
            "Transportes",
            "Notas Fiscais Transporte",
            MATERIAIS_EM_TRANSITO_TABLE,
        ),
    )
)
_AMB_SHELL_VIEWS.extend(
    [
        AppSheetView(
            id="inventario_rotativo",
            label="Inventario rotativo",
            icon="INV",
            kind="table",
            table=INVENTARIO_ROTATIVO_TABLE,
            display_columns=(
                "Ciclo",
                "Lote",
                "NF",
                "Cliente",
                "Material",
                "PesoSistema",
                "PesoContado",
                "DivergenciaKg",
                "Status",
                "PlanoAcao",
                "Responsavel",
            ),
            sync_tables=("Estoque Atual", "Lotes Operacionais", INVENTARIO_ROTATIVO_TABLE),
        ),
        AppSheetView(
            id="reconciliacao_sap",
            label="Reconciliacao SAP diaria",
            icon="REC",
            kind="table",
            table=RECONCILIACAO_SAP_TABLE,
            display_columns=(
                "Escopo",
                "Chave",
                "SapRef",
                "StatusLocal",
                "StatusSap",
                "Divergencia",
                "IntegracaoHabilitada",
                "AcaoRecomendada",
            ),
            sync_tables=(
                "Lotes Operacionais",
                "Estoque Atual",
                "Transportes",
                RECONCILIACAO_SAP_TABLE,
            ),
        ),
        AppSheetView(
            id="sap_fiori_operacoes",
            label="Operacoes SAP Fiori",
            icon="SAP",
            kind="table",
            table=SAP_FIORI_OPERACOES_TABLE,
            display_columns=(
                "RegistroId",
                "Titulo",
                "Status",
                "Prioridade",
                "Evidencia",
                "Observacoes",
                "ReqAmb",
            ),
            sync_tables=(SAP_FIORI_OPERACOES_TABLE,),
        ),
        AppSheetView(
            id="equipamentos_indicadores",
            label="Indicadores de equipamentos",
            icon="MTBF",
            kind="table",
            table=EQUIPAMENTOS_INDICADORES_TABLE,
            display_columns=(
                "Codigo",
                "Descricao",
                "Status",
                "ProximaPreventiva",
                "AlertaPreventiva",
                "MTBF_Dias",
                "MTTR_Horas",
                "QtdOS",
                "PecasAbaixoMinimo",
            ),
            sync_tables=(
                "Equipamentos",
                "Manutencoes",
                "Pecas Criticas",
                EQUIPAMENTOS_INDICADORES_TABLE,
            ),
        ),
        AppSheetView(
            id="alertas_preventiva",
            label="Alertas de preventiva",
            icon="PREV",
            kind="table",
            table=ALERTAS_PREVENTIVA_TABLE,
            display_columns=(
                "Codigo",
                "Descricao",
                "ProximaPreventiva",
                "DiasParaPreventiva",
                "Severidade",
                "StatusEquipamento",
                "AcaoRecomendada",
            ),
            sync_tables=("Equipamentos", ALERTAS_PREVENTIVA_TABLE),
        ),
        AppSheetView(
            id="pecas_criticas_alertas",
            label="Alertas de pecas criticas",
            icon="PEC!",
            kind="table",
            table=PECAS_CRITICAS_ALERTAS_TABLE,
            display_columns=(
                "CodigoPeca",
                "Descricao",
                "EquipamentoId",
                "EstoqueAtual",
                "EstoqueMinimo",
                "Deficit",
                "Fornecedor",
                "Status",
                "AcaoRecomendada",
            ),
            sync_tables=("Pecas Criticas", PECAS_CRITICAS_ALERTAS_TABLE),
        ),
    ]
)

APPSHEET_VIEWS = APPSHEET_VIEWS + tuple(_AMB_SHELL_VIEWS)


# Rail lateral desativada: navegacao fica nos menus AMB (amb_module_menus).
# Views continuam acessiveis via open_view / terminal_view.
PRIMARY_RAIL_VIEW_IDS: tuple[str, ...] = ()


def get_view(view_id: str) -> AppSheetView | None:
    for view in APPSHEET_VIEWS:
        if view.id == view_id:
            if view.table is not None and not is_active_terminal_table(view.table):
                return None
            return view
    return None


def visible_appsheet_views() -> tuple[AppSheetView, ...]:
    lookup = {view.id: view for view in APPSHEET_VIEWS}
    return tuple(
        view
        for view_id in PRIMARY_RAIL_VIEW_IDS
        if (view := lookup.get(view_id)) is not None
        and (view.table is None or is_active_terminal_table(view.table))
    )


def sync_tables_for_view(view: AppSheetView) -> list[str]:
    if view.table is not None and not is_active_terminal_table(view.table):
        return []

    def active(name: str) -> bool:
        return not is_eliminated_terminal_table(name) and is_active_terminal_table(name)

    if view.sync_tables:
        return [name for name in view.sync_tables if active(name)]
    if view.table and active(view.table):
        return [view.table]
    return []
