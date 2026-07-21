"""Aparência global do Expedire (fonte e tamanho)."""

from __future__ import annotations

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtWidgets import QApplication

DEFAULT_FONT_FAMILY = "Segoe UI"
DEFAULT_FONT_SIZE = 10

PREFERRED_FONTS = (
    "Segoe UI",
    "Segoe UI Variable",
    "Calibri",
    "Arial",
    "Tahoma",
    "Verdana",
    "Trebuchet MS",
    "Consolas",
    "Cascadia Mono",
    "Courier New",
    "Georgia",
    "Times New Roman",
)


def available_font_families() -> list[str]:
    installed = set(QFontDatabase.families())
    preferred = [name for name in PREFERRED_FONTS if name in installed]
    others = sorted(name for name in installed if name not in preferred)
    # Limita lista “outros” para não poluir o combo
    return preferred + others[:80]


def read_font_settings(config) -> tuple[str, int]:
    family = str(config.get("ui_font_family", DEFAULT_FONT_FAMILY) or DEFAULT_FONT_FAMILY)
    try:
        size = int(config.get("ui_font_size", DEFAULT_FONT_SIZE) or DEFAULT_FONT_SIZE)
    except (TypeError, ValueError):
        size = DEFAULT_FONT_SIZE
    size = max(8, min(22, size))
    return family, size


def apply_app_font(config=None, *, family: str | None = None, size: int | None = None) -> QFont:
    """Aplica fonte global na QApplication."""
    app = QApplication.instance()
    if app is None:
        font = QFont(family or DEFAULT_FONT_FAMILY, size or DEFAULT_FONT_SIZE)
        return font
    if config is not None and (family is None or size is None):
        cfg_family, cfg_size = read_font_settings(config)
        family = family or cfg_family
        size = size if size is not None else cfg_size
    family = family or DEFAULT_FONT_FAMILY
    size = max(8, min(22, int(size or DEFAULT_FONT_SIZE)))
    font = QFont(family, size)
    app.setFont(font)
    _append_font_stylesheet(app, family, size)
    return font


def _append_font_stylesheet(app: QApplication, family: str, size: int) -> None:
    """Garante que a fonte configurada vença o font-family fixo dos temas QSS."""
    base = app.styleSheet()
    marker = "/* EXPEDIRE_DYNAMIC_FONT */"
    if marker in base:
        base = base.split(marker, 1)[0].rstrip()
    safe_family = family.replace('"', '\\"')
    dynamic = f"""
{marker}
QMainWindow, QWidget, QLabel, QPushButton, QLineEdit, QComboBox, QDateEdit, QSpinBox,
QTabWidget, QTabBar, QGroupBox, QTableWidget, QHeaderView, QMenu {{
    font-family: "{safe_family}";
    font-size: {int(size)}pt;
}}
#HeaderTitle, #MenuTitle, #DashboardTableTitle, #DashboardLogTitle, #TerminalTitle,
#ScheduleDateLabel, #SchedulePanelTitle, #AppSheetViewTitle {{
    font-family: "{safe_family}";
}}
"""
    app.setStyleSheet((base + "\n\n" + dynamic).strip())
