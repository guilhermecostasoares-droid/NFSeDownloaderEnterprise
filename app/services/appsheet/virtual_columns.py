"""Colunas virtuais e formulas do Terminal compiladas em Python.

Fonte: regras operacionais do Terminal Expedire.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date, datetime
from typing import Any

from app.services.appsheet.schedule_service import parse_appsheet_datetime

RowProvider = Callable[[str], list[dict[str, Any]]]


def _as_date(value: Any) -> date | None:
    parsed = parse_appsheet_datetime(value)
    return parsed.date() if parsed else None


def _format_br_day(value: Any) -> str:
    day = _as_date(value)
    if day is None:
        return ""
    return f"{day.day}/{day.month}/{day.year}"


def _cliente_label(row: dict[str, Any]) -> str:
    """Espelha [Cliente][CLIENTE] — EnumList/Ref pode vir como texto direto."""
    raw = row.get("Cliente")
    if raw in (None, ""):
        return ""
    text = str(raw).strip().strip('"')
    # EnumList: "MUBEA , OUTRO" → primeiro rótulo
    if "," in text:
        text = text.split(",")[0].strip()
    return text


def compute_nome_cliente(row: dict[str, Any]) -> str:
    """App formula Nome Cliente:

    [Cliente][CLIENTE]&\" - \"&Day([Data de Carregamento])&\"/\"&Month(...)&\"/\"&YEAR(...)
    &\" à \"&Day([Data de entrega])&\"/\"&Month(...)&\"/\"&YEAR(...)
    """
    cliente = _cliente_label(row)
    start = _format_br_day(row.get("Data de Carregamento") or row.get("Data inicial"))
    end = _format_br_day(row.get("Data de entrega") or row.get("Data Final"))
    if cliente and start and end:
        return f"{cliente} - {start} à {end}"
    if cliente and start:
        return f"{cliente} - {start}"
    return str(row.get("Nome Cliente") or cliente or "").strip()


def _sum_related(
    related_rows: list[dict[str, Any]],
    column: str,
) -> float:
    total = 0.0
    for item in related_rows:
        raw = item.get(column)
        if raw in (None, ""):
            continue
        text = str(raw).strip().replace(" ", "")
        # Aceita 1234.56 ou 1.234,56 / 1234,56
        if "," in text and "." in text:
            text = text.replace(".", "").replace(",", ".")
        elif "," in text:
            text = text.replace(",", ".")
        try:
            total += float(text)
        except ValueError:
            continue
    return total


def compute_color(
    row: dict[str, Any],
    *,
    prioridades: list[dict[str, Any]] | None = None,
    agendamentos: list[dict[str, Any]] | None = None,
) -> str:
    """App formula Color (IFS Red/Green/Yellow)."""
    prioridades = prioridades or []
    agendamentos = agendamentos or []
    q_sep = _sum_related(prioridades, "Quantidade Separada")
    q_sol = _sum_related(prioridades, "Quantidade Solicitada")
    q_ate = _sum_related(prioridades, "Quantidade Atendida")
    if not agendamentos or q_sep < q_sol - 6000:
        return "Red"
    if q_sol <= q_ate + 5000:
        return "Green"
    if q_sol > q_ate + 5000:
        return "Yellow"
    existing = str(row.get("Color") or "").strip()
    return existing or "Yellow"


def compute_execution_status_and_color(
    *,
    requested: float,
    separated: float,
    shipped: float,
) -> tuple[str, str]:
    if requested <= 0:
        return "Sem quantidade solicitada", "Gray"
    if shipped >= requested:
        return "Expedido", "Green"
    if shipped > 0:
        return "Expedição parcial", "Blue"
    if separated >= requested:
        return "Separado aguardando expedição", "Yellow"
    if separated > 0:
        return "Separação parcial", "Orange"
    return "Pendente de separação", "Red"


def _match_programacao_key(row: dict[str, Any], programacao_key: str) -> bool:
    key = str(programacao_key or "").strip().lower()
    if not key:
        return False
    for field in ("Programação", "Programacao", "Chave", "_Id", "Row Id"):
        value = str(row.get(field) or "").strip().lower()
        if value and value == key:
            return True
    return False


def enrich_programacao_row(
    row: dict[str, Any],
    *,
    row_provider: RowProvider | None = None,
) -> dict[str, Any]:
    """Aplica aliases e App formulas virtuais em uma linha de Programações."""
    enriched = dict(row)

    # Data inicial / Data Final são virtuais espelhando as colunas da planilha
    if not enriched.get("Data inicial"):
        enriched["Data inicial"] = enriched.get("Data de Carregamento") or ""
    if not enriched.get("Data Final") and not enriched.get("Data final"):
        enriched["Data Final"] = enriched.get("Data de entrega") or ""

    chave = str(
        enriched.get("Chave")
        or enriched.get("_Id")
        or enriched.get("Row Id")
        or ""
    ).strip()

    prioridades: list[dict[str, Any]] = []
    agendamentos: list[dict[str, Any]] = []
    if row_provider and chave:
        try:
            prioridades = [
                item
                for item in (row_provider("Prioridades Materiais") or [])
                if _match_programacao_key(item, chave)
            ]
        except Exception:
            prioridades = []
        try:
            agendamentos = [
                item
                for item in (row_provider("Agendamentos") or [])
                if _match_programacao_key(item, chave)
                or str(item.get("Programação") or "").strip().lower() == chave.lower()
            ]
        except Exception:
            agendamentos = []

    if prioridades:
        requested = _sum_related(prioridades, "Quantidade Solicitada")
        separated = _sum_related(prioridades, "Quantidade Separada")
        enriched["Quantidade Total"] = requested
        enriched["Total Separado"] = separated
        total_expedido = _sum_related(prioridades, "Quantidade Expedida")
        shipped = total_expedido or _sum_related(
            prioridades,
            "Quantidade Atendida",
        )
        enriched["Total Expedido"] = shipped
        status, color = compute_execution_status_and_color(
            requested=requested,
            separated=separated,
            shipped=shipped,
        )
        enriched["Status Execução"] = status
        enriched["Cor Execução"] = color
        enriched["Situação"] = status
        enriched["Color"] = color
    elif not enriched.get("Color"):
        enriched["Color"] = compute_color(
            enriched,
            prioridades=[],
            agendamentos=agendamentos,
        )

    # Nome Cliente: sempre recalcula a partir das datas da planilha
    enriched["Nome Cliente"] = compute_nome_cliente(enriched)
    return enriched


def enrich_programacao_rows(
    rows: list[dict[str, Any]],
    *,
    row_provider: RowProvider | None = None,
) -> list[dict[str, Any]]:
    return [enrich_programacao_row(row, row_provider=row_provider) for row in rows]


def _truthy(value: Any) -> bool | None:
    """Yes/No AppSheet → True/False; None se em branco."""
    if value in (None, ""):
        return None
    text = str(value).strip().strip('"').lower()
    if text in {"t", "true", "y", "yes", "1", "sim"}:
        return True
    if text in {"f", "false", "n", "no", "0", "não", "nao"}:
        return False
    return None


def _digits(value: Any) -> str:
    return "".join(ch for ch in str(value or "") if ch.isdigit())


def _lookup_motorista(
    motorista_key: Any,
    *,
    row_provider: RowProvider | None,
) -> dict[str, Any] | None:
    if not row_provider or motorista_key in (None, ""):
        return None
    needle = _digits(motorista_key) or str(motorista_key).strip().lower()
    if not needle:
        return None
    try:
        rows = row_provider("Motoristas") or []
    except Exception:
        return None
    for row in rows:
        cpf = row.get("CPF")
        if _digits(cpf) == needle or str(cpf or "").strip().lower() == needle:
            return row
    return None


def _lookup_horario_hora(
    horario_key: Any,
    *,
    row_provider: RowProvider | None,
) -> str:
    if not row_provider or horario_key in (None, ""):
        return ""
    needle = str(horario_key).strip().lower()
    try:
        rows = row_provider("Horários Base") or []
    except Exception:
        rows = []
    for row in rows:
        for field in ("Row Id", "_Id", "Chave", "Hora"):
            if str(row.get(field) or "").strip().lower() == needle:
                return str(row.get("Hora") or "").strip()
    return ""


def _aprovacao_label(row: dict[str, Any]) -> str:
    flag = _truthy(row.get("Agendamento aprovado?"))
    if flag is None:
        return "Aguardando Aprovação"
    return "Aprovado" if flag else "Reprovado"


def compute_descarga_nome_motorista(
    row: dict[str, Any],
    *,
    motorista: dict[str, Any] | None = None,
) -> str:
    """App formula Nome Motorista (virtual Name)."""
    nome = str((motorista or {}).get("Nome") or "").strip()
    if not nome:
        # Sem lookup: usa trecho antes do primeiro " - " se já estiver formatado
        existing = str(row.get("Nome Motorista") or "").strip()
        nome = existing.split(" - ")[0].strip() if existing else ""
    if not nome:
        nome = str(row.get("Motorista") or "").strip()

    carreta2 = str(row.get("Carreta 2") or "").strip()
    carreta = carreta2 or str(row.get("Carreta 1") or "").strip()
    tipo = str(row.get("Tipo da carreta") or "").strip()
    aprovacao = _aprovacao_label(row)
    parts = [p for p in (nome.upper() if nome else "", carreta, tipo, aprovacao) if p]
    if len(parts) >= 2:
        return " - ".join(parts)
    return parts[0] if parts else ""


def compute_descarga_status_cor(row: dict[str, Any]) -> str:
    """App formula StatusCor (virtual Color)."""
    if row.get("Final Carregamento") not in (None, ""):
        return "Green"
    if row.get("Início Carregamento") not in (None, ""):
        return "White"
    if row.get("Hora Chegada") not in (None, ""):
        return "Black"
    if row.get("CampoLivre2") not in (None, ""):
        return "Orange"
    if row.get("CampoLivre1") not in (None, ""):
        return "Yellow"
    return "Red"


def compute_descarga_status_transporte(row: dict[str, Any]) -> str:
    """App formula Status do transporte."""
    if row.get("Final Carregamento") not in (None, ""):
        return "Descarga finalizada"
    if row.get("Início Carregamento") not in (None, ""):
        return "Descarregando"
    # Regra operacional de fechamento quando volumes e horario de chegada estao completos.
    # Sem related em memória, usa valor existente ou próximo passo da IFS
    if row.get("Hora Chegada") not in (None, ""):
        existing = str(row.get("Status do transporte") or "").strip()
        if existing.lower() == "coleta finalizada":
            return existing
        return "Disponível para descarga"
    if row.get("CampoLivre2") not in (None, ""):
        return "Aguardando Motorista"
    if row.get("CampoLivre1") not in (None, ""):
        return "Aguardando Agendamento"
    return "Aguardando Registro"


def compute_descarga_data_hora(row: dict[str, Any]) -> str:
    """App formula Data/Hora = CampoLivre2 ou CampoLivre1."""
    if row.get("CampoLivre2") not in (None, ""):
        return str(row.get("CampoLivre2"))
    if row.get("CampoLivre1") not in (None, ""):
        return str(row.get("CampoLivre1"))
    return str(row.get("Data/Hora") or "")


def compute_descarga_campo_livre2(
    row: dict[str, Any],
    *,
    row_provider: RowProvider | None = None,
) -> str:
    """App formula CampoLivre2 = [CampoLivre1]&\" \"&[Horário].[Hora]."""
    existing = str(row.get("CampoLivre2") or "").strip()
    if existing:
        return existing
    date_part = str(row.get("CampoLivre1") or "").strip()
    if not date_part:
        return ""
    hora = _lookup_horario_hora(row.get("Horário"), row_provider=row_provider)
    if not hora:
        return date_part
    # Evita duplicar se CampoLivre1 já tiver hora
    if ":" in date_part:
        return date_part
    return f"{date_part} {hora}".strip()


