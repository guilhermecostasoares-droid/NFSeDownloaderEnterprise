"""Workspace AMB 2026: telas-shell no padrao Estoque Atual.

Tabelas virtuais pre-organizadas por categoria do checklist contratual.
Cada tela ja abre com filtro avancado e linhas-semente prontas para evolucao.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

COMMON_COLUMNS: tuple[str, ...] = (
    "RegistroId",
    "Titulo",
    "Status",
    "Prioridade",
    "Responsavel",
    "DataReferencia",
    "Evidencia",
    "Observacoes",
    "ReqAmb",
)


@dataclass(frozen=True, slots=True)
class AmbShellSpec:
    table_name: str
    view_id: str
    label: str
    icon: str
    category: str
    key_column: str = "RegistroId"
    columns: tuple[str, ...] = COMMON_COLUMNS
    display_columns: tuple[str, ...] = (
        "RegistroId",
        "Titulo",
        "Status",
        "Prioridade",
        "Responsavel",
        "DataReferencia",
        "ReqAmb",
    )
    seed_rows: tuple[dict[str, str], ...] = ()


def _seed(
    registro_id: str,
    titulo: str,
    *,
    status: str = "Em estruturacao",
    prioridade: str = "ALTA",
    responsavel: str = "Operacoes",
    data: str = "",
    evidencia: str = "Pendente de implantacao",
    observacoes: str = "Tela pre-organizada no padrao Estoque Atual.",
    req: str = "",
) -> dict[str, str]:
    return {
        "RegistroId": registro_id,
        "Titulo": titulo,
        "Status": status,
        "Prioridade": prioridade,
        "Responsavel": responsavel,
        "DataReferencia": data,
        "Evidencia": evidencia,
        "Observacoes": observacoes,
        "ReqAmb": req,
    }


AMB_SHELL_SPECS: tuple[AmbShellSpec, ...] = (
    # --- Sistema de Gestao da Qualidade ---
    AmbShellSpec(
        table_name="SGQ Certificacoes",
        view_id="sgq_certificacoes",
        label="Certificacoes e planos ISO",
        icon="SGQ",
        category="Sistema de Gestao da Qualidade",
        seed_rows=(
            _seed("SGQ-ISO-001", "ISO 9001 vigente ou plano formal", req="REQ-03", prioridade="CRITICA"),
            _seed("SGQ-ISO-002", "IATF / ISO 14001 / ISO 45001 (prioridade cadastro)", req="REQ-04", prioridade="N/A", status="N/A"),
            _seed("SGQ-POL-001", "Evidencias anuais de politicas AM", req="REQ-02", prioridade="MANTER", status="Monitorar"),
        ),
    ),
    AmbShellSpec(
        table_name="SGQ Evidencias",
        view_id="sgq_evidencias",
        label="Evidencias SGQ",
        icon="EVD",
        category="Sistema de Gestao da Qualidade",
        seed_rows=(
            _seed("SGQ-EV-001", "Repositorio de evidencias de auditoria", req="REQ-01,REQ-44", prioridade="ALTA"),
            _seed("SGQ-EV-002", "Aceite/derroga documental AMB", req="REQ-01", prioridade="CRITICA"),
        ),
    ),
    AmbShellSpec(
        table_name="SGQ Nao Conformidades",
        view_id="sgq_nao_conformidades",
        label="Nao conformidades SGQ",
        icon="NC",
        category="Sistema de Gestao da Qualidade",
        seed_rows=(
            _seed("SGQ-NC-001", "Registro de NC com causa raiz e prazo", req="REQ-50", prioridade="ALTA"),
        ),
    ),
    # --- Footprint ---
    AmbShellSpec(
        table_name="Footprint Cronograma",
        view_id="footprint_cronograma",
        label="Cronograma de implantacao",
        icon="FT1",
        category="Implantacao de novo armazem (Footprint)",
        seed_rows=(
            _seed("FP-CR-001", "Linha-base de fases, datas e recursos", req="REQ-06", status="N/A", prioridade="N/A"),
        ),
    ),
    AmbShellSpec(
        table_name="Footprint Milestones",
        view_id="footprint_milestones",
        label="Milestones e go-live",
        icon="FT2",
        category="Implantacao de novo armazem (Footprint)",
        seed_rows=(
            _seed("FP-MS-001", "Validacao de milestones e aceite AM", req="REQ-08,REQ-10", status="N/A", prioridade="N/A"),
        ),
    ),
    AmbShellSpec(
        table_name="Footprint Status Reports",
        view_id="footprint_status_reports",
        label="Status reports semanais",
        icon="FT3",
        category="Implantacao de novo armazem (Footprint)",
        seed_rows=(
            _seed("FP-SR-001", "Status report com evidencias e riscos", req="REQ-07", status="N/A", prioridade="N/A"),
        ),
    ),
    # --- SST ---
    AmbShellSpec(
        table_name="SST DDS",
        view_id="sst_dds",
        label="Dialogos de Seguranca (DDS)",
        icon="DDS",
        category="Saude e Seguranca",
        seed_rows=(
            _seed("SST-DDS-001", "Registro diario de DDS", req="REQ-21", prioridade="CRITICA"),
        ),
    ),
    AmbShellSpec(
        table_name="SST EPI",
        view_id="sst_epi",
        label="Gestao de EPI",
        icon="EPI",
        category="Saude e Seguranca",
        seed_rows=(
            _seed("SST-EPI-001", "Ficha individual de EPI (CA/validade)", req="REQ-19", prioridade="ALTA"),
            _seed("SST-EPI-002", "EPIs obrigatorios de patio", req="REQ-18", prioridade="MANTER", status="Monitorar"),
        ),
    ),
    AmbShellSpec(
        table_name="SST Ocorrencias",
        view_id="sst_ocorrencias",
        label="Ocorrencias e acidentes",
        icon="OCR",
        category="Saude e Seguranca",
        seed_rows=(
            _seed("SST-OC-001", "Fluxo de comunicacao imediata a GA AM", req="REQ-25", prioridade="ALTA"),
        ),
    ),
    AmbShellSpec(
        table_name="SST Inspecao Patio",
        view_id="sst_inspecao_patio",
        label="Inspecao diaria de patio",
        icon="PAT",
        category="Saude e Seguranca",
        seed_rows=(
            _seed("SST-IP-001", "Sinalizacao, piso, bercos e desvios", req="REQ-22,REQ-27", prioridade="ALTA"),
            _seed("SST-IP-002", "Regras de empilhamento FM/barras", req="REQ-23", prioridade="CRITICA"),
        ),
    ),
    AmbShellSpec(
        table_name="SST Treinamentos",
        view_id="sst_treinamentos",
        label="Treinamentos NR e aptidao",
        icon="TRN",
        category="Saude e Seguranca",
        seed_rows=(
            _seed("SST-TR-001", "Matriz de capacitacoes NR", req="REQ-20", prioridade="MANTER", status="Monitorar"),
        ),
    ),
    # --- Qualidade de Estocagem (complementos) ---
    AmbShellSpec(
        table_name="Classificacao PCE",
        view_id="classificacao_pce",
        label="Classificacao P/C/E",
        icon="PCE",
        category="Qualidade de Estocagem",
        seed_rows=(
            _seed("PCE-001", "Cadastro sistemico P/C/E por lote", req="REQ-26", prioridade="ALTA"),
        ),
    ),
    AmbShellSpec(
        table_name="Controle FIFO",
        view_id="controle_fifo",
        label="Controle FIFO",
        icon="FIFO",
        category="Qualidade de Estocagem",
        seed_rows=(
            _seed("FIFO-001", "Alertas de lote antigo e justificativa", req="REQ-29", prioridade="ALTA"),
        ),
    ),
    # --- Materiais em Transito / SAP / Indicadores: builders dedicados (Sprint 2) ---
    # --- SST continua acima; Metodologias SAP abaixo removidas do shell ---
    AmbShellSpec(
        table_name="KPIs Operacionais",
        view_id="kpis_operacionais",
        label="KPIs operacionais",
        icon="KPI",
        category="Gestao Operacional e Indicadores",
        seed_rows=(
            _seed("KPI-001", "Volumes, devolucoes, ocorrencias, manutencoes", req="REQ-42", prioridade="ALTA"),
        ),
    ),
    AmbShellSpec(
        table_name="Metas Producao",
        view_id="metas_producao",
        label="Metas de producao",
        icon="META",
        category="Gestao Operacional e Indicadores",
        seed_rows=(
            _seed("META-001", "Meta x realizado por equipe/equipamento", req="REQ-41", prioridade="ALTA"),
        ),
    ),
    AmbShellSpec(
        table_name="Bom Dia Operacional",
        view_id="bom_dia_operacional",
        label="Bom dia operacional",
        icon="BOM",
        category="Gestao Operacional e Indicadores",
        seed_rows=(
            _seed("BOM-001", "Ata diaria de alinhamento", req="REQ-43", prioridade="CRITICA"),
        ),
    ),
    AmbShellSpec(
        table_name="Avaliacao Mensal AMB",
        view_id="avaliacao_mensal_amb",
        label="Avaliacao mensal 100 pts",
        icon="AUD",
        category="Gestao Operacional e Indicadores",
        seed_rows=(
            _seed("AUD-001", "Scorecard mensal por pilares AMB", req="REQ-44 a REQ-50", prioridade="ALTA"),
        ),
    ),
    AmbShellSpec(
        table_name="Reclamacoes RO",
        view_id="reclamacoes_ro",
        label="Reclamacoes / RO",
        icon="RO",
        category="Gestao Operacional e Indicadores",
        seed_rows=(
            _seed("RO-001", "Registro unificado de RO com causa raiz", req="REQ-50", prioridade="ALTA"),
        ),
    ),
)

AMB_SHELL_BY_TABLE = {spec.table_name: spec for spec in AMB_SHELL_SPECS}
AMB_SHELL_TABLES = frozenset(AMB_SHELL_BY_TABLE)
AMB_SHELL_VIEW_IDS = frozenset(spec.view_id for spec in AMB_SHELL_SPECS)

MATERIAIS_EM_TRANSITO_TABLE = "Materiais em Transito"
MATERIAIS_EM_TRANSITO_COLUMNS: tuple[str, ...] = (
    "TransporteId",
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
    "Tempo Esperado",
    "Divergencia",
    "Responsavel Acionamento",
    "ReqAmb",
)


def build_amb_shell_rows(table_name: str) -> list[dict[str, Any]]:
    spec = AMB_SHELL_BY_TABLE.get(table_name)
    if spec is None:
        return []
    rows = [dict(row) for row in spec.seed_rows]
    rows.sort(key=lambda row: str(row.get("RegistroId") or ""))
    return rows


def build_materiais_em_transito_rows(
    row_provider: Callable[[str], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    """Painel derivado (padrao Estoque Atual) a partir de transportes ativos."""
    transports = row_provider("Transportes")
    invoices = row_provider("Notas Fiscais Transporte")
    invoices_by_transport: dict[str, list[dict[str, Any]]] = {}
    for invoice in invoices:
        key = str(
            invoice.get("TransporteId")
            or invoice.get("Transporte")
            or invoice.get("NumeroTransporte")
            or ""
        ).strip()
        if key:
            invoices_by_transport.setdefault(key, []).append(invoice)

    rows: list[dict[str, Any]] = []
    for transport in transports:
        status = str(transport.get("Status") or "").strip()
        status_cf = status.casefold()
        if any(
            token in status_cf
            for token in ("expedido", "finalizado", "cancelado", "concluido", "concluído")
        ):
            continue
        transport_id = str(
            transport.get("TransporteId")
            or transport.get("NumeroTransporte")
            or transport.get("Transporte")
            or ""
        ).strip()
        if not transport_id:
            continue
        related = invoices_by_transport.get(transport_id, [])
        plates = " / ".join(
            part
            for part in (
                str(transport.get("VeiculoCavaloId") or transport.get("Cavalo") or "").strip(),
                str(transport.get("VeiculoCarreta1Id") or transport.get("Carreta 1") or transport.get("Carreta") or "").strip(),
            )
            if part
        )
        rows.append(
            {
                "TransporteId": transport_id,
                "NumeroTransporte": str(
                    transport.get("NumeroTransporte") or transport.get("Transporte") or transport_id
                ).strip(),
                "Status": status,
                "Origem": str(transport.get("Origem") or transport.get("EmitenteNome") or "").strip(),
                "Destino": str(transport.get("Destino") or transport.get("DestinatarioNome") or "").strip(),
                "Motorista": str(
                    transport.get("MotoristaId") or transport.get("Nome Motorista") or transport.get("Motorista") or ""
                ).strip(),
                "Transportadora": str(
                    transport.get("Transportadora") or transport.get("__display__Transportadora") or ""
                ).strip(),
                "Placas": plates,
                "Qtd NFs": str(len(related)),
                "Peso Previsto": str(transport.get("PesoPrevisto") or transport.get("Peso") or "").strip(),
                "Data Prevista": str(
                    transport.get("DataPrevista") or transport.get("DataAgendamento") or transport.get("Data/Hora") or ""
                ).strip(),
                "Tempo Esperado": "",
                "Divergencia": "",
                "Responsavel Acionamento": str(
                    transport.get("ConferenteId") or transport.get("OperadorId") or ""
                ).strip(),
                "ReqAmb": "REQ-36,REQ-37",
            }
        )
    rows.sort(key=lambda row: str(row.get("Data Prevista") or ""), reverse=True)
    return rows
