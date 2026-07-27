"""Organizacao das tabelas ativas do Terminal Expedire em dominios."""

from __future__ import annotations

DOMAIN_ORDER: list[tuple[str, str]] = [
    ("coleta_terminal", "Coleta e Terminal"),
    ("estoque_lotes", "Estoque e Lotes"),
    ("frota_pessoas", "Frota e Pessoas"),
    ("equipamentos_governanca", "Equipamentos e Governanca"),
    ("janelas_programacao", "Janelas e Programação"),
    ("comercial_faturamento", "Comercial e Faturamento"),
    ("cadastros_referencias", "Cadastros e Referências"),
    ("integracoes", "Integrações e Dados"),
    ("relatorios", "Relatórios"),
]

_DOMAIN_LABELS = {domain_id: label for domain_id, label in DOMAIN_ORDER}

_TABLE_DOMAIN: dict[str, tuple[str, int]] = {
    # Coleta e Terminal
    "Transportes Terminal": ("coleta_terminal", 0),
    "Transportes": ("coleta_terminal", 0),
    "AgendamentoEventos": ("coleta_terminal", 1),
    "TransporteMotoristas": ("coleta_terminal", 1),
    "TransporteVeiculos": ("coleta_terminal", 1),
    "Notas Fiscais Transporte": ("coleta_terminal", 2),
    "Fotos Transporte": ("coleta_terminal", 3),
    "Checklist Normalizado": ("coleta_terminal", 26),
    "Checklist Entrada Operacional": ("coleta_terminal", 27),
    "Checklist Saida Operacional": ("coleta_terminal", 28),
    "Checklist Veiculo Operacional": ("coleta_terminal", 29),
    "Agendamentos": ("coleta_terminal", 1),
    "AgendamentosUsers": ("coleta_terminal", 20),
    "Documentos e Evidências Carretas": ("coleta_terminal", 9),
    "Documentos e Evidências Cavalos": ("coleta_terminal", 10),
    "Documentos e Evidências Motoristas": ("coleta_terminal", 11),
    "Localização": ("coleta_terminal", 18),
    "Áreas localizações": ("coleta_terminal", 21),
    "Endereços Localização": ("coleta_terminal", 22),
    "Lotes Verificação": ("coleta_terminal", 23),
    "Ocorrências": ("coleta_terminal", 24),
    "Romaneio": ("coleta_terminal", 25),
    # Estoque e Lotes
    "Estoque Atual": ("estoque_lotes", 1),
    "Eventos do Lote": ("estoque_lotes", 2),
    "Notas Fiscais": ("estoque_lotes", 3),
    "Lotes Operacionais": ("estoque_lotes", 4),
    "Notas Fiscais do Lote": ("estoque_lotes", 5),
    "Transportes do Lote": ("estoque_lotes", 6),
    "Imagens": ("estoque_lotes", 8),
    "Base de Lotes": ("estoque_lotes", 10),
    "Movimentações e Gestão de Estoque": ("estoque_lotes", 2),
    "Movimentações Internas": ("estoque_lotes", 3),
    "Lotes Movimentações Internas": ("estoque_lotes", 4),
    "Inventários Rotativos": ("estoque_lotes", 5),
    "Controle de Inventários": ("estoque_lotes", 6),
    "Quadras Inventário": ("estoque_lotes", 7),
    "Endereços de Estoque": ("estoque_lotes", 8),
    "Produtos": ("estoque_lotes", 9),
    "Status de Materiais": ("estoque_lotes", 10),
    "Prioridades Materiais": ("estoque_lotes", 11),
    "Análises de materiais": ("estoque_lotes", 12),
    "Reamostragem": ("estoque_lotes", 13),
    # Frota e Pessoas
    "Carretas": ("frota_pessoas", 1),
    "Veiculos": ("frota_pessoas", 1),
    "Cavalos": ("frota_pessoas", 2),
    "Motoristas": ("frota_pessoas", 3),
    "Motoristas Nephos": ("frota_pessoas", 4),
    "Motoristas User": ("frota_pessoas", 5),
    "Transportadores": ("frota_pessoas", 6),
    "Proprietários Nephos": ("frota_pessoas", 7),
    "Users": ("frota_pessoas", 8),
    "Operadores Ativos": ("frota_pessoas", 9),
    # Janelas e Programação
    "Gestão de Janelas": ("janelas_programacao", 2),
    "Janelas de carregamento": ("janelas_programacao", 3),
    "Janelas de Descarga": ("janelas_programacao", 4),
    "Horários Base": ("janelas_programacao", 5),
    "Programações": ("janelas_programacao", 6),
    "Programações AMJM": ("janelas_programacao", 7),
    "Dias da Semana": ("janelas_programacao", 20),
    "Dias Úteis": ("janelas_programacao", 21),
    # Equipamentos e Governanca
    "Equipamentos": ("equipamentos_governanca", 1),
    "Manutencoes": ("equipamentos_governanca", 2),
    "Homologacoes": ("equipamentos_governanca", 3),
    "Inspecoes": ("equipamentos_governanca", 4),
    "Checklists Empilhadeiras": ("equipamentos_governanca", 5),
    "Pecas Criticas": ("equipamentos_governanca", 6),
    "Documentos": ("equipamentos_governanca", 8),
    "Movimentacoes": ("equipamentos_governanca", 9),
    "Listas": ("equipamentos_governanca", 20),
    # Comercial e Faturamento
    "Clientes": ("comercial_faturamento", 1),
    "Contratos": ("comercial_faturamento", 2),
    "PDFContratos": ("comercial_faturamento", 3),
    "Faturamentos": ("comercial_faturamento", 4),
    "Faturamentos AG": ("comercial_faturamento", 5),
    "Tarifas": ("comercial_faturamento", 6),
    "Cheques": ("comercial_faturamento", 7),
    "Controle retorno AMJM": ("comercial_faturamento", 8),
    # Cadastros e Referências
    "Cadastros": ("cadastros_referencias", 1),
    "Tomadores": ("cadastros_referencias", 2),
    "Destinatários Emails": ("cadastros_referencias", 3),
    "Responsáveis ArcelorMittal": ("cadastros_referencias", 4),
    "Bases de Dados": ("cadastros_referencias", 5),
    "Homologacao Expedire": ("cadastros_referencias", 6),
    "Requisitos AMB2026 Expedire": ("cadastros_referencias", 7),
    # Integrações e Dados
    "Importação": ("integracoes", 1),
    "Trocade Dados": ("integracoes", 2),
    "XML Notas Fiscais": ("integracoes", 3),
    # Relatórios
    "Relatórios": ("relatorios", 1),
    "Relatórios 2": ("relatorios", 2),
}


def table_domain(table_name: str) -> tuple[str, str, int]:
    domain_id, priority = _TABLE_DOMAIN.get(table_name, ("integracoes", 99))
    return domain_id, _DOMAIN_LABELS.get(domain_id, "Integrações e Dados"), priority
