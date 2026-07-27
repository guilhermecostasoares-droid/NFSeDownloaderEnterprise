"""Catalogo historico de planilhas do Terminal e mapeamento aba para tabela."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

# IDs fornecidos pelo usuário (fonte da verdade do Terminal).
TERMINAL_SPREADSHEET_IDS: tuple[str, ...] = (
    "1FCRROyuuju0dBzLbpP5gjgNKwOTJdL2vGN4x6sFKpMs",
    "1CXwWUB--Tw9hma6fJVKEVHYLdtwklBM2nboes77Yth8",  # Movimentações
    "1Hh2akXb9RRm3pDhSkPbr30K7CLdCMsBYX3BTbNPcLqM",  # Base / cadastros
    "1JzcQNJTEgm6AmjX3t1u-zd2YLccWiJIZKs2UAEsGu1c",
    "1xcRbRIcufUbTy1Znj6mfvT8fPliKgUtxiFXZPDcRlxE",  # Estoque
    "1oMHLx5KviN2QTveC5zy4ZIl_fxUI9GqjgIGphJ6B3Tg",
)

SPREADSHEET_LABELS: dict[str, str] = {
    "1CXwWUB--Tw9hma6fJVKEVHYLdtwklBM2nboes77Yth8": "BaseDeDadosAppTSGJML - Movimentações",
    "1Hh2akXb9RRm3pDhSkPbr30K7CLdCMsBYX3BTbNPcLqM": "BaseDeDadosAppTSGJML",
    "1xcRbRIcufUbTy1Znj6mfvT8fPliKgUtxiFXZPDcRlxE": "BaseDeDadosAppTSGJML-Estoque",
}

# Titulo da aba no Sheets para nome da tabela no manifesto Terminal.
SHEET_NAME_ALIASES: dict[str, str] = {
    "Janelas de Carregamento": "Janelas de carregamento",
    "Usuários": "Users",
}

_DATA_FILE = Path(__file__).with_name("data") / "terminal_table_sheets.json"


def _load_static_table_sheets() -> dict[str, dict[str, str]]:
    if not _DATA_FILE.exists():
        return {}
    raw = json.loads(_DATA_FILE.read_text(encoding="utf-8"))
    return {str(key): dict(value) for key, value in raw.items()}


STATIC_TABLE_SHEETS: dict[str, dict[str, str]] = _load_static_table_sheets()


def merge_table_sheets(
    overrides: dict[str, Any] | None = None,
    spreadsheet_id_aliases: dict[str, Any] | None = None,
) -> dict[str, dict[str, str]]:
    """Combina mapeamento estático com overrides de settings."""
    merged: dict[str, dict[str, str]] = {
        key: dict(value) for key, value in STATIC_TABLE_SHEETS.items()
    }
    for table_name, raw in (overrides or {}).items():
        if isinstance(raw, str):
            current = dict(merged.get(table_name, {}))
            current["sheet_name"] = raw
            if "spreadsheet_id" not in current and TERMINAL_SPREADSHEET_IDS:
                current["spreadsheet_id"] = TERMINAL_SPREADSHEET_IDS[0]
            merged[table_name] = current
        elif isinstance(raw, dict):
            current = dict(merged.get(table_name, {}))
            current.update({k: str(v) for k, v in raw.items() if v not in (None, "")})
            if "sheet_name" not in current:
                current["sheet_name"] = table_name
            merged[table_name] = current
    aliases = {
        str(source): str(target)
        for source, target in (spreadsheet_id_aliases or {}).items()
        if source not in (None, "") and target not in (None, "")
    }
    if aliases:
        for binding in merged.values():
            spreadsheet_id = binding.get("spreadsheet_id")
            if spreadsheet_id in aliases:
                binding["spreadsheet_id"] = aliases[spreadsheet_id]
    return merged


def resolve_table_name_from_sheet_title(sheet_title: str) -> str:
    """Normaliza título de aba para nome de tabela do manifesto."""
    if sheet_title in SHEET_NAME_ALIASES:
        return SHEET_NAME_ALIASES[sheet_title]
    return sheet_title


def collect_spreadsheet_ids(config_sheets: dict[str, Any] | None = None) -> list[str]:
    """Lista de planilhas a consultar (config + catálogo padrão)."""
    sheets_cfg = config_sheets or {}
    ids: list[str] = []
    for value in sheets_cfg.get("spreadsheet_ids") or []:
        text = str(value or "").strip()
        if text and text not in ids:
            ids.append(text)
    single = str(sheets_cfg.get("spreadsheet_id") or "").strip()
    if single and single not in ids:
        ids.insert(0, single)
    for spreadsheet_id in TERMINAL_SPREADSHEET_IDS:
        if spreadsheet_id not in ids:
            ids.append(spreadsheet_id)
    return ids
