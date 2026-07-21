"""Checklist normalizado para consulta operacional SIGOT."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from app.services.appsheet.checklists_operacionais import OPERATIONAL_CHECKLIST_SPECS

CHECKLIST_NORMALIZADO_TABLE = "Checklist Normalizado"

CHECKLIST_NORMALIZADO_COLUMNS: tuple[str, ...] = (
    "ChecklistId",
    "Origem",
    "Tipo Checklist",
    "Transporte",
    "Data",
    "Responsavel",
    "Status",
    "Resultado",
    "Pendencias",
    "Observacao",
)

CHECKLIST_SOURCE_TABLES: tuple[tuple[str, str], ...] = (
    ("CheckList Carregamento", "Carregamento"),
    ("CheckList Carga", "Carga"),
    ("CheckList descarga", "Descarga"),
    ("CheckListUsina", "Usina"),
    ("CheckListTSG", "TSG"),
    *((spec.table_name, spec.checklist_type) for spec in OPERATIONAL_CHECKLIST_SPECS),
)


def build_checklist_normalizado_rows(
    row_provider: Callable[[str], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for table_name, checklist_type in CHECKLIST_SOURCE_TABLES:
        for row in row_provider(table_name):
            transporte = _first(
                row,
                "Transporte",
                "TransporteId",
                "Carregamento",
                "Transporte de Entrada",
                "TransporteEntrada",
            )
            checklist_id = _first(
                row,
                "ChecklistId",
                "ChecklistEntradaId",
                "ChecklistSaidaId",
                "ChecklistVeiculoId",
                "Chave",
                "Row ID",
                "Row Id",
                "_Id",
            )
            if not checklist_id and not transporte:
                continue
            status = _first(row, "Status", "Resultado", "Aprovado?", "ChecklistOk")
            rows.append(
                {
                    "ChecklistId": f"{table_name}:{checklist_id or transporte}",
                    "Origem": table_name,
                    "Tipo Checklist": checklist_type,
                    "Transporte": transporte,
                    "Data": _first(row, "Data", "Data Checklist", "Data da descarga", "_RowNumber"),
                    "Responsavel": _first(row, "Responsavel", "Responsável", "Operador", "Conferente"),
                    "Status": status,
                    "Resultado": _result(row, status),
                    "Pendencias": _pendencias(row),
                    "Observacao": _first(row, "Observacao", "Observações", "Observacoes", "Obs"),
                }
            )
    rows.sort(
        key=lambda item: (
            str(item.get("Transporte") or ""),
            str(item.get("Tipo Checklist") or ""),
            str(item.get("ChecklistId") or ""),
        )
    )
    return rows


def _result(row: dict[str, Any], status: Any) -> str:
    status_text = str(status or "").strip().lower()
    if status_text in {"sim", "ok", "aprovado", "aprovada", "concluido", "concluído"}:
        return "Conforme"
    if status_text in {"nao", "não", "reprovado", "reprovada", "pendente"}:
        return "Nao conforme"
    pendencias = _pendencias(row)
    if pendencias:
        return "Com pendencias"
    return str(status or "").strip()


def _pendencias(row: dict[str, Any]) -> str:
    pending: list[str] = []
    for key, value in row.items():
        text = str(value or "").strip().lower()
        if text in {"nao", "não", "reprovado", "reprovada", "pendente"}:
            pending.append(key)
    return "; ".join(pending[:8])


def _first(row: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        value = row.get(key)
        if value not in (None, ""):
            return value
    return ""
