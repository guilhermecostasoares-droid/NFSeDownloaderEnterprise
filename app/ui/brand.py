from __future__ import annotations

from app.core.resource_manager import ResourceManager

APP_NAME = "Expedire Enterprise"
APP_TAGLINE = "Operacao fiscal, logistica e estoque integrados"

COLOR_PRIMARY = "#155E75"
COLOR_PRIMARY_DARK = "#0F3F4F"
COLOR_ACCENT = "#B45309"
COLOR_INK = "#18212F"
COLOR_SURFACE = "#F7FAFC"
COLOR_SUCCESS = "#22C55E"


def logo_path() -> str:
    return str(ResourceManager.image("expedire-logo.png"))


def mark_path() -> str:
    return str(ResourceManager.image("expedire-mark.png"))


def icon_path() -> str:
    return str(ResourceManager.icon("expedire.ico"))
