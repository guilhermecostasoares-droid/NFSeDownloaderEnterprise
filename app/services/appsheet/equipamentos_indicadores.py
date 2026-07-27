"""Indicadores de governanca de equipamentos (preventiva, MTBF/MTTR, pecas)."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from datetime import date, datetime
from typing import Any

EQUIPAMENTOS_INDICADORES_TABLE = "Equipamentos Indicadores"
ALERTAS_PREVENTIVA_TABLE = "Alertas Preventiva"
PECAS_CRITICAS_ALERTAS_TABLE = "Pecas Criticas Alertas"

EQUIPAMENTOS_INDICADORES_COLUMNS: tuple[str, ...] = (
    "EquipamentoId",
    "Codigo",
    "Descricao",
    "Status",
    "ProximaPreventiva",
    "DiasParaPreventiva",
    "AlertaPreventiva",
    "QtdOS",
    "MTBF_Dias",
    "MTTR_Horas",
    "PecasAbaixoMinimo",
    "ReqAmb",
)

ALERTAS_PREVENTIVA_COLUMNS: tuple[str, ...] = (
    "RegistroId",
    "EquipamentoId",
    "Codigo",
    "Descricao",
    "ProximaPreventiva",
    "DiasParaPreventiva",
    "Severidade",
    "StatusEquipamento",
    "AcaoRecomendada",
    "ReqAmb",
)

PECAS_ALERTAS_COLUMNS: tuple[str, ...] = (
    "RegistroId",
    "EquipamentoId",
    "CodigoPeca",
    "Descricao",
    "EstoqueAtual",
    "EstoqueMinimo",
    "PontoReposicao",
    "Deficit",
    "Fornecedor",
    "PrazoEntregaDias",
    "Status",
    "AcaoRecomendada",
    "ReqAmb",
)


def build_equipamentos_indicadores_rows(
    row_provider: Callable[[str], list[dict[str, Any]]],
    *,
    today: date | None = None,
) -> list[dict[str, Any]]:
    day = today or date.today()
    equipamentos = row_provider("Equipamentos")
    manutencoes = row_provider("Manutencoes")
    pecas = row_provider("Pecas Criticas")

    os_by_eq: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in manutencoes:
        eq = str(row.get("EquipamentoId") or "").strip()
        if eq:
            os_by_eq[eq].append(row)

    pecas_alerta_by_eq: dict[str, int] = defaultdict(int)
    for row in pecas:
        eq = str(row.get("EquipamentoId") or "").strip()
        if not eq:
            continue
        atual = _as_float(row.get("EstoqueAtual"))
        minimo = _as_float(row.get("EstoqueMinimo"))
        if atual < minimo:
            pecas_alerta_by_eq[eq] += 1

    rows: list[dict[str, Any]] = []
    for equipment in equipamentos:
        equipment_id = str(equipment.get("EquipamentoId") or "").strip()
        if not equipment_id:
            continue
        preventiva = _parse_date(equipment.get("ProximaPreventiva"))
        dias = (preventiva - day).days if preventiva else None
        alerta = _preventiva_label(dias)
        mtbf, mttr, qtd_os = _mtbf_mttr(os_by_eq.get(equipment_id, []), day)
        rows.append(
            {
                "EquipamentoId": equipment_id,
                "Codigo": str(equipment.get("Codigo") or "").strip(),
                "Descricao": str(equipment.get("Descricao") or "").strip(),
                "Status": str(equipment.get("Status") or "").strip(),
                "ProximaPreventiva": preventiva.isoformat() if preventiva else str(
                    equipment.get("ProximaPreventiva") or ""
                ).strip(),
                "DiasParaPreventiva": "" if dias is None else str(dias),
                "AlertaPreventiva": alerta,
                "QtdOS": str(qtd_os),
                "MTBF_Dias": "" if mtbf is None else f"{mtbf:.1f}",
                "MTTR_Horas": "" if mttr is None else f"{mttr:.1f}",
                "PecasAbaixoMinimo": str(pecas_alerta_by_eq.get(equipment_id, 0)),
                "ReqAmb": "REQ-14,REQ-15,REQ-16",
            }
        )
    rows.sort(key=lambda row: str(row.get("Codigo") or ""))
    return rows


def build_alertas_preventiva_rows(
    row_provider: Callable[[str], list[dict[str, Any]]],
    *,
    today: date | None = None,
    horizon_days: int = 30,
) -> list[dict[str, Any]]:
    day = today or date.today()
    rows: list[dict[str, Any]] = []
    for equipment in row_provider("Equipamentos"):
        equipment_id = str(equipment.get("EquipamentoId") or "").strip()
        if not equipment_id:
            continue
        preventiva = _parse_date(equipment.get("ProximaPreventiva"))
        if preventiva is None:
            continue
        dias = (preventiva - day).days
        if dias > horizon_days:
            continue
        if dias < 0:
            severidade = "VENCIDA"
            acao = "Interditar uso se critico e abrir OS preventiva imediatamente."
        elif dias <= 7:
            severidade = "CRITICA"
            acao = "Agendar preventiva nesta semana."
        else:
            severidade = "ATENCAO"
            acao = "Incluir no calendario de preventiva do mes."
        codigo = str(equipment.get("Codigo") or "").strip()
        rows.append(
            {
                "RegistroId": f"PREV-{equipment_id}",
                "EquipamentoId": equipment_id,
                "Codigo": codigo,
                "Descricao": str(equipment.get("Descricao") or "").strip(),
                "ProximaPreventiva": preventiva.isoformat(),
                "DiasParaPreventiva": str(dias),
                "Severidade": severidade,
                "StatusEquipamento": str(equipment.get("Status") or "").strip(),
                "AcaoRecomendada": acao,
                "ReqAmb": "REQ-15",
            }
        )
    order = {"VENCIDA": 0, "CRITICA": 1, "ATENCAO": 2}
    rows.sort(key=lambda row: (order.get(str(row.get("Severidade")), 9), int(row.get("DiasParaPreventiva") or 0)))
    return rows


def build_pecas_criticas_alertas_rows(
    row_provider: Callable[[str], list[dict[str, Any]]],
) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for index, peca in enumerate(row_provider("Pecas Criticas"), start=1):
        atual = _as_float(peca.get("EstoqueAtual"))
        minimo = _as_float(peca.get("EstoqueMinimo"))
        ponto = _as_float(peca.get("PontoReposicao"))
        threshold = minimo if minimo > 0 else ponto
        if threshold <= 0 or atual >= threshold:
            continue
        deficit = round(threshold - atual, 3)
        peca_id = str(peca.get("PecaId") or peca.get("CodigoPeca") or index).strip()
        rows.append(
            {
                "RegistroId": f"PEC-ALERT-{peca_id}",
                "EquipamentoId": str(peca.get("EquipamentoId") or "").strip(),
                "CodigoPeca": str(peca.get("CodigoPeca") or "").strip(),
                "Descricao": str(peca.get("Descricao") or "").strip(),
                "EstoqueAtual": _fmt(atual),
                "EstoqueMinimo": _fmt(minimo),
                "PontoReposicao": _fmt(ponto),
                "Deficit": _fmt(deficit),
                "Fornecedor": str(peca.get("Fornecedor") or "").strip(),
                "PrazoEntregaDias": str(peca.get("PrazoEntregaDias") or "").strip(),
                "Status": "Abaixo do minimo",
                "AcaoRecomendada": "Acionar reposicao e atualizar ponto de pedido.",
                "ReqAmb": "REQ-16",
            }
        )
    rows.sort(key=lambda row: float(row.get("Deficit") or 0), reverse=True)
    return rows


def _mtbf_mttr(manutencoes: list[dict[str, Any]], today: date) -> tuple[float | None, float | None, int]:
    if not manutencoes:
        return None, None, 0
    openings: list[date] = []
    durations_hours: list[float] = []
    for row in manutencoes:
        opened = _parse_date(row.get("DataAbertura"))
        closed = _parse_date(row.get("DataConclusao"))
        if opened:
            openings.append(opened)
        if opened and closed and closed >= opened:
            durations_hours.append((closed - opened).total_seconds() / 3600.0)
    qtd = len(openings)
    mttr = (sum(durations_hours) / len(durations_hours)) if durations_hours else None
    if qtd >= 2:
        openings_sorted = sorted(openings)
        gaps = [
            (openings_sorted[i] - openings_sorted[i - 1]).days
            for i in range(1, len(openings_sorted))
        ]
        mtbf = sum(gaps) / len(gaps) if gaps else None
    elif qtd == 1:
        mtbf = float((today - openings[0]).days)
    else:
        mtbf = None
    return mtbf, mttr, qtd


def _preventiva_label(dias: int | None) -> str:
    if dias is None:
        return "Sem data"
    if dias < 0:
        return "Vencida"
    if dias <= 7:
        return "Critica (<=7d)"
    if dias <= 30:
        return "Atencao (<=30d)"
    return "Ok"


def _parse_date(value: Any) -> date | None:
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value or "").strip()
    if not text:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d/%m/%Y %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.strptime(text[:19], fmt).date()
        except ValueError:
            continue
    return None


def _as_float(value: Any) -> float:
    raw = str(value or "").strip()
    if not raw:
        return 0.0
    try:
        if "," in raw and "." in raw:
            return float(raw.replace(".", "").replace(",", "."))
        if "," in raw:
            return float(raw.replace(",", "."))
        return float(raw)
    except ValueError:
        return 0.0


def _fmt(value: float) -> str:
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return f"{value:.3f}".rstrip("0").rstrip(".")
