"""Politica de dados ativa do Terminal Expedire.

Neon e a fonte oficial. A aplicacao so deve expor tabelas ativas no Neon.
"""

from __future__ import annotations

CADASTRO_TABLES = frozenset(
    {
        "Clientes",
        "Localização",
        "Motoristas",
        "Produtos",
        "Transportadores",
        "Users",
        "Veiculos",
    }
)

NEON_OPERATIONAL_TABLES = frozenset(
    {
        "Agendamentos",
        "AgendamentoEventos",
        "Transportes",
        "TransporteMotoristas",
        "TransporteVeiculos",
        "Programações",
        "Prioridades Materiais",
        "Eventos do Lote",
        "Fotos Transporte",
        "Notas Fiscais",
        "Lotes Operacionais",
        "Notas Fiscais do Lote",
        "Transportes do Lote",
        "Imagens",
        "Checklist Entrada Operacional",
        "Checklist Saida Operacional",
        "Notas Fiscais Transporte",
        "Checklist Veiculo Operacional",
        "Janelas",
        "Estoque Atual",
        "Transportes Terminal",
        "Checklist Normalizado",
        "Homologacao Expedire",
        "Requisitos AMB2026 Expedire",
        "Operadores Ativos",
        "Equipamentos",
        "Manutencoes",
        "Homologacoes",
        "Documentos",
        "Inspecoes",
        "Checklists Empilhadeiras",
        "Pecas Criticas",
        "Movimentacoes",
    }
)

# Telas-shell AMB 2026 (virtuais, padrao Estoque Atual)
from app.services.appsheet.amb_workspace import (  # noqa: E402
    AMB_SHELL_TABLES,
    MATERIAIS_EM_TRANSITO_TABLE,
)

NEON_OPERATIONAL_TABLES = NEON_OPERATIONAL_TABLES | AMB_SHELL_TABLES | frozenset(
    {
        MATERIAIS_EM_TRANSITO_TABLE,
        "Inventario Rotativo",
        "Reconciliacao SAP",
        "SAP Fiori Operacoes",
        "Equipamentos Indicadores",
        "Alertas Preventiva",
        "Pecas Criticas Alertas",
    }
)

ACTIVE_TERMINAL_TABLES = CADASTRO_TABLES | NEON_OPERATIONAL_TABLES

# Bases legadas ja unificadas no ERP. Continuam ativas para sync/lookups tecnicos
# de transportes, SAP e estoque, mas nao devem aparecer como cadastros navegaveis.
LEGACY_UNIFIED_TERMINAL_TABLES = frozenset(
    {
        "Clientes",
        "Transportadores",
        "Motoristas",
        "Veiculos",
        "Cavalos",
        "Carretas",
    }
)

# Tabelas de ligacao M:N: ativas no Neon, ocultas na navegacao/UI de listagem.
HIDDEN_INFRASTRUCTURE_TABLES = frozenset(
    {
        "Transportes do Lote",
        "Notas Fiscais do Lote",
    }
)
HIDDEN_LEGACY_VIEW_TABLES = HIDDEN_INFRASTRUCTURE_TABLES | LEGACY_UNIFIED_TERMINAL_TABLES


def is_active_terminal_table(table_name: str) -> bool:
    return table_name in ACTIVE_TERMINAL_TABLES


def is_hidden_infrastructure_table(table_name: str) -> bool:
    return table_name in HIDDEN_INFRASTRUCTURE_TABLES


def is_hidden_terminal_table(table_name: str) -> bool:
    return table_name in HIDDEN_LEGACY_VIEW_TABLES


def is_eliminated_terminal_table(table_name: str) -> bool:
    return not is_active_terminal_table(table_name)


def classify_terminal_table(table_name: str) -> str:
    if table_name in CADASTRO_TABLES:
        return "cadastro"
    if table_name in NEON_OPERATIONAL_TABLES:
        return "operacional_neon"
    return "inactive"


def can_sync_remote_table(table_name: str) -> bool:
    return table_name in ACTIVE_TERMINAL_TABLES
