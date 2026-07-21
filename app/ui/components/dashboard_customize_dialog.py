from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QGroupBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)


class DashboardCustomizeDialog(QDialog):
    """Permite escolher quais quadros ficam visíveis no dashboard."""

    def __init__(self, catalog: dict[str, dict], visibility: dict[str, bool], parent=None):
        super().__init__(parent)
        self.catalog = catalog
        self.visibility = dict(visibility)
        self._checkboxes: dict[str, QCheckBox] = {}
        self.reset_layout_requested = False

        self.setWindowTitle("Personalizar dashboard")
        self.resize(480, 560)
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        container = QWidget()
        container_layout = QVBoxLayout(container)
        container_layout.setSpacing(12)

        categories: dict[str, list[dict]] = {}
        for definition in self.catalog.values():
            categories.setdefault(definition["category"], []).append(definition)

        for category in sorted(categories.keys()):
            group = QGroupBox(category)
            group_layout = QVBoxLayout(group)
            for definition in sorted(categories[category], key=lambda item: item["title"]):
                checkbox = QCheckBox(definition["title"])
                checkbox.setChecked(self.visibility.get(definition["id"], True))
                self._checkboxes[definition["id"]] = checkbox
                group_layout.addWidget(checkbox)
            container_layout.addWidget(group)

        container_layout.addStretch()
        scroll.setWidget(container)
        layout.addWidget(scroll)

        reset_button = QPushButton("Restaurar layout padrão")
        reset_button.clicked.connect(self._restore_default)
        layout.addWidget(reset_button)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Save | QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _restore_default(self):
        self.reset_layout_requested = True
        for checkbox in self._checkboxes.values():
            checkbox.setChecked(True)
        self.accept()

    def selected_visibility(self) -> dict[str, bool]:
        return {
            item_id: checkbox.isChecked()
            for item_id, checkbox in self._checkboxes.items()
        }
