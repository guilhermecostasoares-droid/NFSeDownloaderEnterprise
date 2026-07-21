"""Colunas de exibição, filtros e referências entre tabelas do Terminal."""

from __future__ import annotations

from dataclasses import dataclass

from app.services.appsheet.checklists_operacionais import OPERATIONAL_CHECKLIST_SPECS
from app.services.equipment_governance_service import FORKLIFT_CHECKLIST_ITEMS


@dataclass(slots=True, frozen=True)
class TableReference:
    """Vínculo AppSheet: coluna local → tabela destino / coluna chave.

    Para listas Related (REF_ROWS):
    - reverse=True
    - source_column = chave da linha atual (_Id / Row Id)
    - target_column = coluna Ref na tabela filha
    - related_list_column = EnumList virtual já materializada (ex.: Related Lotes)
    """

    source_column: str
    target_table: str
    target_column: str
    label: str
    reverse: bool = False
    related_list_column: str | None = None
    target_key_columns: tuple[str, ...] = ()


# Colunas ocultas em todas as tabelas (ruído / internos / Related virtual)
GLOBAL_HIDDEN_PREFIXES = (
    "Related ",
    "CampoLivre",
    "Column_",
    "Refresh",
    "ALERTAS",
    "Buscar",
    "__display__",
)

GLOBAL_HIDDEN_EXACT = frozenset(
    {
        "_RowNumber",
        "AgendamentosDetails",
        "Disponibilidade",
        "Disponível para Agendamento?",
        "Duração em Segundos",
        "Duração em segundos",
        "StatusCor",
        "Corrida",
        "Código Expedição",
        "Anexo Email",
        "Device",
    }
)

