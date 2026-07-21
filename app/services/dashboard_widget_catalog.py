"""Catálogo de widgets disponíveis no dashboard personalizável."""

from __future__ import annotations

import re
import unicodedata

from app.services.management_status_filter import STATUS_FILTER_LABELS, STATUS_FILTER_OPTIONS

STATUS_CARD_META = {
    "emissao_pendente": ("📝", "#5D6D7E"),
    "emissao_emitida": ("✔", "#1E8449"),
    "sem_custo_sap": ("📭", "#7F8C8D"),
    "pendente_arquivos": ("📁", "#8E44AD"),
    "sem_xml": ("📄", "#E67E22"),
    "sem_pdf": ("📑", "#D35400"),
    "sem_nfse": ("🧾", "#C0392B"),
    "upload_pendente": ("⏳", "#F39C12"),
    "upload_concluido": ("☁", "#27AE60"),
    "com_erro": ("⚠", "#E74C3C"),
    "pagamento_pendente": ("💳", "#9B59B6"),
    "pagamento_pago": ("✅", "#1E8449"),
}

MODEL_COLORS = [
    "#2E86DE",
    "#1B4F72",
    "#16A085",
    "#8E44AD",
    "#D68910",
    "#2980B9",
    "#7D3C98",
    "#117A65",
]

GROUP_COLORS = [
    "#34495E",
    "#2C3E50",
    "#5D6D7E",
    "#1F618D",
    "#784212",
    "#196F3D",
]

CARD_SIZE = (300, 175)
LOG_SIZE = (640, 300)


def slugify(text: str) -> str:
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "_", ascii_text.lower()).strip("_")
    return slug or "item"


def widget_id(kind: str, label: str) -> str:
    return f"{kind}:{slugify(label)}"


def build_catalog(statistics: dict | None = None) -> dict[str, dict]:
    statistics = statistics or {}
    catalog: dict[str, dict] = {}

    catalog["summary:total"] = {
        "id": "summary:total",
        "category": "Resumo",
        "title": "Total na base",
        "kind": "summary",
        "icon": "📋",
        "color": "#2E86DE",
        "filter_data": {"status": "todos"},
        "size": CARD_SIZE,
    }

    for status_key, label in STATUS_FILTER_OPTIONS:
        if status_key == "todos":
            continue
        icon, color = STATUS_CARD_META.get(status_key, ("📌", "#5D6D7E"))
        item_id = widget_id("status", status_key)
        catalog[item_id] = {
            "id": item_id,
            "category": "Status operacional",
            "title": label,
            "kind": "status",
            "status_key": status_key,
            "icon": icon,
            "color": color,
            "filter_data": {"status": status_key},
            "size": CARD_SIZE,
        }

    for index, item in enumerate(statistics.get("by_model", [])):
        label = item["model"]
        item_id = widget_id("model", label)
        catalog[item_id] = {
            "id": item_id,
            "category": "Por modelo",
            "title": label,
            "kind": "model",
            "model": label,
            "count": item["count"],
            "icon": "🚛",
            "color": MODEL_COLORS[index % len(MODEL_COLORS)],
            "filter_data": {"model": label},
            "size": CARD_SIZE,
        }

    for index, item in enumerate(statistics.get("by_group", [])):
        label = item["management_group"]
        item_id = widget_id("group", label)
        catalog[item_id] = {
            "id": item_id,
            "category": "Por grupo de gestão",
            "title": label,
            "kind": "group",
            "management_group": label,
            "count": item["count"],
            "icon": "🗂",
            "color": GROUP_COLORS[index % len(GROUP_COLORS)],
            "filter_data": {"management_group": label},
            "size": CARD_SIZE,
        }

    catalog["panel:log"] = {
        "id": "panel:log",
        "category": "Painéis",
        "title": "Log da aplicação",
        "kind": "log",
        "size": LOG_SIZE,
    }

    return catalog