def enrich_descarga_row(
    row: dict[str, Any],
    *,
    row_provider: RowProvider | None = None,
) -> dict[str, Any]:
    """Aplica formulas virtuais da operacao de descarga."""
    enriched = dict(row)
    motorista = _lookup_motorista(enriched.get("Motorista"), row_provider=row_provider)

    campo2 = compute_descarga_campo_livre2(enriched, row_provider=row_provider)
    if campo2:
        enriched["CampoLivre2"] = campo2

    enriched["Data/Hora"] = compute_descarga_data_hora(enriched)
    enriched["StatusCor"] = compute_descarga_status_cor(enriched)
    enriched["Status do transporte"] = compute_descarga_status_transporte(enriched)
    enriched["Nome Motorista"] = compute_descarga_nome_motorista(
        enriched, motorista=motorista
    )

    if motorista and enriched.get("CNH Motorista") in (None, ""):
        cnh = motorista.get("CNH")
        if cnh not in (None, ""):
            enriched["CNH Motorista"] = cnh
    if motorista and enriched.get("Cavalo") in (None, ""):
        cavalo = motorista.get("Cavalo Atual")
        if cavalo not in (None, ""):
            enriched["Cavalo"] = cavalo
    if motorista and enriched.get("Carreta 1") in (None, ""):
        carreta = motorista.get("Carreta Atual")
        if carreta not in (None, ""):
            enriched["Carreta 1"] = carreta

    return enriched


