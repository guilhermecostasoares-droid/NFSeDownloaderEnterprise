"""Validacao de homologacao do ciclo SIGOT no Expedire."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.services.appsheet.appsheet_views import APPSHEET_VIEWS
from app.services.appsheet.checklists_operacionais import OPERATIONAL_CHECKLIST_SPECS
from app.services.sigot_arcelormittal_standards import missing_sigot_views

HOMOLOGACAO_SIGOT_TABLE = "Homologacao SIGOT"

HOMOLOGACAO_SIGOT_COLUMNS: tuple[str, ...] = (
    "ItemId",
    "Frente",
    "Status",
    "Evidencia",
    "Pendencia",
    "Prioridade",
)


def build_homologacao_sigot_rows(
    row_provider: Callable[[str], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    available_views = {view.id for view in APPSHEET_VIEWS}
    missing_views = missing_sigot_views(available_views)
    checks = [
        _check(
            "views_obrigatorias",
            "Views obrigatorias SIGOT",
            not missing_views,
            f"{len(available_views)} views catalogadas",
            ", ".join(sorted(missing_views)),
            "P0",
        ),
        _count_check(
            "estoque_atual",
            "Estoque atual derivado",
            row_provider,
            "Estoque Atual",
            "Tabela virtual de saldo por lote",
            "P0",
        ),
        _count_check(
            "transportes_sigot",
            "Transportes unificados",
            row_provider,
            "Transportes SIGOT",
            "Agenda, descarga, fila, NFs, lotes e saidas",
            "P0",
        ),
        _count_check(
            "checklist_normalizado",
            "Checklist normalizado",
            row_provider,
            "Checklist Normalizado",
            "Checklists fora do sync inicial e em consulta sob demanda",
            "P1",
        ),
        _count_check(
            "devolucoes_sigot",
            "Devolucoes canonicas",
            row_provider,
            "Devolucoes SIGOT",
            "Workflow unificado de devolucao por lote/NF/transporte",
            "P1",
        ),
        _count_check(
            "requisitos_amb2026_sigot",
            "Requisitos AMB2026 incorporados",
            row_provider,
            "Requisitos AMB2026 SIGOT",
            "52 requisitos do checklist AMB2026 com status, prioridade e acao SIGOT",
            "P0",
            minimum_rows=52,
        ),
        _count_check(
            "equipamentos_homologacoes",
            "Homologacao de equipamentos",
            row_provider,
            "Homologacoes",
            "Fluxo de aprovacao, parecer, evidencia e re-homologacao",
            "P0",
        ),
        _count_check(
            "equipamentos_checklists_empilhadeiras",
            "Checklist diario de empilhadeiras",
            row_provider,
            "Checklists Empilhadeiras",
            "Checklist S/N/P/NA com PDF de arquivamento",
            "P0",
        ),
        _count_check(
            "equipamentos_pecas_criticas",
            "Pecas criticas de equipamentos",
            row_provider,
            "Pecas Criticas",
            "Estoque minimo, ponto de reposicao e fornecedor",
            "P1",
        ),
        *(
            _count_check(
                f"checklist_operacional_{spec.checklist_type.casefold()}",
                spec.label,
                row_provider,
                spec.table_name,
                "Formulario operacional com respostas S/N/P/NA e PDF de arquivamento",
                "P0",
            )
            for spec in OPERATIONAL_CHECKLIST_SPECS
        ),
    ]
    return checks


def _count_check(
    item_id: str,
    frente: str,
    row_provider: Callable[[str], list[dict[str, Any]]],
    table_name: str,
    evidence: str,
    priority: str,
    minimum_rows: int = 0,
) -> dict[str, Any]:
    try:
        rows = row_provider(table_name)
    except Exception as exc:
        return _check(item_id, frente, False, evidence, str(exc), priority)
    has_minimum = len(rows) >= minimum_rows
    pending = "" if has_minimum else f"Esperado no minimo {minimum_rows}; encontrado {len(rows)}"
    return _check(
        item_id,
        frente,
        has_minimum,
        f"{evidence}; {len(rows)} registros no cache/calculo",
        pending,
        priority,
    )


def _check(
    item_id: str,
    frente: str,
    ok: bool,
    evidencia: str,
    pendencia: str,
    prioridade: str,
) -> dict[str, Any]:
    return {
        "ItemId": item_id,
        "Frente": frente,
        "Status": "Aprovado" if ok else "Pendente",
        "Evidencia": evidencia,
        "Pendencia": pendencia,
        "Prioridade": prioridade,
    }
