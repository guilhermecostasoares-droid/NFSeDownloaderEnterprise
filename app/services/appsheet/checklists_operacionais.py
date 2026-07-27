"""Definicoes canonicas dos checklists operacionais Expedire.

Itens alinhados aos relatorios TSG de Descarga e Carregamento em uso no terminal
(checklist de material, requisitos de veiculo/EPI e liberacao de carga).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

CHECKLIST_ENTRADA_TABLE = "Checklist Entrada Operacional"
CHECKLIST_SAIDA_TABLE = "Checklist Saida Operacional"
CHECKLIST_VEICULO_TABLE = "Checklist Veiculo Operacional"

APPROVED_ANSWERS = frozenset({"s", "sim", "aprovado", "ok", "x"})
REJECTED_ANSWERS = frozenset({"n", "nao", "não", "reprovado", "nok"})
PARTIAL_ANSWERS = frozenset({"p", "parcial"})
NA_ANSWERS = frozenset({"na", "n/a", "nao se aplica", "não se aplica"})

REQUIRED_HEADER_FIELDS: tuple[str, ...] = (
    "TransporteId",
    "DataHora",
    "Responsavel",
    "Motorista",
    "PlacaCavalo",
)

LIBERATION_STATUS_HINTS = frozenset(
    {
        "liberado",
        "liberacao",
        "liberação",
        "expedido",
        "finalizado",
        "concluido",
        "concluído",
        "saida liberada",
        "saída liberada",
        "carregamento concluido",
        "carregamento concluído",
        "descarga concluida",
        "descarga concluída",
    }
)


@dataclass(frozen=True, slots=True)
class OperationalChecklistSpec:
    table_name: str
    key_column: str
    label: str
    checklist_type: str
    items: tuple[str, ...]
    critical_items: tuple[int, ...] = ()
    requires_photos: bool = True
    gate_operations: tuple[str, ...] = ()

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


# Relatorio de Descarga — requisitos minimos de material + cabecalho operacional.
CHECKLIST_ENTRADA_ITEMS: tuple[str, ...] = (
    "Notas fiscais conferidas (numero, material, peso)",
    "Motorista, CPF/CNH, placas e transportadora identificados",
    "Responsavel pela recepcao e horario registrados",
    "Rolos/tarugos livres de avarias ou irregularidades (amassado, amarracao quebrada, sujeira)",
    "Material destinado ao(s) cliente(s) descrito(s) nas notas fiscais",
    "Etiquetas e lacres intactos, legiveis e devidamente fixados",
    "Lotes conferidos e divergencias/NC registradas quando houver",
    "Fotos obrigatorias anexadas (geral e detalhe de NC, se houver)",
    "Horario de inicio e fim da descarga registrados",
    "Recebimento liberado pelo responsavel/conferente",
)

# Relatorio de Carregamento — secao 6 (liberacao do material) + liberacao do veiculo.
CHECKLIST_SAIDA_ITEMS: tuple[str, ...] = (
    "Rolos livres de avarias ou irregularidades (amassado, amarracao quebrada, sujeira)",
    "Rolos devidamente identificados (etiquetas e lacres intactos, legiveis e fixados)",
    "Todos os rolos carregados destinam-se ao(s) cliente(s) das notas fiscais",
    "Carga finalizada com protecoes entre os rolos (madeira, borracha, etc.)",
    "Carga devidamente amarrada e travada (cintas com etiqueta NBR 15883, cabos, etc.)",
    "Lotes conferidos (OK) e quantidade dentro da capacidade do veiculo",
    "Fotos finais da carga anexadas antes da liberacao",
    "Horarios de chegada, inicio, fim e liberacao registrados",
    "Conferente/operador/motorista identificados com ciencia da formacao da carga",
    "Veiculo liberado para realizacao da viagem",
)

# Relatorio de Carregamento — secoes 3 (requisitos minimos) e 4 (EPI/EPC + etilometro).
CHECKLIST_VEICULO_ITEMS: tuple[str, ...] = (
    "Catracas",
    "Cintas",
    "Bastao de aperto",
    "Conferencia de tampas",
    "Limpeza da carroceria",
    "Gancho",
    "Gancho centralizado",
    "Berco",
    "Condicoes gerais dos pneus",
    "Condicoes gerais do cavalo mecanico",
    "Capacete com jugular em uso correto",
    "Botina em uso correto",
    "Calco de rodas disponivel/em uso",
    "Oculos de protecao em uso correto",
    "Colete refletivo em uso correto",
    "Protetor auricular em uso correto",
    "Etilometro apresentado com resultado aceitavel (ex.: 0,00)",
)

OPERATIONAL_CHECKLIST_SPECS: tuple[OperationalChecklistSpec, ...] = (
    OperationalChecklistSpec(
        table_name=CHECKLIST_ENTRADA_TABLE,
        key_column="ChecklistEntradaId",
        label="Checklist de entrada (descarga)",
        checklist_type="Entrada",
        items=CHECKLIST_ENTRADA_ITEMS,
        critical_items=(1, 2, 4, 5, 6, 10),
        requires_photos=True,
        gate_operations=("Descarga",),
    ),
    OperationalChecklistSpec(
        table_name=CHECKLIST_SAIDA_TABLE,
        key_column="ChecklistSaidaId",
        label="Checklist de saida (carregamento)",
        checklist_type="Saida",
        items=CHECKLIST_SAIDA_ITEMS,
        critical_items=(1, 2, 3, 4, 5, 6, 7, 10),
        requires_photos=True,
        gate_operations=("Carregamento",),
    ),
    OperationalChecklistSpec(
        table_name=CHECKLIST_VEICULO_TABLE,
        key_column="ChecklistVeiculoId",
        label="Checklist de veiculo / EPI",
        checklist_type="Veiculo",
        items=CHECKLIST_VEICULO_ITEMS,
        critical_items=(1, 2, 5, 8, 9, 10, 11, 12, 14, 15, 17),
        requires_photos=False,
        gate_operations=("Carregamento",),
    ),
)

OPERATIONAL_CHECKLIST_TABLES = frozenset(spec.table_name for spec in OPERATIONAL_CHECKLIST_SPECS)
OPERATIONAL_CHECKLIST_BY_TABLE = {spec.table_name: spec for spec in OPERATIONAL_CHECKLIST_SPECS}


def normalize_checklist_answer(value: Any) -> str:
    text = str(value or "").strip().casefold()
    if not text:
        return ""
    if text in APPROVED_ANSWERS:
        return "S"
    if text in REJECTED_ANSWERS:
        return "N"
    if text in PARTIAL_ANSWERS:
        return "P"
    if text in NA_ANSWERS:
        return "NA"
    return text.upper()


def is_approved_answer(value: Any) -> bool:
    return normalize_checklist_answer(value) == "S"


def is_rejected_answer(value: Any) -> bool:
    return normalize_checklist_answer(value) == "N"


def _filled(value: Any) -> bool:
    return bool(str(value or "").strip())


def evaluate_operational_checklist(
    table_name: str,
    row: dict[str, Any],
) -> dict[str, Any]:
    """Avalia preenchimento e itens criticos; nao lanca excecao."""
    spec = OPERATIONAL_CHECKLIST_BY_TABLE.get(table_name)
    if spec is None:
        return {
            "ok": True,
            "blocking": False,
            "missing_fields": [],
            "unanswered_items": [],
            "failed_critical_items": [],
            "photos_ok": True,
            "resultado": str(row.get("ResultadoGeral") or "").strip(),
            "messages": [],
        }

    missing_fields = [field for field in REQUIRED_HEADER_FIELDS if not _filled(row.get(field))]
    unanswered_items: list[str] = []
    failed_critical_items: list[str] = []
    for index, label in enumerate(spec.items, start=1):
        column = f"Item{index:02d}"
        answer = normalize_checklist_answer(row.get(column))
        if not answer:
            unanswered_items.append(f"{index}. {label}")
            continue
        if index in spec.critical_items and answer != "S":
            failed_critical_items.append(f"{index}. {label} = {answer}")

    photos_raw = str(row.get("FotosObrigatorias") or "").strip()
    photos_norm = photos_raw.casefold()
    photos_ok = True
    if spec.requires_photos:
        photos_ok = photos_norm in {"sim", "s"} or (
            photos_norm in {"nao se aplica", "não se aplica", "na"}
            and not failed_critical_items
            and not any(is_rejected_answer(row.get(f"Item{i:02d}")) for i in range(1, len(spec.items) + 1))
        )

    messages: list[str] = []
    if missing_fields:
        messages.append(f"Campos obrigatorios ausentes: {', '.join(missing_fields)}.")
    if unanswered_items:
        messages.append(
            "Itens sem resposta: " + "; ".join(unanswered_items[:6])
            + ("..." if len(unanswered_items) > 6 else "")
            + "."
        )
    if failed_critical_items:
        messages.append(
            "Itens criticos nao aprovados (bloqueiam liberacao): "
            + "; ".join(failed_critical_items[:6])
            + ("..." if len(failed_critical_items) > 6 else "")
            + "."
        )
    if spec.requires_photos and not photos_ok:
        messages.append(
            "Fotos obrigatorias nao confirmadas (informe 'Sim' em FotosObrigatorias)."
        )

    has_defects = bool(missing_fields or unanswered_items or failed_critical_items or not photos_ok)
    resultado = str(row.get("ResultadoGeral") or "").strip()
    if has_defects and failed_critical_items:
        resultado = "Reprovado"
    elif has_defects:
        resultado = resultado or "Parcial"
    elif not resultado:
        resultado = "Aprovado"

    return {
        "ok": not has_defects,
        "blocking": has_defects,
        "missing_fields": missing_fields,
        "unanswered_items": unanswered_items,
        "failed_critical_items": failed_critical_items,
        "photos_ok": photos_ok,
        "resultado": resultado,
        "messages": messages,
        "spec": spec,
    }


def enforce_operational_checklist_row(
    table_name: str,
    row: dict[str, Any],
    *,
    require_completion: bool | None = None,
) -> dict[str, Any]:
    """Normaliza o registro e bloqueia conclusao/aprovacao sem cumprimento."""
    if table_name not in OPERATIONAL_CHECKLIST_BY_TABLE:
        return dict(row)

    updated = dict(row)
    spec = OPERATIONAL_CHECKLIST_BY_TABLE[table_name]
    for index in range(1, len(spec.items) + 1):
        column = f"Item{index:02d}"
        if column in updated:
            normalized = normalize_checklist_answer(updated.get(column))
            updated[column] = normalized

    evaluation = evaluate_operational_checklist(table_name, updated)
    status = str(updated.get("Status") or "").strip().casefold()
    resultado = str(updated.get("ResultadoGeral") or "").strip().casefold()
    completing = status in {"concluido", "concluído", "arquivado"} or resultado in {
        "aprovado",
        "liberado",
    }
    if require_completion is None:
        require_completion = completing

    if evaluation["blocking"]:
        updated["ResultadoGeral"] = evaluation["resultado"]
        if failed := evaluation["failed_critical_items"]:
            pendencias = str(updated.get("Pendencias") or "").strip()
            note = "Criticos reprovados: " + "; ".join(failed[:4])
            if note not in pendencias:
                updated["Pendencias"] = f"{pendencias} | {note}".strip(" |")
        if require_completion:
            raise ValueError(
                f"{spec.label} bloqueado: " + " ".join(evaluation["messages"])
            )
        if status in {"concluido", "concluído"}:
            updated["Status"] = "Aberto"
        return updated

    updated["ResultadoGeral"] = "Aprovado"
    if not str(updated.get("Status") or "").strip():
        updated["Status"] = "Concluido"
    return updated


def is_liberation_status(status: Any) -> bool:
    text = str(status or "").strip().casefold()
    if not text:
        return False
    if text in LIBERATION_STATUS_HINTS:
        return True
    return any(hint in text for hint in ("liberad", "expedido", "finaliz", "conclu"))


def required_checklists_for_operation(operation: str) -> tuple[OperationalChecklistSpec, ...]:
    op = str(operation or "").strip().casefold()
    if "carreg" in op or "saida" in op or "saída" in op:
        target = "Carregamento"
    elif "descarg" in op or "entrada" in op or "receb" in op:
        target = "Descarga"
    else:
        return OPERATIONAL_CHECKLIST_SPECS
    return tuple(spec for spec in OPERATIONAL_CHECKLIST_SPECS if target in spec.gate_operations)


def assert_transport_checklists_allow_liberation(
    *,
    operation: str,
    checklist_rows_by_table: dict[str, list[dict[str, Any]]],
) -> None:
    """Bloqueia liberacao do transporte se checklists obrigatorios falharem."""
    required = required_checklists_for_operation(operation)
    errors: list[str] = []
    for spec in required:
        rows = checklist_rows_by_table.get(spec.table_name) or []
        if not rows:
            errors.append(f"{spec.label} ausente para o transporte.")
            continue
        latest = rows[-1]
        evaluation = evaluate_operational_checklist(spec.table_name, latest)
        if evaluation["blocking"] or not evaluation["ok"]:
            detail = " ".join(evaluation["messages"]) or "nao conforme."
            errors.append(f"{spec.label}: {detail}")
            continue
        status = str(latest.get("Status") or "").strip().casefold()
        resultado = str(latest.get("ResultadoGeral") or "").strip().casefold()
        if resultado != "aprovado" and status not in {"concluido", "concluído", "arquivado"}:
            errors.append(f"{spec.label} ainda nao concluido/aprovado.")
    if errors:
        raise ValueError(
            "Liberacao bloqueada pelos checklists operacionais (modelo Descarga/Carregamento TSG): "
            + " | ".join(errors)
        )
