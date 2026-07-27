"""Inventario rotativo AMB — fluxo minimo (ciclo → contagem → divergencia → plano).

Tabela virtual com persistencia local (cache), no padrao Estoque Atual.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import date
from typing import Any

INVENTARIO_ROTATIVO_TABLE = "Inventario Rotativo"

INVENTARIO_ROTATIVO_COLUMNS: tuple[str, ...] = (
    "RegistroId",
    "Ciclo",
    "Lote",
    "NF",
    "Cliente",
    "Material",
    "Localizacao",
    "PesoSistema",
    "PesoContado",
    "DivergenciaKg",
    "Status",
    "PlanoAcao",
    "Responsavel",
    "DataContagem",
    "Observacoes",
    "ReqAmb",
)

STATUS_ABERTO = "Aberto"
STATUS_CONTAGEM = "Em contagem"
STATUS_DIVERGENCIA = "Divergencia"
STATUS_ENCERRADO = "Encerrado"


def current_ciclo(today: date | None = None) -> str:
    day = today or date.today()
    return f"{day:%Y-%m}"


def build_inventario_rotativo_rows(
    row_provider: Callable[[str], list[dict[str, Any]]],
    *,
    today: date | None = None,
) -> list[dict[str, Any]]:
    """Gera linhas do ciclo corrente a partir do Estoque Atual, preservando contagens salvas."""
    ciclo = current_ciclo(today)
    estoque = row_provider("Estoque Atual")
    if not estoque:
        estoque = row_provider("Lotes Operacionais")

    saved = {
        _row_key(row): row
        for row in row_provider(INVENTARIO_ROTATIVO_TABLE)
        if str(row.get("Ciclo") or "").strip() == ciclo
    }

    rows: list[dict[str, Any]] = []
    for item in estoque:
        lote = str(
            item.get("Lote")
            or item.get("LoteOriginal")
            or item.get("SapRef")
            or ""
        ).strip()
        if not lote:
            continue
        peso_sistema = _as_float(
            item.get("Peso Atual")
            or item.get("PesoAtual")
            or item.get("Peso")
            or 0
        )
        registro_id = f"INV-{ciclo}-{lote}"
        base = {
            "RegistroId": registro_id,
            "Ciclo": ciclo,
            "Lote": lote,
            "NF": str(item.get("NF") or item.get("NFAtual") or "").strip(),
            "Cliente": str(
                item.get("Nome Cliente") or item.get("NomeCliente") or item.get("Cliente") or ""
            ).strip(),
            "Material": str(
                item.get("Material") or item.get("Produto") or item.get("Descricao Material") or ""
            ).strip(),
            "Localizacao": str(
                item.get("Localizacao Atual") or item.get("LocalizacaoAtual") or ""
            ).strip(),
            "PesoSistema": _fmt_weight(peso_sistema),
            "PesoContado": "",
            "DivergenciaKg": "",
            "Status": STATUS_ABERTO,
            "PlanoAcao": "",
            "Responsavel": "",
            "DataContagem": "",
            "Observacoes": "Ciclo mensal gerado automaticamente a partir do estoque.",
            "ReqAmb": "REQ-30,REQ-47",
        }
        previous = saved.get(_row_key(base))
        if previous:
            base = _merge_saved(base, previous)
        else:
            base = normalize_inventario_row(base)
        rows.append(base)

    if not rows:
        rows.append(
            normalize_inventario_row(
                {
                    "RegistroId": f"INV-{ciclo}-PLACEHOLDER",
                    "Ciclo": ciclo,
                    "Lote": "",
                    "NF": "",
                    "Cliente": "",
                    "Material": "",
                    "Localizacao": "",
                    "PesoSistema": "0",
                    "PesoContado": "",
                    "DivergenciaKg": "",
                    "Status": STATUS_ABERTO,
                    "PlanoAcao": "Aguardando lotes no Estoque Atual para iniciar contagens.",
                    "Responsavel": "Operacoes",
                    "DataContagem": "",
                    "Observacoes": "Fluxo minimo AMB: ciclo → contagem → divergencia → plano de acao.",
                    "ReqAmb": "REQ-30,REQ-47",
                }
            )
        )

    rows.sort(key=lambda row: (str(row.get("Status") or ""), str(row.get("Lote") or "")))
    return rows


def normalize_inventario_row(row: dict[str, Any]) -> dict[str, Any]:
    updated = {column: str(row.get(column) or "").strip() for column in INVENTARIO_ROTATIVO_COLUMNS}
    if not updated["Ciclo"]:
        updated["Ciclo"] = current_ciclo()
    if not updated["RegistroId"]:
        lote = updated["Lote"] or "SEM-LOTE"
        updated["RegistroId"] = f"INV-{updated['Ciclo']}-{lote}"

    sistema = _as_float(updated["PesoSistema"])
    contado_raw = updated["PesoContado"]
    if contado_raw == "":
        updated["DivergenciaKg"] = ""
        if updated["Status"] not in {STATUS_ENCERRADO, STATUS_DIVERGENCIA, STATUS_CONTAGEM}:
            updated["Status"] = STATUS_ABERTO
        return updated

    contado = _as_float(contado_raw)
    divergencia = round(contado - sistema, 3)
    updated["PesoSistema"] = _fmt_weight(sistema)
    updated["PesoContado"] = _fmt_weight(contado)
    updated["DivergenciaKg"] = _fmt_weight(divergencia)

    if updated["Status"] == STATUS_ENCERRADO:
        return updated
    if abs(divergencia) > 0.001:
        updated["Status"] = STATUS_DIVERGENCIA
    else:
        updated["Status"] = STATUS_CONTAGEM if contado_raw else STATUS_ABERTO
    return updated


def enforce_inventario_row(row: dict[str, Any]) -> dict[str, Any]:
    updated = normalize_inventario_row(row)
    divergencia = abs(_as_float(updated["DivergenciaKg"] or 0))
    if updated["Status"] == STATUS_ENCERRADO and divergencia > 0.001 and not updated["PlanoAcao"]:
        raise ValueError(
            "Inventario com divergencia nao pode ser encerrado sem PlanoAcao (REQ-30)."
        )
    if (
        updated["Status"] == STATUS_DIVERGENCIA
        and divergencia > 0.001
        and not updated["PlanoAcao"]
        and str(row.get("Status") or "").strip().casefold() in {"encerrado", "concluido", "concluído"}
    ):
        raise ValueError(
            "Divergencia exige PlanoAcao antes de concluir o item do inventario."
        )
    return updated


def _merge_saved(base: dict[str, Any], previous: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key in (
        "PesoContado",
        "DivergenciaKg",
        "Status",
        "PlanoAcao",
        "Responsavel",
        "DataContagem",
        "Observacoes",
    ):
        value = str(previous.get(key) or "").strip()
        if value:
            merged[key] = value
    # Sempre atualiza peso de sistema com o estoque corrente.
    return normalize_inventario_row(merged)


def _row_key(row: dict[str, Any]) -> str:
    return f"{str(row.get('Ciclo') or '').strip()}|{str(row.get('Lote') or '').strip()}"


def _as_float(value: Any) -> float:
    text = str(value or "").strip().replace(".", "").replace(",", ".")
    # Se veio com milhar BR (1.234,5) a troca acima quebra; tentar fallback simples:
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


def _fmt_weight(value: float) -> str:
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return f"{value:.3f}".rstrip("0").rstrip(".")