def enrich_descarga_rows(
    rows: list[dict[str, Any]],
    *,
    row_provider: RowProvider | None = None,
) -> list[dict[str, Any]]:
    motorista_index: dict[str, dict[str, Any]] = {}
    if row_provider:
        try:
            for item in row_provider("Motoristas") or []:
                cpf = _digits(item.get("CPF")) or str(item.get("CPF") or "").strip().lower()
                if cpf:
                    motorista_index[cpf] = item
        except Exception:
            motorista_index = {}

    def provider(table_name: str) -> list[dict[str, Any]]:
        if table_name == "Motoristas" and motorista_index:
            return list(motorista_index.values())
        if row_provider:
            return row_provider(table_name) or []
        return []

    enriched: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        key = _digits(item.get("Motorista")) or str(item.get("Motorista") or "").strip().lower()
        motorista = motorista_index.get(key) if key else None
        if motorista is None and key:
            motorista = _lookup_motorista(item.get("Motorista"), row_provider=provider)
        # Inline enrich using cached motorista to avoid N scans
        campo2 = compute_descarga_campo_livre2(item, row_provider=provider)
        if campo2:
            item["CampoLivre2"] = campo2
        item["Data/Hora"] = compute_descarga_data_hora(item)
        item["StatusCor"] = compute_descarga_status_cor(item)
        item["Status do transporte"] = compute_descarga_status_transporte(item)
        item["Nome Motorista"] = compute_descarga_nome_motorista(item, motorista=motorista)
        if motorista and item.get("CNH Motorista") in (None, ""):
            cnh = motorista.get("CNH")
            if cnh not in (None, ""):
                item["CNH Motorista"] = cnh
        if motorista and item.get("Cavalo") in (None, ""):
            cavalo = motorista.get("Cavalo Atual")
            if cavalo not in (None, ""):
                item["Cavalo"] = cavalo
        if motorista and item.get("Carreta 1") in (None, ""):
            carreta = motorista.get("Carreta Atual")
            if carreta not in (None, ""):
                item["Carreta 1"] = carreta
        enriched.append(item)
    return enriched
