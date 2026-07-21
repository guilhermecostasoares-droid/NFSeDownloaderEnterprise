"""Persistência e posicionamento do layout do dashboard."""

from __future__ import annotations

from copy import deepcopy

from app.services.dashboard_widget_catalog import CARD_SIZE, LOG_SIZE, build_catalog

CONFIG_KEY = "dashboard_layout"
GRID_COLUMNS = 4
GRID_GAP_X = 20
GRID_GAP_Y = 20
ORIGIN_X = 20
ORIGIN_Y = 20
LOG_WIDGET_ID = "panel:log"


class DashboardLayoutService:

    def __init__(self, config):
        self.config = config

    def load(self) -> dict:
        stored = self.config.get(CONFIG_KEY)
        if isinstance(stored, dict) and isinstance(stored.get("widgets"), dict):
            return deepcopy(stored)
        return {"widgets": {}}

    def save(self, layout: dict) -> None:
        self.config.set(CONFIG_KEY, deepcopy(layout))

    def reset(self, statistics: dict | None = None) -> dict:
        layout = self._default_layout(build_catalog(statistics))
        self.save(layout)
        return layout

    def merge(self, layout: dict, catalog: dict[str, dict]) -> dict:
        layout = deepcopy(layout)
        widgets = layout.setdefault("widgets", {})
        card_index = 0

        for item_id, definition in catalog.items():
            if item_id in widgets:
                entry = widgets[item_id]
                entry.setdefault("visible", True)
                entry.setdefault("w", definition["size"][0])
                entry.setdefault("h", definition["size"][1])
                continue

            if item_id == LOG_WIDGET_ID:
                x, y = ORIGIN_X, self._bottom_y(widgets)
                width, height = LOG_SIZE
            else:
                x, y = self._grid_position(card_index, CARD_SIZE)
                width, height = CARD_SIZE
                card_index += 1

            widgets[item_id] = {
                "x": x,
                "y": y,
                "w": width,
                "h": height,
                "visible": True,
            }

        for item_id in list(widgets.keys()):
            if item_id not in catalog:
                del widgets[item_id]

        return layout

    def set_visibility(self, layout: dict, visibility: dict[str, bool]) -> dict:
        layout = deepcopy(layout)
        widgets = layout.setdefault("widgets", {})
        for item_id, visible in visibility.items():
            entry = widgets.setdefault(item_id, {})
            entry["visible"] = bool(visible)
        self.save(layout)
        return layout

    def update_position(self, layout: dict, item_id: str, x: int, y: int) -> dict:
        layout = deepcopy(layout)
        entry = layout.setdefault("widgets", {}).setdefault(item_id, {})
        entry["x"] = max(0, int(x))
        entry["y"] = max(0, int(y))
        self.save(layout)
        return layout

    def _default_layout(self, catalog: dict[str, dict]) -> dict:
        layout = {"widgets": {}}
        card_index = 0

        for item_id, definition in catalog.items():
            if item_id == LOG_WIDGET_ID:
                continue

            x, y = self._grid_position(card_index, CARD_SIZE)
            layout["widgets"][item_id] = {
                "x": x,
                "y": y,
                "w": CARD_SIZE[0],
                "h": CARD_SIZE[1],
                "visible": True,
            }
            card_index += 1

        if LOG_WIDGET_ID in catalog:
            layout["widgets"][LOG_WIDGET_ID] = {
                "x": ORIGIN_X,
                "y": self._bottom_y(layout["widgets"]),
                "w": LOG_SIZE[0],
                "h": LOG_SIZE[1],
                "visible": True,
            }

        return layout

    def _grid_position(self, index: int, size: tuple[int, int]) -> tuple[int, int]:
        column = index % GRID_COLUMNS
        row = index // GRID_COLUMNS
        width, height = size
        x = ORIGIN_X + column * (width + GRID_GAP_X)
        y = ORIGIN_Y + row * (height + GRID_GAP_Y)
        return x, y

    def _bottom_y(self, widgets: dict) -> int:
        max_bottom = ORIGIN_Y
        for entry in widgets.values():
            if not entry.get("visible", True):
                continue
            max_bottom = max(
                max_bottom,
                entry.get("y", ORIGIN_Y) + entry.get("h", CARD_SIZE[1]),
            )
        return max_bottom + GRID_GAP_Y
