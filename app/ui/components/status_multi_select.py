from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QMenu,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
)


class StatusMultiSelect(QToolButton):
    selection_changed = Signal()

    def __init__(self, options, labels=None, parent=None):
        super().__init__(parent)
        self._labels = dict(labels or {})
        self._options = [(key, label) for key, label in options if key != "todos"]
        self._checkboxes: dict[str, QCheckBox] = {}
        self.setMinimumHeight(34)
        self.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self._update_label()
        self.setMenu(self._build_menu())

    def _build_menu(self):
        menu = QMenu(self)
        container = QWidget()
        layout = QVBoxLayout(container)
        layout.setContentsMargins(12, 8, 12, 8)
        layout.setSpacing(6)

        for key, label in self._options:
            checkbox = QCheckBox(label)
            checkbox.stateChanged.connect(self._on_selection_changed)
            self._checkboxes[key] = checkbox
            layout.addWidget(checkbox)

        actions = QHBoxLayout()
        actions.addStretch()
        clear_button = QPushButton("Limpar")
        clear_button.clicked.connect(self.clear_selection)
        actions.addWidget(clear_button)
        layout.addLayout(actions)

        widget_action = QWidgetAction(menu)
        widget_action.setDefaultWidget(container)
        menu.addAction(widget_action)
        return menu

    def _on_selection_changed(self):
        self._update_label()
        self.selection_changed.emit()

    def selected_keys(self):
        return [key for key, checkbox in self._checkboxes.items() if checkbox.isChecked()]

    def set_selected_keys(self, keys):
        selected = {str(key) for key in (keys or []) if key and str(key) != "todos"}
        for key, checkbox in self._checkboxes.items():
            checkbox.blockSignals(True)
            checkbox.setChecked(key in selected)
            checkbox.blockSignals(False)
        self._update_label()

    def clear_selection(self, emit=True):
        self.set_selected_keys([])
        if emit:
            self.selection_changed.emit()

    def _update_label(self):
        keys = self.selected_keys()
        if not keys:
            self.setText("Todos os status")
            return
        if len(keys) == 1:
            key = keys[0]
            self.setText(self._labels.get(key, key))
            return
        if len(keys) == 2:
            labels = [self._labels.get(key, key) for key in keys]
            self.setText(", ".join(labels))
            return
        self.setText(f"{len(keys)} status selecionados")
