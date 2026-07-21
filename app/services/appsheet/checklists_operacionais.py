"""Definicoes canonicas dos checklists operacionais SIGOT."""

from __future__ import annotations

from dataclasses import dataclass

CHECKLIST_ENTRADA_TABLE = "Checklist Entrada Operacional"
CHECKLIST_SAIDA_TABLE = "Checklist Saida Operacional"
CHECKLIST_VEICULO_TABLE = "Checklist Veiculo Operacional"


@dataclass(frozen=True, slots=True)
class OperationalChecklistSpec:
    table_name: str
    key_column: str
    label: str
    checklist_type: str
    items: tuple[str, ...]
    critical_items: tuple[int, ...] = ()

    @property
    def item_columns(self) -> tuple[str, ...]:
        return tuple(f"Item{index:02d}" for index in range(1, len(self.items) + 1))

    @property
    def headers(self) -> tuple[str, ...]:
        return (
            self.key_column,
            "TransporteId",
            "DataHora",
            "Filial",
            "Responsavel",
            "Motorista",
            "PlacaCavalo",
            "PlacaCarreta",
            "Transportadora",
            "ResultadoGeral",
            *self.item_columns,
            "Pendencias",
            "AcaoReacao",
            "Observacoes",
            "FotosObrigatorias",
            "PDFArquivo",
            "Status",
        )


CHECKLIST_ENTRADA_ITEMS: tuple[str, ...] = (
    "Nota fiscal, pedido ou documento de recebimento conferido",
    "Transportadora, motorista e placas identificados",
    "Data e hora de chegada registradas",
    "Material inspecionado visualmente antes da descarga",
    "Lacres, etiquetas e identificacoes conferidos",
    "Quantidade, volume e peso comparados com documento",
    "Avarias, divergencias ou nao conformidades registradas",
    "Fotos obrigatorias anexadas quando houver divergencia",
    "Endereco ou area de destino definida",
    "Recebimento liberado pelo responsavel",
)

CHECKLIST_SAIDA_ITEMS: tuple[str, ...] = (
    "Transporte, destino e documentos fiscais conferidos",
    "Lotes separados correspondem ao transporte",
    "Quantidade, volume e peso conferidos antes do carregamento",
    "Integridade dos materiais verificada",
    "Carga posicionada e centralizada no veiculo",
    "Amarracao, cintas, catracas e travas verificadas",
    "Bercos, calcos, tampas ou protecoes aplicaveis conferidos",
    "Fotos finais da carga anexadas",
    "Horario de fim e liberacao registrados",
    "Expedicao liberada pelo responsavel",
)

CHECKLIST_VEICULO_ITEMS: tuple[str, ...] = (
    "Placas do cavalo e carreta conferidas",
    "Documentacao do veiculo e motorista conferida",
    "Pneus em condicoes seguras",
    "Freios e sistema de estacionamento em condicoes seguras",
    "Farois, lanternas e sinalizacao funcionando",
    "Carroceria limpa e sem contaminantes",
    "Assoalho, guardas e laterais sem dano critico",
    "Cintas, correntes, catracas e acessorios inspecionados",
    "Lonas, tampas ou protecoes disponiveis quando aplicavel",
    "EPI do motorista conferido",
    "Itens criticos bloqueantes tratados antes da operacao",
)

OPERATIONAL_CHECKLIST_SPECS: tuple[OperationalChecklistSpec, ...] = (
    OperationalChecklistSpec(
        table_name=CHECKLIST_ENTRADA_TABLE,
        key_column="ChecklistEntradaId",
        label="Checklist de entrada",
        checklist_type="Entrada",
        items=CHECKLIST_ENTRADA_ITEMS,
        critical_items=(1, 4, 7, 10),
    ),
    OperationalChecklistSpec(
        table_name=CHECKLIST_SAIDA_TABLE,
        key_column="ChecklistSaidaId",
        label="Checklist de saida",
        checklist_type="Saida",
        items=CHECKLIST_SAIDA_ITEMS,
        critical_items=(1, 2, 5, 6, 10),
    ),
    OperationalChecklistSpec(
        table_name=CHECKLIST_VEICULO_TABLE,
        key_column="ChecklistVeiculoId",
        label="Checklist de veiculo",
        checklist_type="Veiculo",
        items=CHECKLIST_VEICULO_ITEMS,
        critical_items=(2, 3, 4, 5, 8, 11),
    ),
)

OPERATIONAL_CHECKLIST_TABLES = frozenset(spec.table_name for spec in OPERATIONAL_CHECKLIST_SPECS)
OPERATIONAL_CHECKLIST_BY_TABLE = {spec.table_name: spec for spec in OPERATIONAL_CHECKLIST_SPECS}

