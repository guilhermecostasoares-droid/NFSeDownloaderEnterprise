from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from app.services.dashboard_widget_catalog import build_catalog
from app.ui.components.dashboard_canvas import DashboardCanvas
from app.ui.components.dashboard_card import DashboardCard
from app.ui.components.dashboard_customize_dialog import DashboardCustomizeDialog
from app.ui.components.dashboard_log import DashboardLog


class DashboardPage(QWidget):

    filter_requested = Signal(dict)

    def __init__(self, controller, bridge):
        super().__init__()

        self.controller = controller
        self.bridge = bridge
        self.layout_service = controller.layout_service

        self.catalog: dict[str, dict] = {}
        self.layout: dict = {"widgets": {}}
        self._cards: dict[str, DashboardCard] = {}
        self._logs: DashboardLog | None = None
        self._last_statistics: dict = {}

        self._build_ui()
        self._connect_events()
        self.refresh()

    def _build_ui(self):
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(15, 15, 15, 15)
        self.main_layout.setSpacing(12)

        header = QHBoxLayout()

        title_block = QVBoxLayout()
        title = QLabel("Visão geral da gestão de NFS-e")
        title.setStyleSheet("font-size:22px; font-weight:bold;")
        subtitle = QLabel(
            "Arraste os quadros livremente e personalize quais indicadores deseja ver."
        )
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet("font-size:13px; color:#5c6778;")
        title_block.addWidget(title)
        title_block.addWidget(subtitle)
        header.addLayout(title_block, 1)

        self.customize_button = QPushButton("Personalizar")
        self.customize_button.setMinimumHeight(38)
        self.customize_button.clicked.connect(self._open_customize_dialog)
        header.addWidget(self.customize_button, 0, Qt.AlignTop)

        self.main_layout.addLayout(header)

        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setFrameShape(QScrollArea.NoFrame)

        self.canvas = DashboardCanvas()
        self.canvas.widget_moved.connect(self._on_widget_moved)
        self.scroll_area.setWidget(self.canvas)
        self.main_layout.addWidget(self.scroll_area, 1)

    def _connect_events(self):
        self.bridge.dashboard_changed.connect(self._update_statistics)
        self.bridge.dashboard_refresh.connect(self.refresh)
        self.bridge.log_received.connect(self._append_log)

    def refresh(self):
        statistics = self.controller.refresh()
        self._update_statistics(statistics)

    def _update_statistics(self, data):
        self._last_statistics = data
        self.catalog = build_catalog(data)
        loaded = self.layout_service.load()
        was_empty = not loaded.get("widgets")
        self.layout = self.layout_service.merge(loaded, self.catalog)
        if was_empty:
            self.layout_service.save(self.layout)
        self._apply_layout(data)

    def _apply_layout(self, statistics: dict):
        for item_id, definition in self.catalog.items():
            geometry = self.layout.get("widgets", {}).get(item_id, {})
            if not geometry.get("visible", True):
                self.canvas.hide_frame(item_id)
                continue

            content = self._widget_for(item_id, definition, statistics)
            self.canvas.set_frame(item_id, content, geometry)

        self.canvas.remove_missing(set(self.catalog.keys()))

    def _widget_for(self, item_id: str, definition: dict, statistics: dict) -> QWidget:
        kind = definition.get("kind")

        if kind == "log":
            if self._logs is None:
                self._logs = DashboardLog(title="Log Operacional")
                self._logs.setMinimumHeight(220)
            return self._logs

        card = self._cards.get(item_id)
        if card is None:
            card = DashboardCard(
                title=definition["title"],
                value="0",
                icon=definition.get("icon", "📄"),
                color=definition.get("color", "#2E86DE"),
                filter_data=definition.get("filter_data", {}),
            )
            def on_card_clicked():
                self.filter_requested.emit(card.filterData())

            card.clicked.connect(on_card_clicked)
            self._cards[item_id] = card

        self._update_card_value(item_id, definition, statistics, card)
        return card

    def _update_card_value(
        self,
        item_id: str,
        definition: dict,
        statistics: dict,
        card: DashboardCard,
    ):
        total = statistics.get("total", 0)
        kind = definition.get("kind")

        if kind == "summary":
            card.setValue(total)
            updated_today = statistics.get("updated_today", 0)
            card.setFooter(
                f"{updated_today} atualizado(s) hoje" if updated_today else ""
            )
            return

        if kind == "status":
            status_key = definition.get("status_key")
            count = statistics.get("by_status", {}).get(status_key, 0)
            card.setValue(count)
            card.setFooter(
                f"{round((count / total) * 100)}% da base" if total else ""
            )
            return

        if kind in {"model", "group"}:
            count = definition.get("count", 0)
            card.setValue(count)
            items = (
                statistics.get("by_model", [])
                if kind == "model"
                else statistics.get("by_group", [])
            )
            bucket_total = sum(entry["count"] for entry in items)
            suffix = "modelos" if kind == "model" else "grupos"
            card.setFooter(
                f"{round((count / bucket_total) * 100)}% dos {suffix}"
                if bucket_total
                else ""
            )

    def _on_widget_moved(self, widget_id: str, x: int, y: int):
        self.layout = self.layout_service.update_position(self.layout, widget_id, x, y)

    def _open_customize_dialog(self):
        visibility = {
            item_id: self.layout.get("widgets", {}).get(item_id, {}).get("visible", True)
            for item_id in self.catalog
        }
        dialog = DashboardCustomizeDialog(self.catalog, visibility, self)
        if dialog.exec() != QDialog.Accepted:
            return

        if getattr(dialog, "reset_layout_requested", False):
            self.layout = self.layout_service.reset(self._last_statistics)
        else:
            self.layout = self.layout_service.set_visibility(
                self.layout,
                dialog.selected_visibility(),
            )

        self._apply_layout(self._last_statistics)

    def _append_log(self, event):
        if self._logs is None:
            return
        level = str(getattr(event, "level", "INFO")).lower()
        message = str(getattr(event, "payload", event))
        handler = getattr(self._logs, level, self._logs.info)
        handler(message)
