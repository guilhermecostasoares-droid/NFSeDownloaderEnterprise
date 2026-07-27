"""Filtros de consulta no Neon para tabelas de alto volume.

Telas grandes nao devem carregar milhares de linhas e filtrar na UI.
O painel envia predicados; o repositorio Postgres aplica WHERE + LIMIT.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

# Tabelas (ou views) que consultam a fonte materializada com filtros no banco.
SERVER_SIDE_FILTER_TABLES: frozenset[str] = frozenset(
    {
        "Estoque Atual",
        "Lotes Operacionais",
        "Transportes",
        "Transportes Terminal",
        "Eventos do Lote",
        "Notas Fiscais Transporte",
        "Notas Fiscais",
        "Agendamentos",
        "Janelas",
    }
)

# View virtual -> tabela materializada usada na query.
QUERY_SOURCE_TABLE: dict[str, str] = {
    "Estoque Atual": "Lotes Operacionais",
    "Transportes Terminal": "Transportes",
}

DEFAULT_SERVER_LIMIT = 500
# Tamanho de pagina da UI (Consultar / Carregar mais).
UI_PAGE_SIZE = DEFAULT_SERVER_LIMIT
# Teto de seguranca absoluto (export/API ou muitas paginas acumuladas).
SAFETY_MAX_LIMIT = 50000


def is_server_side_filter_table(table_name: str) -> bool:
    return str(table_name or "").strip() in SERVER_SIDE_FILTER_TABLES


def query_source_table(table_name: str) -> str:
    name = str(table_name or "").strip()
    return QUERY_SOURCE_TABLE.get(name, name)


def normalize_query_limit(limit: int | None, *, table_name: str | None = None) -> int:
    """Normaliza o limite de linhas de uma consulta filtrada no Neon.

    Sempre pagina com DEFAULT_SERVER_LIMIT quando limit=None. O teto
    SAFETY_MAX_LIMIT so evita payloads descontrolados; a UI usa Carregar mais.
    """
    del table_name  # reservado para limites por tabela no futuro
    if limit is None:
        return DEFAULT_SERVER_LIMIT
    try:
        value = int(limit)
    except (TypeError, ValueError):
        return DEFAULT_SERVER_LIMIT
    return max(1, min(value, SAFETY_MAX_LIMIT))


def normalize_query_offset(offset: int | None) -> int:
    try:
        value = int(offset or 0)
    except (TypeError, ValueError):
        return 0
    return max(0, value)


def has_active_query_filters(filters: dict[str, Any] | None) -> bool:
    if not filters:
        return False
    for value in filters.values():
        if value in (None, "", [], {}):
            continue
        return True
    return False


def _as_date(value: Any) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text:
        return None
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d/%m/%Y %H:%M:%S"):
        try:
            return datetime.strptime(text[:19], fmt).date()
        except ValueError:
            continue
    return None


def _text(value: Any) -> str:
    return str(value or "").strip()


def _text_list(value: Any) -> list[str]:
    if value is None or value == "":
        return []
    if isinstance(value, str):
        text = value.strip()
        return [text] if text else []
    result: list[str] = []
    seen: set[str] = set()
    for item in value:
        text = str(item or "").strip()
        if not text:
            continue
        key = text.casefold()
        if key in seen:
            continue
        seen.add(key)
        result.append(text)
    return result


def _scalar_or_in(
    columns: tuple[str, ...],
    values: list[str],
    *,
    single_op: str,
) -> dict[str, Any] | None:
    """Um valor mantem o predicado escalar (eq/contains); varios viram 'in' (OR exato)."""
    if not values:
        return None
    if len(values) == 1:
        return {"op": single_op, "columns": columns, "value": values[0]}
    return {"op": "in", "columns": columns, "values": values}


def panel_filters_to_column_predicates(
    table_name: str,
    filters: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    """Converte selected_filters() do painel em predicados tipados.

    Cada predicado: {op, columns: tuple[str], value} ou {op: date_range, column, start, end}
    op: eq | in | contains | date_range | any_contains
    """
    name = str(table_name or "").strip()
    payload = dict(filters or {})
    preds: list[dict[str, Any]] = []

    if name in {"Estoque Atual", "Lotes Operacionais"}:
        if values := _text_list(payload.get("status_fiscal")):
            if pred := _scalar_or_in(
                ("StatusFiscal", "Status Fiscal"), values, single_op="eq"
            ):
                preds.append(pred)
        if values := _text_list(payload.get("status_operacional")):
            if pred := _scalar_or_in(
                ("StatusOperacional", "Status Operacional"), values, single_op="eq"
            ):
                preds.append(pred)
        if values := _text_list(payload.get("cliente")):
            if pred := _scalar_or_in(
                ("NomeCliente", "Nome Cliente", "Cliente"), values, single_op="contains"
            ):
                preds.append(pred)
        if values := _text_list(payload.get("material")):
            if pred := _scalar_or_in(("Material",), values, single_op="contains"):
                preds.append(pred)
        if values := _text_list(payload.get("descricao")):
            if pred := _scalar_or_in(
                ("DescricaoMaterial", "Descricao Material", "Descrição Material"),
                values,
                single_op="contains",
            ):
                preds.append(pred)
        if text := _text(payload.get("nf")):
            preds.append(
                {
                    "op": "contains",
                    "columns": ("NFAtual", "NF", "Numero NF"),
                    "value": text,
                }
            )
        start = _as_date(payload.get("recebimento_de"))
        end = _as_date(payload.get("recebimento_ate"))
        if start or end:
            preds.append(
                {
                    "op": "date_range",
                    "columns": ("DataRecebimento", "Data Recebimento"),
                    "start": start,
                    "end": end,
                }
            )
        start = _as_date(payload.get("expedicao_de"))
        end = _as_date(payload.get("expedicao_ate"))
        if start or end:
            preds.append(
                {
                    "op": "date_range",
                    "columns": ("DataExpedicao", "Data Expedicao"),
                    "start": start,
                    "end": end,
                }
            )
        return preds

    if name in {"Transportes", "Transportes Terminal"}:
        if text := _text(payload.get("transporte")):
            preds.append(
                {
                    "op": "any_contains",
                    "columns": ("TransporteId", "NumeroTransporte", "Transporte"),
                    "value": text,
                }
            )
        if values := _text_list(
            payload.get("tipo_operacao") or payload.get("operacoes")
        ):
            preds.append(
                {
                    "op": "in",
                    "columns": ("TipoOperacao", "Operacoes", "Operações"),
                    "values": values,
                }
            )
        if values := _text_list(payload.get("status")):
            preds.append(
                {
                    "op": "in",
                    "columns": ("Status", "Status Transporte"),
                    "values": values,
                }
            )
        if values := _text_list(payload.get("transportadora")):
            preds.append(
                {"op": "in", "columns": ("Transportadora",), "values": values}
            )
        if values := _text_list(payload.get("destino")):
            preds.append({"op": "in", "columns": ("Destino",), "values": values})
        if values := _text_list(payload.get("motorista")):
            preds.append(
                {
                    "op": "in",
                    "columns": (
                        "MotoristaId",
                        "MotoristaAtualId",
                        "Motorista",
                        "Nome Motorista",
                    ),
                    "values": values,
                }
            )
        start = _as_date(payload.get("data_de"))
        end = _as_date(payload.get("data_ate"))
        if start or end:
            preds.append(
                {
                    "op": "date_range",
                    "columns": ("DataPrevista", "Data prevista", "Data Prevista"),
                    "start": start,
                    "end": end,
                }
            )
        start = _as_date(payload.get("agendamento_de"))
        end = _as_date(payload.get("agendamento_ate"))
        if start or end:
            preds.append(
                {
                    "op": "date_range",
                    "columns": ("DataAgendamento", "Data Agendamento", "Data/Hora"),
                    "start": start,
                    "end": end,
                }
            )
        return preds

    if name == "Eventos do Lote":
        if text := _text(payload.get("lote")):
            preds.append(
                {"op": "any_contains", "columns": ("Lote", "SapRef"), "value": text}
            )
        if text := _text(payload.get("tipo_evento")):
            preds.append(
                {
                    "op": "eq",
                    "columns": ("Tipo Evento", "TipoEvento"),
                    "value": text,
                }
            )
        if text := _text(payload.get("status")):
            preds.append({"op": "eq", "columns": ("Status",), "value": text})
        if text := _text(payload.get("origem")):
            preds.append({"op": "eq", "columns": ("Origem",), "value": text})
        if text := _text(payload.get("transporte")):
            preds.append(
                {"op": "contains", "columns": ("Transporte", "TransporteId"), "value": text}
            )
        if text := _text(payload.get("localizacao")):
            preds.append(
                {
                    "op": "contains",
                    "columns": ("Localizacao", "Localização"),
                    "value": text,
                }
            )
        start = _as_date(payload.get("data_de"))
        end = _as_date(payload.get("data_ate"))
        if start or end:
            preds.append(
                {
                    "op": "date_range",
                    "columns": ("Data Evento", "DataEvento", "DataHora"),
                    "start": start,
                    "end": end,
                }
            )
        return preds

    if name in {"Notas Fiscais Transporte", "Notas Fiscais"}:
        if text := _text(payload.get("transporte") or payload.get("transporte_id")):
            preds.append(
                {"op": "contains", "columns": ("TransporteId", "Transporte"), "value": text}
            )
        if text := _text(payload.get("numero") or payload.get("nf")):
            preds.append(
                {"op": "contains", "columns": ("Numero", "NF", "NFAtual"), "value": text}
            )
        if text := _text(payload.get("status")):
            preds.append({"op": "eq", "columns": ("Status", "StatusFiscal"), "value": text})
        if text := _text(payload.get("chave") or payload.get("chave_acesso")):
            preds.append(
                {"op": "contains", "columns": ("ChaveAcesso", "Chave"), "value": text}
            )
        start = _as_date(payload.get("data_de"))
        end = _as_date(payload.get("data_ate"))
        if start or end:
            preds.append(
                {
                    "op": "date_range",
                    "columns": ("DataEmissao", "Data Recepcao", "DataEmissao"),
                    "start": start,
                    "end": end,
                }
            )
        return preds

    if name == "Agendamentos":
        if text := _text(payload.get("transporte")):
            preds.append(
                {
                    "op": "any_contains",
                    "columns": ("TransporteId", "Transporte", "NumeroTransporte"),
                    "value": text,
                }
            )
        if text := _text(payload.get("status")):
            preds.append({"op": "eq", "columns": ("Status",), "value": text})
        if text := _text(payload.get("tipo_operacao")):
            preds.append({"op": "eq", "columns": ("TipoOperacao",), "value": text})
        start = _as_date(payload.get("data_de"))
        end = _as_date(payload.get("data_ate"))
        if start or end:
            preds.append(
                {
                    "op": "date_range",
                    "columns": ("DataAgendada", "InicioPrevisto", "DataPrevista"),
                    "start": start,
                    "end": end,
                }
            )
        return preds

    if name == "Janelas":
        if text := _text(payload.get("status")):
            preds.append({"op": "eq", "columns": ("Status",), "value": text})
        if text := _text(payload.get("tipo_operacao")):
            preds.append({"op": "eq", "columns": ("TipoOperacao",), "value": text})
        if text := _text(payload.get("dia")):
            preds.append({"op": "eq", "columns": ("Dia",), "value": text})
        start = _as_date(payload.get("data_de"))
        end = _as_date(payload.get("data_ate"))
        if start or end:
            preds.append(
                {
                    "op": "date_range",
                    "columns": ("DataHora", "FimPrevisto", "Dia"),
                    "start": start,
                    "end": end,
                }
            )
        return preds

    # Fallback generico (AmbShell / cadastros grandes): campos comuns do painel generico.
    if text := _text(payload.get("status")):
        preds.append(
            {
                "op": "eq",
                "columns": (
                    "Status",
                    "StatusLocal",
                    "EstadoDecisao",
                    "StatusEquipamento",
                    "Status Cliente",
                    "XMLStatus",
                    "Severidade",
                    "Ativo",
                ),
                "value": text,
            }
        )
    if text := _text(payload.get("prioridade")):
        preds.append(
            {
                "op": "eq",
                "columns": ("Prioridade", "Criticidade", "Severidade"),
                "value": text,
            }
        )
    if text := _text(payload.get("responsavel")):
        preds.append(
            {
                "op": "contains",
                "columns": (
                    "Responsavel",
                    "Operador",
                    "Fornecedor",
                    "ProprietarioNome",
                    "EmitenteNome",
                    "Motorista",
                ),
                "value": text,
            }
        )
    if text := _text(payload.get("req") or payload.get("codigo")):
        preds.append(
            {
                "op": "any_contains",
                "columns": (
                    "ReqAmb",
                    "RequisitoId",
                    "Codigo",
                    "CodigoPeca",
                    "EquipamentoId",
                    "RegistroId",
                    "Numero",
                    "Placa",
                    "Lote",
                ),
                "value": text,
            }
        )
    if text := _text(payload.get("titulo") or payload.get("texto")):
        preds.append(
            {
                "op": "any_contains",
                "columns": (
                    "Titulo",
                    "Descricao",
                    "Nome",
                    "Frente",
                    "Material",
                    "Cliente",
                    "Categoria",
                    "TipoManutencao",
                    "Tipo",
                ),
                "value": text,
            }
        )
    start = _as_date(payload.get("data_de"))
    end = _as_date(payload.get("data_ate"))
    if start or end:
        preds.append(
            {
                "op": "date_range",
                "columns": (
                    "DataReferencia",
                    "DataHora",
                    "DataAbertura",
                    "DataEmissao",
                    "DataPrevista",
                ),
                "start": start,
                "end": end,
            }
        )
    return preds
