"""Padrões operacionais Expedire/ArcelorMittal usados pelo Expedire.

Este módulo centraliza as decisões de modelagem para evitar que cada tela
recrie regras próprias de estoque, agenda, frota e cadastros.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class TerminalStandard:
    area: str
    source_of_truth: str
    operational_view: str
    key_rule: str
    required_refs: tuple[str, ...]
    notes: str


EXPEDIRE_STANDARDS: tuple[TerminalStandard, ...] = (
    TerminalStandard(
        area="Lotes e materiais",
        source_of_truth="Lotes Operacionais",
        operational_view="Estoque Atual",
        key_rule="Lote/SapRef identifica a história única do material.",
        required_refs=("Eventos do Lote", "Lotes Operacionais", "Notas Fiscais do Lote"),
        notes="Dados fiscais e materiais não devem ser duplicados em tabelas quentes.",
    ),
    TerminalStandard(
        area="Recepção de lotes",
        source_of_truth="Eventos do Lote",
        operational_view="Eventos do Lote",
        key_rule="Recep??o evidencia coleta f?sica; Lotes Operacionais mant?m NF, cliente e material vigentes.",
        required_refs=("Lotes Operacionais", "Localiza??o", "Clientes"),
        notes="Entrada deve permanecer enxuta para reduzir sync e erro operacional.",
    ),
    TerminalStandard(
        area="Saída e expedição",
        source_of_truth="Eventos do Lote",
        operational_view="Estoque Atual",
        key_rule="Cada saída referencia lote e transporte de carregamento.",
        required_refs=("Agendamentos", "Lotes Operacionais", "Transportes do Lote"),
        notes="Historico operacional fica centralizado em Eventos do Lote.",
    ),
    TerminalStandard(
        area="Transportes",
        source_of_truth="Transportes Terminal",
        operational_view="Transportes Terminal",
        key_rule="Transporte conecta agendamento, lotes, NFs, checklist e eventos.",
        required_refs=("Agendamentos", "Eventos do Lote", "Checklist Normalizado"),
        notes="Telas de detalhe devem abrir NFs, lotes, checklist e evidencias por referencia.",
    ),
    TerminalStandard(
        area="Agenda e janelas",
        source_of_truth="Janelas",
        operational_view="Gestão de Janelas",
        key_rule="Janela deve ser controlada por data/hora, operação e disponibilidade.",
        required_refs=("Janelas", "Agendamentos"),
        notes="Agenda deve consumir janelas e transportes sem duplicar cadastros.",
    ),
    TerminalStandard(
        area="Frota e pessoas",
        source_of_truth="Motoristas/Cavalos/Carretas/Transportadores",
        operational_view="Cadastros gerais",
        key_rule="Motorista usa CPF/CNH; cavalo/carreta usa placa; transportador usa CNPJ.",
        required_refs=("Agendamentos", "Transportes"),
        notes="Dados de veículo e motorista devem ser mestres referenciados.",
    ),
    TerminalStandard(
        area="Equipamentos",
        source_of_truth="Equipamentos",
        operational_view="Equipamentos",
        key_rule="EquipamentoId e Codigo identificam ativos como empilhadeiras.",
        required_refs=("Manutencoes", "Inspecoes", "Operadores Ativos", "Documentos", "Movimentacoes"),
        notes="Governança deve manter status, criticidade, responsável e próxima preventiva.",
    ),
    TerminalStandard(
        area="Requisitos AMB2026",
        source_of_truth="Comparativo de contratos - requisitos AMB2026",
        operational_view="Requisitos AMB2026 Expedire",
        key_rule="RequisitoId REQ-01..REQ-52 identifica cada item contratual avaliado.",
        required_refs=("Homologacao Expedire", "Equipamentos", "Checklist Normalizado"),
        notes="Acoes recomendadas do retorno do cliente ficam visiveis para implantacao e auditoria.",
    ),
    TerminalStandard(
        area="NFS-e",
        source_of_truth="Expedire - Base Compartilhada NFS-e",
        operational_view="Gestão de NFS-e",
        key_rule="SyncKey = NF cliente + transporte para todos os usuários.",
        required_refs=("service_invoices", "nfse_shared_sync_queue"),
        notes="SQLite é cache local; Google Sheets é base compartilhada enquanto SQL não entra.",
    ),
)


REQUIRED_EXPEDIRE_VIEW_IDS = frozenset(
    {
        "estoque_atual",
        "eventos_lote",
        "transportes_terminal",
        "prioridades_materiais",
        "motoristas",
        "veiculos_unificados",
        "transportadores",
        "clientes",
        "usuarios",
        "checklist_normalizado",
        "checklist_operacional_entrada",
        "checklist_operacional_saida",
        "checklist_operacional_veiculo",
        "homologacao_terminal",
        "requisitos_amb2026_terminal",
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


def missing_terminal_views(available_view_ids: set[str]) -> set[str]:
    return REQUIRED_EXPEDIRE_VIEW_IDS - available_view_ids
