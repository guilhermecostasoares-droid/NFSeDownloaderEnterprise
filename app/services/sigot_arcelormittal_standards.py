"""Padrões operacionais SIGOT/ArcelorMittal usados pelo Expedire.

Este módulo centraliza as decisões de modelagem para evitar que cada tela
recrie regras próprias de estoque, agenda, frota e cadastros.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SigotStandard:
    area: str
    source_of_truth: str
    operational_view: str
    key_rule: str
    required_refs: tuple[str, ...]
    notes: str


SIGOT_STANDARDS: tuple[SigotStandard, ...] = (
    SigotStandard(
        area="Lotes e materiais",
        source_of_truth="Base de Lotes",
        operational_view="Estoque Atual",
        key_rule="Lote/SapRef identifica a história única do material.",
        required_refs=("Entrada de lotes", "Coleta Saída", "Eventos do Lote"),
        notes="Dados fiscais e materiais não devem ser duplicados em tabelas quentes.",
    ),
    SigotStandard(
        area="Recepção de lotes",
        source_of_truth="Entrada de lotes",
        operational_view="Eventos do Lote",
        key_rule="Recepção evidencia coleta física; SAP/Base de Lotes mantém NF, cliente e material.",
        required_refs=("Base de Lotes", "Localização", "Clientes"),
        notes="Entrada deve permanecer enxuta para reduzir sync e erro operacional.",
    ),
    SigotStandard(
        area="Saída e expedição",
        source_of_truth="Coleta Saída",
        operational_view="Coleta Saída Enxuta",
        key_rule="Cada saída referencia lote e transporte de carregamento.",
        required_refs=("Agendamentos", "Entrada de lotes", "Base de Lotes"),
        notes="Histórico completo fica preservado, mas operação usa view enxuta.",
    ),
    SigotStandard(
        area="Transportes",
        source_of_truth="Transportes SIGOT",
        operational_view="Transportes SIGOT",
        key_rule="Transporte conecta agendamento, descarga, lotes, NFs, checklist e fila.",
        required_refs=("Agendamentos", "Descarga", "Fila", "Checklist Normalizado"),
        notes="Telas de detalhe devem abrir NFs, lotes, coleta, checklist e imagens por referência.",
    ),
    SigotStandard(
        area="Devolucoes",
        source_of_truth="Devolucoes SIGOT",
        operational_view="Devolucoes SIGOT",
        key_rule="DevolucaoId consolida lote, NF devolutiva, transporte e motivo.",
        required_refs=("Entrada de lotes", "Base de Lotes", "Clientes"),
        notes="Devolucoes deixam de ficar espalhadas em varias abas historicas.",
    ),
    SigotStandard(
        area="Agenda e janelas",
        source_of_truth="Janelas de carregamento",
        operational_view="Gestão de Janelas",
        key_rule="Janela deve ser controlada por data/hora, operação e disponibilidade.",
        required_refs=("Janelas de Descarga", "Agendamentos", "Descarga"),
        notes="Fila operacional deve consumir janelas e transportes, não duplicar cadastros.",
    ),
    SigotStandard(
        area="Frota e pessoas",
        source_of_truth="Motoristas/Cavalos/Carretas/Transportadores",
        operational_view="Cadastros gerais",
        key_rule="Motorista usa CPF/CNH; cavalo/carreta usa placa; transportador usa CNPJ.",
        required_refs=("Fila", "Agendamentos", "Descarga"),
        notes="Dados de veículo e motorista devem ser mestres referenciados.",
    ),
    SigotStandard(
        area="Equipamentos",
        source_of_truth="Equipamentos",
        operational_view="Equipamentos",
        key_rule="EquipamentoId e Codigo identificam ativos como empilhadeiras.",
        required_refs=("Manutencoes", "Inspecoes", "Operadores", "Documentos", "Movimentacoes"),
        notes="Governança deve manter status, criticidade, responsável e próxima preventiva.",
    ),
    SigotStandard(
        area="Requisitos AMB2026",
        source_of_truth="Comparativo de contratos - requisitos AMB2026",
        operational_view="Requisitos AMB2026 SIGOT",
        key_rule="RequisitoId REQ-01..REQ-52 identifica cada item contratual avaliado.",
        required_refs=("Homologacao SIGOT", "Equipamentos", "Checklist Normalizado"),
        notes="Acoes recomendadas do retorno do cliente ficam visiveis para implantacao e auditoria.",
    ),
    SigotStandard(
        area="NFS-e",
        source_of_truth="Expedire - Base Compartilhada NFS-e",
        operational_view="Gestão de NFS-e",
        key_rule="SyncKey = NF cliente + transporte para todos os usuários.",
        required_refs=("service_invoices", "nfse_shared_sync_queue"),
        notes="SQLite é cache local; Google Sheets é base compartilhada enquanto SQL não entra.",
    ),
)


REQUIRED_SIGOT_VIEW_IDS = frozenset(
    {
        "estoque_atual",
        "eventos_lote",
        "coleta_saida_enxuta",
        "transportes_sigot",
        "fila_operacional",
        "gestao_janelas",
        "janelas_carregamento",
        "janelas_descarga",
        "movimentacoes_internas",
        "inventarios_rotativos",
        "controle_inventarios",
        "prioridades_materiais",
        "produtos",
        "motoristas",
        "cavalos",
        "carretas",
        "transportadores",
        "clientes",
        "usuarios",
        "checklist_normalizado",
        "checklist_operacional_entrada",
        "checklist_operacional_saida",
        "checklist_operacional_veiculo",
        "devolucoes_sigot",
        "homologacao_sigot",
        "requisitos_amb2026_sigot",
        "equipamentos",
        "equipamentos_manutencoes",
        "equipamentos_homologacoes",
        "equipamentos_inspecoes",
        "equipamentos_checklists_empilhadeiras",
        "equipamentos_pecas_criticas",
        "equipamentos_operadores",
        "equipamentos_documentos",
        "equipamentos_movimentacoes",
    }
)


def missing_sigot_views(available_view_ids: set[str]) -> set[str]:
    return REQUIRED_SIGOT_VIEW_IDS - available_view_ids
