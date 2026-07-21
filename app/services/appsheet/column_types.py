"""Tipos de coluna AppSheet e formatação pt-BR para o Terminal Expedire."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime
from enum import Enum
from typing import Any

from app.services.appsheet.schedule_service import (
    COLOR_MAP,
    parse_appsheet_datetime,
    resolve_color_hex,
)

YESNO_TOKENS = frozenset(
    {"t", "true", "y", "yes", "1", "f", "false", "n", "no", "0", "sim", "não", "nao"}
)
YES_VALUES = frozenset({"t", "true", "y", "yes", "1", "sim"})
NO_VALUES = frozenset({"f", "false", "n", "no", "0", "não", "nao"})

DATETIME_NAME_RE = re.compile(
    r"(data\s*/\s*hora|data\s+e\s+hora|hora\s+chegada|in[ií]cio\s+carregamento|"
    r"final\s+carregamento|campo\s*livre\s*2|campolivre2)",
    re.IGNORECASE,
)
DATETIME_EXTRA_NAME_RE = re.compile(
    r"(datahora|dataprevista|dataagendamento|horachegada|iniciooperacao|fimoperacao|liberacao)",
    re.IGNORECASE,
)
TIME_NAME_RE = re.compile(r"\bhora\b|^horario$|^horÃ¡rio$", re.IGNORECASE)
DATE_NAME_RE = re.compile(
    r"^(data\b|.*\bdata\b|vencimento\b|disponibilidade\b|campo\s*livre\s*1|campolivre1|"
    r"data\s+prevista|data\s+agendamento)",
    re.IGNORECASE,
)
NUMBER_NAME_RE = re.compile(
    r"(quantidade|peso|volume|capacidade|dura[cç][aã]o\s+em\s+seg|total\s+separado|"
    r"n[uú]mero|_rownumber)",
    re.IGNORECASE,
)
COLOR_NAME_RE = re.compile(r"^(cor|color|statuscor)$", re.IGNORECASE)
EMAIL_NAME_RE = re.compile(r"e-?mail", re.IGNORECASE)
IMAGE_NAME_RE = re.compile(r"(imagem|image|foto|photo|fotograf)", re.IGNORECASE)
FILE_NAME_RE = re.compile(
    r"(arquivo|anexo|evid[eÃª]ncia|documento|pdf|xml|dut|crlv)",
    re.IGNORECASE,
)


class AppSheetType(str, Enum):
    TEXT = "Text"
    LONG_TEXT = "LongText"
    NUMBER = "Number"
    DATE = "Date"
    TIME = "Time"
    DATETIME = "DateTime"
    ENUM = "Enum"
    ENUM_LIST = "EnumList"
    YES_NO = "YesNo"
    REF = "Ref"
    COLOR = "Color"
    EMAIL = "Email"
    URL = "Url"
    IMAGE = "Image"
    FILE = "File"
    VIRTUAL = "Virtual"
    ID = "Id"


@dataclass(slots=True, frozen=True)
class ColumnTypeInfo:
    appsheet_type: AppSheetType
    enum_values: tuple[str, ...] = ()
    ref_table: str | None = None
    ref_key: str | None = None
    openapi_format: str | None = None
    read_only: bool = False


def resolve_appsheet_type(
    *,
    column_name: str,
    openapi_type: str = "string",
    openapi_format: str | None = None,
    enum_values: tuple[str, ...] = (),
    is_key: bool = False,
    is_hidden: bool = False,
    is_ref: bool = False,
    ref_table: str | None = None,
    ref_key: str | None = None,
    is_enum_list: bool = False,
) -> ColumnTypeInfo:
    """Resolve o tipo semântico AppSheet a partir do OpenAPI + heurísticas."""
    name = column_name.strip()
    enums = tuple(str(v) for v in enum_values if v is not None)

    if is_hidden or name.startswith("Related "):
        return ColumnTypeInfo(AppSheetType.VIRTUAL, enum_values=enums, read_only=True)
    if is_key or name in {"_Id", "Row Id", "Row ID", "Key", "Chave", "_RowNumber"}:
        return ColumnTypeInfo(AppSheetType.ID, read_only=True)

    if is_enum_list:
        return ColumnTypeInfo(
            AppSheetType.ENUM_LIST,
            enum_values=enums,
            ref_table=ref_table,
            ref_key=ref_key,
            openapi_format=openapi_format,
        )

    if is_ref or openapi_format == "uri-reference":
        return ColumnTypeInfo(
            AppSheetType.REF,
            enum_values=enums,
            ref_table=ref_table,
            ref_key=ref_key,
            openapi_format=openapi_format,
        )

    if enums:
        lowered = {v.lower() for v in enums}
        if lowered <= YESNO_TOKENS or lowered == {"y", "n"}:
            return ColumnTypeInfo(AppSheetType.YES_NO, enum_values=enums)
        if COLOR_NAME_RE.match(name) or all(
            v.lower() in COLOR_MAP or v.lower() in {"purple", "roxo"} for v in enums
        ):
            return ColumnTypeInfo(AppSheetType.COLOR, enum_values=enums)
        return ColumnTypeInfo(AppSheetType.ENUM, enum_values=enums)

    if openapi_type in {"date-time", "datetime"} or openapi_format in {"date-time", "datetime"}:
        return ColumnTypeInfo(AppSheetType.DATETIME, openapi_format=openapi_format)

    if (
        openapi_type == "date"
        or openapi_format == "date"
        or (
            (
                DATE_NAME_RE.match(name)
                or name.casefold().startswith("data")
                or name.casefold().startswith("vencimento")
            )
            and not DATETIME_NAME_RE.search(name)
        )
    ):
        if DATETIME_NAME_RE.search(name) or DATETIME_EXTRA_NAME_RE.search(name):
            return ColumnTypeInfo(AppSheetType.DATETIME, openapi_format=openapi_format)
        return ColumnTypeInfo(AppSheetType.DATE, openapi_format=openapi_format)

    if DATETIME_NAME_RE.search(name) or DATETIME_EXTRA_NAME_RE.search(name):
        return ColumnTypeInfo(AppSheetType.DATETIME)

    if TIME_NAME_RE.match(name):
        return ColumnTypeInfo(AppSheetType.TIME)

    if openapi_format == "email" or EMAIL_NAME_RE.search(name):
        return ColumnTypeInfo(AppSheetType.EMAIL, openapi_format=openapi_format)

    if IMAGE_NAME_RE.search(name):
        return ColumnTypeInfo(AppSheetType.IMAGE, openapi_format=openapi_format)

    if FILE_NAME_RE.search(name):
        return ColumnTypeInfo(AppSheetType.FILE, openapi_format=openapi_format)

    if COLOR_NAME_RE.match(name):
        return ColumnTypeInfo(AppSheetType.COLOR)

    if openapi_type in {"integer", "number"} or NUMBER_NAME_RE.search(name):
        return ColumnTypeInfo(AppSheetType.NUMBER)

    if name.lower().startswith("observa") or name.lower() in {"informações", "informacoes", "obs", "obs:"}:
        return ColumnTypeInfo(AppSheetType.LONG_TEXT)

    return ColumnTypeInfo(AppSheetType.TEXT, openapi_format=openapi_format)


def format_display_value(
    value: Any,
    type_info: ColumnTypeInfo | None,
    *,
    locale_br: bool = True,
) -> str:
    """Formata valor para grade / detalhe no estilo AppSheet pt-BR."""
    if value in (None, ""):
        return ""
    info = type_info or ColumnTypeInfo(AppSheetType.TEXT)
    text = str(value).strip()

    if info.appsheet_type == AppSheetType.YES_NO:
        low = text.lower()
        if low in YES_VALUES:
            return "Sim"
        if low in NO_VALUES:
            return "Não"
        return text

    if info.appsheet_type in {AppSheetType.DATE, AppSheetType.DATETIME, AppSheetType.TIME}:
        parsed = parse_appsheet_datetime(value)
        if parsed is None:
            return text
        if info.appsheet_type == AppSheetType.TIME:
            return parsed.strftime("%H:%M")
        if info.appsheet_type == AppSheetType.DATE or (
            parsed.hour == 0 and parsed.minute == 0 and parsed.second == 0
        ):
            return parsed.strftime("%d/%m/%Y")
        return parsed.strftime("%d/%m/%Y %H:%M")

    if info.appsheet_type == AppSheetType.NUMBER:
        try:
            number = _parse_number(value)
            if number is None:
                return text
            if float(number).is_integer():
                return f"{int(number):,}".replace(",", ".")
            formatted = f"{float(number):,.3f}".replace(",", "X").replace(".", ",").replace("X", ".")
            return formatted.rstrip("0").rstrip(",")
        except (TypeError, ValueError):
            return text

    if info.appsheet_type == AppSheetType.COLOR:
        return text

    if info.appsheet_type == AppSheetType.ENUM_LIST and "," in text:
        parts = [part.strip().strip('"') for part in text.replace(";", ",").split(",")]
        return ", ".join(part for part in parts if part)

    return text


def sort_key_for_value(value: Any, type_info: ColumnTypeInfo | None) -> Any:
    info = type_info or ColumnTypeInfo(AppSheetType.TEXT)
    if value in (None, ""):
        return None
    if info.appsheet_type in {AppSheetType.DATE, AppSheetType.DATETIME, AppSheetType.TIME}:
        parsed = parse_appsheet_datetime(value)
        return parsed or str(value)
    if info.appsheet_type == AppSheetType.NUMBER:
        number = _parse_number(value)
        return number if number is not None else str(value)
    if info.appsheet_type == AppSheetType.YES_NO:
        low = str(value).strip().lower()
        return 1 if low in YES_VALUES else 0 if low in NO_VALUES else str(value)
    return str(value).lower()


def serialize_widget_value(value: Any, type_info: ColumnTypeInfo | None) -> str:
    """Serializa valor do widget para persistência (Sheets/AppSheet)."""
    if value in (None, ""):
        return ""
    info = type_info or ColumnTypeInfo(AppSheetType.TEXT)

    if info.appsheet_type == AppSheetType.YES_NO:
        if isinstance(value, bool):
            return "Y" if value else "N"
        low = str(value).strip().lower()
        if low in YES_VALUES or low == "sim":
            return "Y"
        if low in NO_VALUES or low in {"não", "nao"}:
            return "N"
        return str(value)

    if info.appsheet_type == AppSheetType.DATE:
        if isinstance(value, datetime):
            return value.strftime("%d/%m/%Y")
        if isinstance(value, date):
            return value.strftime("%d/%m/%Y")
        parsed = parse_appsheet_datetime(value)
        return parsed.strftime("%d/%m/%Y") if parsed else str(value)

    if info.appsheet_type == AppSheetType.DATETIME:
        if isinstance(value, datetime):
            return value.strftime("%d/%m/%Y %H:%M:%S")
        if isinstance(value, date):
            return datetime.combine(value, datetime.min.time()).strftime("%d/%m/%Y %H:%M:%S")
        parsed = parse_appsheet_datetime(value)
        return parsed.strftime("%d/%m/%Y %H:%M:%S") if parsed else str(value)

    if info.appsheet_type == AppSheetType.TIME:
        parsed = parse_appsheet_datetime(value)
        return parsed.strftime("%H:%M:%S") if parsed else str(value)

    if info.appsheet_type == AppSheetType.NUMBER:
        number = _parse_number(value)
        if number is None:
            return str(value)
        if float(number).is_integer():
            return str(int(number))
        return str(number).replace(".", ",")

    return str(value).strip()


def color_hex_for_value(value: Any) -> str | None:
    if value in (None, ""):
        return None
    return resolve_color_hex(str(value))


def parse_number(value: Any) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value).strip().replace(" ", "")
    if not text:
        return None
    if "," in text and "." in text:
        text = text.replace(".", "").replace(",", ".")
    elif "," in text:
        text = text.replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return None


# Compat
_parse_number = parse_number