# Visões enxutas por tabela (ordem = ordem na grade)
DISPLAY_COLUMNS: dict[str, tuple[str, ...]] = {
    "Transportes": (
        "TipoOperacao", "NumeroTransporte", "Status", "DataPrevista",
        "DataAgendamento", "Transportadora", "MotoristaId", "VeiculoCavaloId",
        "VeiculoCarreta1Id", "Destino", "PesoPrevisto", "Volumes",
    ),
    "Coletas": (
        "TipoEvento", "Lote", "LeituraEtiqueta", "Peso", "TransporteId",
        "DataHora", "EnderecoOrigem", "EnderecoDestino", "OperadorId", "Status",
    ),
    "Veiculos": (
        "TipoVeiculo", "Placa", "Renavam", "Chassi", "Marca", "Modelo",
        "AnoFabricacao", "TaraKg", "PBTKg", "TipoCarroceria",
        "ProprietarioNome", "DUTNumero", "DUTDataEmissao", "Status",
    ),
    "Notas Fiscais Transporte": (
        "Numero", "Serie", "ChaveAcesso", "TransporteId", "DataEmissao",
        "EmitenteNome", "DestinatarioNome", "ValorTotal", "PesoBruto", "Volumes",
        "XMLStatus", "Status",
    ),
    "Fotos Transporte": (
        "Imagem", "Tipo", "Descricao", "DataHora", "UsuarioId",
    ),
    "Operadores Ativos": (
        "Nome", "CPF", "Email", "Celular", "Funcao", "VencimentoCNH", "Ativo",
    ),
    "Transportes SIGOT": (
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
    "Homologacoes": (
        "EquipamentoId",
        "DataSubmissao",
        "EstadoDecisao",
        "Responsavel",
        "DataAprovacao",
        "Validade",
        "Status",
    ),
    "Checklists Empilhadeiras": (
        "EquipamentoId",
        "DataHora",
        "Filial",
        "Operador",
        "ResultadoGeral",
        "Responsavel",
        "PDFArquivo",
    ),
    **{
        spec.table_name: (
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
        )
        for spec in OPERATIONAL_CHECKLIST_SPECS
    },
    "Pecas Criticas": (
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
    "Requisitos AMB2026 SIGOT": (
        "RequisitoId",
        "Categoria",
        "Status Cliente",
        "Prioridade",
        "Descricao",
        "Acao SIGOT",
    ),
    "Agendamentos": (
        "Data/Hora",
        "Transporte",
        "Status",
        "Nome Motorista",
        "Transportadora",
        "Tipo da carreta",
        "Modelo",
        "Operador",
        "Cor",
    ),
    "Descarga": (
        "CampoLivre2",
        "Transporte",
        "Status do transporte",
        "Nome Motorista",
        "Transportadora",
        "Tipo da carreta",
        "Operador",
        "Hora Chegada",
        "CampoLivre3",
    ),
    "Entradas": (
        "NF",
        "Código",
        "Nome Cliente",
        "Cliente",
        "Data Recepção",
        "Data de Expedição",
        "Status",
        "Status NF",
        "Volumes",
        "Peso Nf-e",
        "Transporte",
    ),
    "Entrada de lotes": (
        "Lotes",
        "NF",
        "SapRef",
        "LeituraBobina",
        "PesoLote",
        "Status",
        "DataDeRecebimento",
        "TransporteEntrada",
        "Localizacao",
        "Avariado",
        "MotivosAnomalias",
    ),
    "Coleta Saída": (
        "Chave",
        "Lotes",
        "Leitura",
        "Peso Lote",
        "Data de expedição",
        "Transporte",
    ),
    "Coleta Saída Enxuta": (
        "Lote",
        "NF",
        "Nome Cliente",
        "Produto",
        "Material",
        "Peso",
        "Transporte Saida",
        "Data Expedicao",
        "Status",
        "Localizacao Origem",
    ),
    "Imagens": ("Lote", "Data", "Status", "Imagem"),
    "Avarias": (
        "Lotes",
        "Tipo de Avaria",
        "Status",
        "Data",
        "Obs",
        "Leitura Bobina",
    ),
    "Fila": (
        "Transporte",
        "Status",
        "Nome Motorista",
        "Motorista",
        "Cavalo",
        "Carreta",
        "Destino",
        "Localização inicial",
        "Data/Hora Disponibilidade",
    ),
    "Gestão de Janelas": (
        "Dia",
        "Janelas Dia",
        "Disponivel?",
        "Janela Reservada",
        "Operação Reserva",
        "Motivo Bloqueio",
    ),
    "Janelas de carregamento": (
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
    "Janelas de Descarga": ("Data / Hora", "Dia", "Hora", "Disponivel?"),
    "Movimentações Internas": ("Motorista", "Quantidade Movimentada", "Row ID"),
    "Inventários Rotativos": (
        "Inventário",
        "Data de Início",
        "Data de Término",
        "Volumes",
        "Row ID",
    ),
    "Controle de Inventários": ("Inventário", "Data", "Status", "Chave"),
    "Prioridades Materiais": (
        "Programação",
        "Material",
        "Prioridade",
        "Status",
        "Status Fiscal",
        "Quantidade Solicitada",
        "Quantidade em estoque",
        "Quantidade Separada",
        "Data Prevista",
    ),
    "Produtos": ("Material", "Descrição", "Cliente", "Aço", "Bitola", "GV", "NQ"),
    "Motoristas": (
        "Nome",
        "CPF",
        "CNH",
        "Empresa",
        "Situação Motorista",
        "Vencimento CNH",
        "Vencimento credencial",
    ),
    "Carretas": ("Carreta", "Carreta 2", "Empresa", "Modelo", "Classe Veículo", "Status", "Tara"),
    "Cavalos": ("Cavalo", "Empresa", "Status", "Situação", "Renavam", "Tara", "Vencimentos"),
    "Transportadores": ("Nome", "CNPJ26", "Email", "Mun", "UF", "IE"),
    "Clientes": ("CLIENTE", "CNPJ", "Cidade", "UF", "Endereço", "CEP"),
    "Users": (
        "Nome",
        "Email",
        "Usuário",
        "Função",
        "Filial",
        "CPF",
        "Celular",
        "Data de admissão",
        "Vencimento CNH",
    ),
    "Tomadores": ("code", "document", "name", "address_city", "address_state"),
    "Estoque Atual": (
        "Lote",
        "NF",
        "Nome Cliente",
        "Produto",
        "Material",
        "Peso Atual",
        "Status Operacional",
        "Localizacao Atual",
        "Carregamento",
        "Transporte Entrada",
    ),
    "Eventos do Lote": (
        "Lote",
        "Tipo Evento",
        "Data Evento",
        "Status",
        "Origem",
        "Transporte",
        "Localizacao",
        "Peso",
        "Observacao",
    ),
    "Base de Lotes": ("Lote", "Status", "Produto", "Localização", "Peso"),
    "XML Notas Fiscais": ("Row Id", "Transporte"),
}

# Referências AppSheet (Ref / reverse Related via REF_ROWS do AppDef)
TABLE_REFERENCES: dict[str, tuple[TableReference, ...]] = {
    "Transportes": (
        TableReference(
            source_column="TransporteId",
            target_table="Notas Fiscais Transporte",
            target_column="TransporteId",
            label="Ver notas fiscais",
            reverse=True,
            target_key_columns=("NotaFiscalId", "ChaveAcesso", "Numero"),
        ),
        TableReference(
            source_column="TransporteId",
            target_table="Coletas",
            target_column="TransporteId",
            label="Ver coletas",
            reverse=True,
            target_key_columns=("ColetaId", "Lote"),
        ),
        TableReference(
            source_column="NumeroTransporte",
            target_table="Base de Lotes",
            target_column="Transporte",
            label="Lotes SAP",
            reverse=True,
            target_key_columns=("Row Id", "Lote"),
        ),
        TableReference(
            source_column="TransporteId",
            target_table="Entrada de lotes",
            target_column="Carregamento",
            label="Lotes definidos",
            reverse=True,
            target_key_columns=("Chave", "Lotes", "_Id"),
        ),
        TableReference(
            source_column="TransporteId",
            target_table="Fotos Transporte",
            target_column="TransporteId",
            label="Registros fotográficos",
            reverse=True,
            target_key_columns=("FotoId", "Row Id", "_Id"),
        ),
        *(
            TableReference(
                source_column="TransporteId",
                target_table=spec.table_name,
                target_column="TransporteId",
                label=spec.label,
                reverse=True,
                target_key_columns=(spec.key_column,),
            )
            for spec in OPERATIONAL_CHECKLIST_SPECS
        ),
    ),
    "Coletas": (
        TableReference(
            source_column="TransporteId",
            target_table="Transportes",
            target_column="TransporteId",
            label="Abrir transporte",
        ),
    ),
    "Notas Fiscais Transporte": (
        TableReference(
            source_column="TransporteId",
            target_table="Transportes",
            target_column="TransporteId",
            label="Abrir transporte",
        ),
    ),
    "Entradas": (
        TableReference(
            source_column="Row Id",
            target_table="Entrada de lotes",
            target_column="NFEVigente",
            label="Ver lotes desta NF",
            reverse=True,
            related_list_column="Related Entrada de lotes",
            target_key_columns=("Chave", "Lotes", "_Id"),
        ),
        TableReference(
            source_column="Key",
            target_table="Entrada de lotes",
            target_column="NFEVigente",
            label="Ver lotes (chave NF-e)",
            reverse=True,
            target_key_columns=("Chave", "Lotes", "_Id"),
        ),
        TableReference(
            source_column="NF",
            target_table="Entrada de lotes",
            target_column="NF",
            label="Ver lotes pelo número NF",
            reverse=True,
            target_key_columns=("Chave", "Lotes"),
        ),
        TableReference(
            source_column="Transporte de Entrada",
            target_table="Descarga",
            target_column="_Id",
            label="Ver descarga",
        ),
        TableReference(
            source_column="Carregamento",
            target_table="Agendamentos",
            target_column="_Id",
            label="Ver carregamento",
        ),
    ),
    "Entrada de lotes": (
        TableReference(
            source_column="EndPatio",
            target_table="Localização",
            target_column="Chave",
            label="Abrir localização",
        ),
        TableReference(
            source_column="Cliente",
            target_table="Clientes",
            target_column="CNPJ",
            label="Abrir cliente",
        ),
        TableReference(
            source_column="SapRef",
            target_table="Base de Lotes",
            target_column="Row Id",
            label="Abrir SAP do lote",
        ),
        TableReference(
            source_column="NFEVigente",
            target_table="Entradas",
            target_column="Row Id",
            label="Abrir NF vigente",
        ),
        TableReference(
            source_column="NFE",
            target_table="Entradas",
            target_column="Row Id",
            label="Abrir NF-e",
        ),
        TableReference(
            source_column="TransporteEntrada",
            target_table="Descarga",
            target_column="_Id",
            label="Ver descarga do transporte",
        ),
        TableReference(
            source_column="Carregamento",
            target_table="Agendamentos",
            target_column="_Id",
            label="Ver carregamento",
        ),
        TableReference(
            source_column="Lotes",
            target_table="Imagens",
            target_column="Lote",
            label="Ver imagens",
            reverse=True,
            target_key_columns=("Chave", "_Id"),
        ),
        TableReference(
            source_column="Lotes",
            target_table="Avarias",
            target_column="Lotes",
            label="Ver avarias",
            reverse=True,
            target_key_columns=("Row ID", "Chave", "_Id"),
        ),
        TableReference(
            source_column="Lotes",
            target_table="Coleta Saída",
            target_column="LoteRef",
            label="Ver coletas de saída",
            reverse=True,
            target_key_columns=("Chave", "ChaveSaida", "Lotes", "LoteRef", "_Id"),
        ),
    ),
    "Agendamentos": (
        TableReference(
            source_column="_Id",
            target_table="Entrada de lotes",
            target_column="Carregamento",
            label="Ver lotes do transporte",
            reverse=True,
            related_list_column="Related Lotes",
            target_key_columns=("Chave", "Lotes", "_Id"),
        ),
        TableReference(
            source_column="_Id",
            target_table="Entradas",
            target_column="Carregamento",
            label="Ver NFs do carregamento",
            reverse=True,
            related_list_column="Notas Fiscais",
            target_key_columns=("Row Id", "Key", "_Id", "NF"),
        ),
        TableReference(
            source_column="_Id",
            target_table="Coleta Saída",
            target_column="Transporte",
            label="Ver coletas de saída",
            reverse=True,
            related_list_column="Related Coleta Saídas",
            target_key_columns=("Chave", "_Id"),
        ),
        TableReference(
            source_column="_Id",
            target_table="CheckList Carregamento",
            target_column="Transporte",
            label="Ver checklist de carregamento",
            reverse=True,
            related_list_column="CheckList Carregamento",
            target_key_columns=("Chave", "Transporte", "_Id"),
        ),
        TableReference(
            source_column="_Id",
            target_table="CheckList Carga",
            target_column="Transporte",
            label="Ver checklist de carga",
            reverse=True,
            related_list_column="CheckList Cargas",
            target_key_columns=("Chave", "Transporte", "_Id"),
        ),
        *(
            TableReference(
                source_column="_Id",
                target_table=spec.table_name,
                target_column="TransporteId",
                label=spec.label,
                reverse=True,
                target_key_columns=(spec.key_column,),
            )
            for spec in OPERATIONAL_CHECKLIST_SPECS
        ),
        TableReference(
            source_column="_Id",
            target_table="Registros Fotográficos Carregamentos",
            target_column="Carregamento",
            label="Ver registros fotográficos",
            reverse=True,
            related_list_column="Related Registros Fotográficos Carregamentos",
            target_key_columns=("Chave", "Row Id", "_Id"),
        ),
        TableReference(
            source_column="Programação",
            target_table="Programações",
            target_column="Chave",
            label="Ver programação",
        ),
    ),
    "Descarga": (
        TableReference(
            source_column="_Id",
            target_table="Entradas",
            target_column="Transporte de Entrada",
            label="Ver NFs da descarga",
            reverse=True,
            related_list_column="Related Entradas",
            target_key_columns=("Row Id", "Key", "_Id", "NF"),
        ),
        TableReference(
            source_column="_Id",
            target_table="Entrada de lotes",
            target_column="TransporteEntrada",
            label="Ver lotes da descarga",
            reverse=True,
            related_list_column="Related Lotes",
            target_key_columns=("Chave", "Lotes", "_Id"),
        ),
        TableReference(
            source_column="_Id",
            target_table="Base de Lotes",
            target_column="Transporte",
            label="Ver romaneio (Base de Lotes)",
            reverse=True,
            target_key_columns=("Row Id", "Lote", "_Id"),
        ),
        TableReference(
            source_column="_Id",
            target_table="CheckList descarga",
            target_column="Transporte",
            label="Ver checklist de descarga",
            reverse=True,
            related_list_column="CheckList Motorista",
            target_key_columns=("Transporte", "Chave", "_Id"),
        ),
        *(
            TableReference(
                source_column="_Id",
                target_table=spec.table_name,
                target_column="TransporteId",
                label=spec.label,
                reverse=True,
                target_key_columns=(spec.key_column,),
            )
            for spec in OPERATIONAL_CHECKLIST_SPECS
        ),
        TableReference(
            source_column="_Id",
            target_table="Romaneio",
            target_column="Transporte",
            label="Ver anexos de romaneio",
            reverse=True,
            related_list_column="Related Romaneios",
            target_key_columns=("Row Id", "_Id"),
        ),
        TableReference(
            source_column="_Id",
            target_table="XML Notas Fiscais",
            target_column="Transporte",
            label="Ver XMLs",
            reverse=True,
            related_list_column="Related XML Notas Fiscais",
            target_key_columns=("Row Id", "_Id"),
        ),
    ),
    "Coleta Saída": (
        TableReference(
            source_column="Entrada de Lote",
            target_table="Entrada de lotes",
            target_column="Chave",
            label="Abrir lote",
        ),
        TableReference(
            source_column="LoteRef",
            target_table="Entrada de lotes",
            target_column="Lotes",
            label="Abrir lote recebido",
        ),
        TableReference(
            source_column="Transporte",
            target_table="Agendamentos",
            target_column="_Id",
            label="Abrir carregamento",
        ),
        TableReference(
            source_column="TransporteSaida",
            target_table="Agendamentos",
            target_column="_Id",
            label="Abrir carregamento de saída",
        ),
        TableReference(
            source_column="Transporte de Entrada",
            target_table="Descarga",
            target_column="_Id",
            label="Abrir descarga",
        ),
        TableReference(
            source_column="TransporteEntrada",
            target_table="Descarga",
            target_column="_Id",
            label="Abrir descarga de origem",
        ),
    ),
    "Imagens": (
        TableReference(
            source_column="Lote",
            target_table="Entrada de lotes",
            target_column="Lotes",
            label="Abrir lote",
        ),
    ),
    "Avarias": (
        TableReference(
            source_column="Lotes",
            target_table="Entrada de lotes",
            target_column="Lotes",
            label="Abrir lote",
        ),
    ),
    "Romaneio": (
        TableReference(
            source_column="Transporte",
            target_table="Descarga",
            target_column="_Id",
            label="Abrir descarga",
        ),
    ),
    "XML Notas Fiscais": (
        TableReference(
            source_column="Transporte",
            target_table="Descarga",
            target_column="_Id",
            label="Abrir descarga",
        ),
    ),
    "CheckList descarga": (
        TableReference(
            source_column="Transporte",
            target_table="Descarga",
            target_column="_Id",
            label="Abrir descarga",
        ),
    ),
    "CheckList Carregamento": (
        TableReference(
            source_column="Transporte",
            target_table="Agendamentos",
            target_column="_Id",
            label="Abrir carregamento",
        ),
    ),
}

# Campos usados como filtro rápido (quando existem na tabela)
FILTER_COLUMNS: dict[str, tuple[str, ...]] = {
    "Transportes": (
        "TipoOperacao", "Status", "Transportadora", "MotoristaId", "Destino",
        "Cliente", "DataPrevista",
    ),
    "Coletas": ("TipoEvento", "Status", "TransporteId", "OperadorId", "DataHora"),
    "Veiculos": ("TipoVeiculo", "Status", "TransportadoraId", "ProprietarioNome"),
    "Notas Fiscais Transporte": ("XMLStatus", "Status", "TransporteId", "DataEmissao"),
    "Operadores Ativos": ("Funcao", "Ativo"),
    "Transportes SIGOT": (
        "Operacoes",
        "Status Transporte",
        "Transportadora",
        "Motorista",
        "Destino",
    ),
    "Homologacoes": ("EstadoDecisao", "Status", "Responsavel"),
    "Checklists Empilhadeiras": ("ResultadoGeral", "Filial", "Operador"),
    **{
        spec.table_name: ("ResultadoGeral", "Status", "Responsavel", "TransporteId")
        for spec in OPERATIONAL_CHECKLIST_SPECS
    },
    "Pecas Criticas": ("Criticidade", "Status", "Fornecedor"),
    "Requisitos AMB2026 SIGOT": ("Status Cliente", "Prioridade", "Categoria"),
    "Agendamentos": ("Status", "Modelo", "Cor", "Tipo", "Transportadora", "Destino"),
    "Descarga": ("Status do transporte", "CampoLivre3", "Transportadora", "Operador"),
    "Entradas": ("Status", "Status NF", "Cliente"),
    "Entrada de lotes": ("Status", "Situacao", "Cliente", "Produto"),
    "Coleta Saída": ("Transporte", "Status"),
    "Coleta Saída Enxuta": (
        "Transporte Saida",
        "Status",
        "Nome Cliente",
        "Produto",
        "Localizacao Origem",
    ),
    "Avarias": ("Status", "Tipo de Avaria"),
    "Programações": ("Situação", "Color", "Cliente", "Solicitante"),
    "Programações AMJM": ("Status", "Cliente"),
    "Fila": ("Status", "Nome Motorista", "Transporte", "Cavalo", "Carreta"),
    "Gestão de Janelas": ("Disponivel?", "Dia", "Operação Reserva", "Motivo Bloqueio"),
    "Janelas de carregamento": ("Status", "Dia", "Tipo de Veículo", "Disponivel?"),
    "Janelas de Descarga": ("Dia", "Disponivel?"),
    "Inventários Rotativos": ("Inventário", "Data de Início", "Data de Término"),
    "Controle de Inventários": ("Status", "Inventário", "Data"),
    "Prioridades Materiais": ("Status", "Status Fiscal", "Material", "Prioridade"),
    "Relatórios": ("Tipo", "Nome"),
    "Users": ("Nome", "Email", "Usuário", "Função", "Filial"),
    "Destinatários Emails": ("Tipo", "Nome"),
    "Movimentações e Gestão de Estoque": ("Status", "Produto", "Localização"),
    "Estoque Atual": (
        "Tipo Estoque",
        "Status Fiscal",
        "Status Operacional",
        "Localizacao Atual",
        "Nome Cliente",
        "Material",
        "Carregamento",
        "Transporte Entrada",
        "Transporte Saida",
        "Data Recebimento",
        "Data Expedicao",
    ),
    "Eventos do Lote": ("Tipo Evento", "Origem", "Status", "Transporte", "Lote"),
    "Base de Lotes": ("Status", "Produto", "Cliente"),
    "CheckListUsina": ("Status", "Operador", "Transporte"),
    "Movimentações Internas": ("Status", "Origem", "Destino"),
    "Carretas": ("Status", "Tipo", "Empresa"),
    "Cavalos": ("Status", "Empresa", "Tipo"),
    "Clientes": ("Status", "Tipo", "Cidade"),
    "Motoristas": ("Status", "Transportadora"),
    "Produtos": ("Status", "Tipo"),
    "Transportadores": ("Status", "Tipo"),
    "Romaneio": ("Status", "Cliente"),
    "XML Notas Fiscais": ("Status", "Cliente"),
}

# Candidatos genéricos quando a tabela não tem mapa explícito
AUTO_FILTER_CANDIDATES: tuple[str, ...] = (
    "Status",
    "Status do transporte",
    "Status NF",
    "Situacao",
    "Situação",
    "Cliente",
    "Clientes",
    "Tipo",
    "Tipo de Avaria",
    "Cor",
    "Color",
    "Modelo",
    "Transportadora",
    "Transporte",
    "Empresa",
    "Operador",
    "Destino",
    "Produto",
    "Tipo da carreta",
    "Janela",
    "Solicitante",
)

# Colunas de ID geradas automaticamente no Add
ID_COLUMN_NAMES = frozenset(
    {
        "_Id",
        "Row Id",
        "Row ID",
        "RowId",
        "Key",
        "Chave",
    }
)

# CampoLivre* é prefixo global oculto, mas na Descarga agenda/form usa 1/2/3
TABLE_UNHIDDEN_COLUMNS: dict[str, frozenset[str]] = {
    "Descarga": frozenset({"CampoLivre1", "CampoLivre2", "CampoLivre3"}),
}

# Rótulos AppSheet (DisplayName) — Detalhes / formulário de descarga
COLUMN_DISPLAY_NAMES: dict[str, dict[str, str]] = {
    "Descarga": {
        "CampoLivre3": "Operação",
        "Início Carregamento": "Início da Descarga",
        "Final Carregamento": "Fim da Descarga",
    },
}

# Seções Show do formulário/detalhe (não editáveis)
SHOW_SECTION_COLUMNS: dict[str, frozenset[str]] = {
    "Descarga": frozenset(
        {
            "Expedição",
            "Responsável",
            "Status",
            "Dados Motorista",
            "Dados Veículo",
            "Dados Agendamento",
            "Column_33",
            "Column_34",
            "Column_35",
            "Column_36",
        }
    ),
}

# Formulário de descarga (AppSheet UX → Formulário de descarga)
COLUMN_DISPLAY_NAMES["Checklists Empilhadeiras"] = {
    **{
        f"Item{index:02d}": question
        for index, question in enumerate(FORKLIFT_CHECKLIST_ITEMS, start=1)
    },
    "PDFArquivo": "PDF arquivado",
    "ResultadoGeral": "Resultado geral",
}
for _spec in OPERATIONAL_CHECKLIST_SPECS:
    COLUMN_DISPLAY_NAMES[_spec.table_name] = {
        **{
            f"Item{index:02d}": question
            for index, question in enumerate(_spec.items, start=1)
        },
        "AcaoReacao": "Acao/Reacao",
        "FotosObrigatorias": "Fotos obrigatorias",
        "PDFArquivo": "PDF arquivado",
        "ResultadoGeral": "Resultado geral",
        "TransporteId": "Transporte",
    }

FORM_COLUMNS: dict[str, tuple[str, ...]] = {
    "Transportes": (
        "TipoOperacao", "NumeroTransporte", "Status", "DataPrevista",
        "DataAgendamento", "Transportadora", "MotoristaId", "VeiculoCavaloId",
        "VeiculoCarreta1Id", "VeiculoCarreta2Id", "Destino",
        "PesoPrevisto", "Volumes", "OperadorId", "ConferenteId", "Observacoes",
    ),
    "Fotos Transporte": (
        "TransporteId", "Imagem", "Tipo", "Descricao", "DataHora", "UsuarioId",
    ),
    "Coletas": (
        "TipoEvento", "LeituraEtiqueta", "Lote", "Peso", "TransporteId", "DataHora",
        "EnderecoOrigem", "EnderecoDestino", "OperadorId", "Status", "Avariado",
        "Observacao",
    ),
    "Veiculos": (
        "TipoVeiculo", "Placa", "Renavam", "Chassi", "Marca", "Modelo",
        "AnoFabricacao", "AnoModelo", "Cor", "TaraKg", "PBTKg", "CapacidadeKg",
        "TipoCarroceria", "ProprietarioNome", "ProprietarioDocumento",
        "ProprietarioEndereco", "DUTNumero", "DUTDataEmissao", "DUTArquivo",
        "CRLVExercicio", "CRLVValidade", "ANTT", "TransportadoraId", "Status",
        "Observacoes",
    ),
    "Notas Fiscais Transporte": (
        "TransporteId", "ChaveAcesso", "Numero", "Serie", "DataEmissao",
        "EmitenteCNPJ", "EmitenteNome", "DestinatarioCNPJ", "DestinatarioNome",
        "ValorTotal", "PesoBruto", "Volumes", "XMLArquivo", "XMLStatus", "Status",
    ),
    **{
        spec.table_name: (
            "TransporteId",
            "DataHora",
            "Filial",
            "Responsavel",
            "Motorista",
            "PlacaCavalo",
            "PlacaCarreta",
            "Transportadora",
            "ResultadoGeral",
            *spec.item_columns,
            "Pendencias",
            "AcaoReacao",
            "Observacoes",
            "FotosObrigatorias",
            "PDFArquivo",
            "Status",
        )
        for spec in OPERATIONAL_CHECKLIST_SPECS
    },
    "Entrada de lotes": (
        "LeituraBobina",
        "Lotes",
        "PesoLote",
        "TransporteEntrada",
        "DataDeRecebimento",
    ),
    "Coleta Saída": (
        "Código de barras",
        "Lotes",
        "Peso Lote",
        "Transporte",
        "Data de expedição",
    ),
    "Avarias": (
        "Lotes",
        "Tipo de Avaria",
        "Data",
        "Obs",
        "Status",
        "Anexo Email",
        "Resolução",
        "Data da Resolução",
    ),
    "Rastro Localizações": (
        "Leitura",
        "Lote",
        "Quadra",
        "Endereço",
        "Coordenada",
    ),
    "Descarga": (
        "Expedição",
        "Operação de Descarga",
        "Transporte",
        "Expedidor",
        "Data da descarga",
        "Dados Motorista",
        "Transportadora",
        "Motorista",
        "CampoLivre3",
        "Etilômetro",
        "CNH Motorista",
        "Dados Veículo",
        "Cavalo",
        "Carreta 1",
        "Carreta 2",
        "Tipo da carreta",
        "Tipo conjunto",
        "Status",
        "Início Carregamento",
        "Final Carregamento",
        "Hora Chegada",
        "Status do transporte",
        "Dados Agendamento",
        "CampoLivre1",
        "Horário",
        "CampoLivre2",
        "Operador",
        "Conferente",
        "Observações",
        "Agendamento aprovado?",
        "Documentação Aprovada?",
        "Conferência de material",
        "Peso",
        "Volumes",
        "Duração",
    ),
}

# Detalhes descarga / carregamento (AppSheet UX)
DETAIL_COLUMNS: dict[str, tuple[str, ...]] = {
    "Transportes": DISPLAY_COLUMNS["Transportes"] + (
        "HoraChegada", "InicioOperacao", "FimOperacao", "Liberacao", "OperadorId",
        "ConferenteId", "ResponsavelId", "Observacoes",
    ),
    "Notas Fiscais Transporte": DISPLAY_COLUMNS["Notas Fiscais Transporte"] + (
        "EmitenteCNPJ", "DestinatarioCNPJ", "NaturezaOperacao", "PesoLiquido",
        "TransportadoraNome", "PlacaVeiculo", "XMLArquivo", "XMLImportadoEm",
    ),
    "Agendamentos": (
        "Transporte",
        "Status",
        "Modelo",
        "Cor",
        "Dados Motorista",
        "Nome Motorista",
        "Motorista",
        "CNH Motorista",
        "Transportadora",
        "Dados Veículo",
        "Cavalo",
        "Carreta 1",
        "Carreta 2",
        "Tipo da carreta",
        "Tipo conjunto",
        "Destino",
        "Clientes",
        "Programação",
        "Data prevista",
        "Data/Hora",
        "Horário",
        "Início Carregamento",
        "Final Carregamento",
        "Operador",
        "Observações Gerais",
        "Lotes",
        "LotesColetadosSaída",
        "Notas Fiscais",
        "Peso Notas Fiscais",
        "Materiais",
        "Peso transporte",
    ),
    "Descarga": (
        "Transporte",
        "Peso",
        "Volumes",
        "Dados Motorista",
        "Transportadora",
        "Motorista",
        "Nome Motorista",
        "CampoLivre3",
        "CNH Motorista",
        "Etilômetro",
        "Expedição",
        "Expedidor",
        "Conferente",
        "Operador",
        "Dados Veículo",
        "Cavalo",
        "Carreta 1",
        "Carreta 2",
        "Tipo da carreta",
        "Tipo conjunto",
        "Status",
        "Hora Chegada",
        "Início Carregamento",
        "Final Carregamento",
        "Duração",
        "Status do transporte",
        "StatusCor",
        "Dados Agendamento",
        "CampoLivre1",
        "Horário",
        "CampoLivre2",
        "Data da descarga",
        "Operação de Descarga",
        "Observações",
        "Agendamento aprovado?",
        "Documentação Aprovada?",
        "Conferência de material",
    ),
}
DETAIL_COLUMNS.update(
    {
        spec.table_name: DISPLAY_COLUMNS[spec.table_name] + spec.item_columns + (
            "AcaoReacao",
            "Observacoes",
            "FotosObrigatorias",
        )
        for spec in OPERATIONAL_CHECKLIST_SPECS
    }
)


def is_hidden_column(name: str, table_name: str | None = None) -> bool:
    if table_name and name in TABLE_UNHIDDEN_COLUMNS.get(table_name, ()):
        return False
    if name in GLOBAL_HIDDEN_EXACT:
        return True
    return any(name.startswith(prefix) for prefix in GLOBAL_HIDDEN_PREFIXES)


def column_display_name(table_name: str, column_name: str) -> str:
    return COLUMN_DISPLAY_NAMES.get(table_name, {}).get(column_name, column_name)


def is_show_section_column(table_name: str, column_name: str) -> bool:
    return column_name in SHOW_SECTION_COLUMNS.get(table_name, ())


def form_columns_for(table_name: str, all_columns: list[str] | None = None) -> list[str]:
    preferred = FORM_COLUMNS.get(table_name)
    if not preferred:
        return []
    if all_columns is None:
        return list(preferred)
    available = set(all_columns)
    return [column for column in preferred if column in available]


def detail_columns_for(table_name: str, all_columns: list[str] | None = None) -> list[str]:
    preferred = DETAIL_COLUMNS.get(table_name)
    if not preferred:
        return []
    if all_columns is None:
        return list(preferred)
    available = set(all_columns)
    return [column for column in preferred if column in available]


def display_columns_for(table_name: str, all_columns: list[str]) -> list[str]:
    preferred = DISPLAY_COLUMNS.get(table_name)
    if preferred:
        return [column for column in preferred if column in all_columns]

    result: list[str] = []
    for column in all_columns:
        if is_hidden_column(column, table_name):
            continue
        if column in ID_COLUMN_NAMES and column not in ("Chave", "Lotes", "NF"):
            continue
        result.append(column)
        if len(result) >= 10:
            break
    return result


def references_for(table_name: str) -> tuple[TableReference, ...]:
    return TABLE_REFERENCES.get(table_name, ())


def filter_columns_for(table_name: str, all_columns: list[str]) -> list[str]:
    column_set = set(all_columns)
    preferred = FILTER_COLUMNS.get(table_name, ())
    result = [column for column in preferred if column in column_set]
    if result:
        return result[:5]

    for candidate in AUTO_FILTER_CANDIDATES:
        if candidate in column_set and candidate not in result:
            result.append(candidate)
        if len(result) >= 4:
            break

    if not result:
        keywords = ("status", "situa", "tipo", "cliente", "cor", "modelo")
        for column in all_columns:
            lowered = column.lower()
            if any(key in lowered for key in keywords):
                result.append(column)
            if len(result) >= 3:
                break
    return result[:5]


def is_id_column(name: str) -> bool:
    lowered = name.lower().replace(" ", "")
    if name in ID_COLUMN_NAMES:
        return True
    return lowered in {"id", "rowid", "chave"} and name not in ("Lotes", "NF")
