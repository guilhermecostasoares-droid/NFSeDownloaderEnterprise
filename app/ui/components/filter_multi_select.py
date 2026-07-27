"""Combo multi-selecao com checkboxes (filtros avancados)."""

from __future__ import annotations

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QToolButton,
    QVBoxLayout,
    QWidget,
)


class _MultiSelectPopup(QWidget):
    """Popup que avisa ao fechar (clique fora / Escape)."""

    closed = Signal()

    def __init__(self, parent=None):
        # parent=None + Qt.Popup: janela top-level; ownership fica no Python
        # ate deleteLater (nao destruir no meio do hideEvent).
        super().__init__(parent, Qt.WindowType.Popup)
        self._emit_closed = True

    def hideEvent(self, event) -> None:  # noqa: N802 — API Qt
        if self._emit_closed:
            self.closed.emit()
        super().hideEvent(event)


class FilterMultiSelect(QToolButton):
    """Botao com popup de checkboxes; opcoes podem ser preenchidas dinamicamente.

    Usa QWidget(Qt.Popup) em vez de QMenu: no Windows o QMenu fecha no clique e
    engole a troca do checkbox (selecao parecia nao gravar ao Aplicar).
    """

    selection_changed = Signal()

    def __init__(self, placeholder: str = "(todos)", parent=None):
        super().__init__(parent)
        self._placeholder = str(placeholder or "(todos)").strip() or "(todos)"
        self._options: list[str] = []
        self._checkboxes: dict[str, QCheckBox] = {}
        self._selected: set[str] = set()
        self._popup: _MultiSelectPopup | None = None
        self._search: QLineEdit | None = None
        self._select_all_button: QPushButton | None = None
        # Mantem ref ate o deleteLater rodar — soltar no hideEvent destroia o C++
        # ainda dentro do evento e derrubava o processo (filtros enum/lista).
        self._pending_delete: _MultiSelectPopup | None = None
        self._closing_popup = False
        self.setMinimumHeight(34)
        self.setMinimumWidth(140)
        # Sem QMenu: DelayedPopup/InstantPopup podem falhar no Windows.
        self.setPopupMode(QToolButton.ToolButtonPopupMode.DelayedPopup)
        self.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)
        self.setArrowType(Qt.ArrowType.NoArrow)
        self.clicked.connect(self._toggle_popup)
        self._update_label()

    def set_options(self, values: list[str] | None) -> None:
        previous_selected = [
            str(value).strip() for value in self.selected_values() if str(value).strip()
        ]
        unique: list[str] = []
        seen: set[str] = set()
        for raw in values or []:
            text = str(raw or "").strip()
            if not text:
                continue
            key = text.casefold()
            if key in seen:
                continue
            seen.add(key)
            unique.append(text)
        # Catalogo temporariamente vazio nao pode descartar a escolha do usuario.
        for text in previous_selected:
            key = text.casefold()
            if key in seen:
                continue
            seen.add(key)
            unique.append(text)
        unique.sort(key=str.casefold)

        selected_keys = {value.casefold() for value in previous_selected}
        self._selected = {
            value for value in unique if value.casefold() in selected_keys
        }
        self._options = unique
        was_open = self._popup is not None and self._is_popup_alive(self._popup) and self._popup.isVisible()
        self._close_popup()
        self._update_label()
        if was_open:
            self._open_popup()

    def selected_values(self) -> list[str]:
        self._sync_selected_from_checkboxes()
        return list(self._selected)

    def options(self) -> list[str]:
        return list(self._options)

    def set_selected_values(self, values: list[str] | None) -> None:
        wanted = {
            str(value).strip().casefold()
            for value in (values or [])
            if str(value or "").strip()
        }
        self._selected = {
            value for value in self._options if value.casefold() in wanted
        }
        for value, checkbox in list(self._checkboxes.items()):
            try:
                checkbox.blockSignals(True)
                checkbox.setChecked(value.casefold() in wanted)
                checkbox.blockSignals(False)
            except RuntimeError:
                continue
        self._update_label()

    def clear_selection(self, *, emit: bool = True) -> None:
        self._selected.clear()
        for checkbox in list(self._checkboxes.values()):
            try:
                checkbox.blockSignals(True)
                checkbox.setChecked(False)
                checkbox.blockSignals(False)
            except RuntimeError:
                continue
        if self._search is not None:
            try:
                self._search.clear()
            except RuntimeError:
                pass
        self._update_label()
        if emit:
            self.selection_changed.emit()

    def hideEvent(self, event) -> None:  # noqa: N802 — API Qt
        try:
            self._close_popup()
        except RuntimeError:
            self._popup = None
            self._search = None
            self._select_all_button = None
            self._checkboxes = {}
        super().hideEvent(event)

    @staticmethod
    def _is_popup_alive(popup: QWidget | None) -> bool:
        if popup is None:
            return False
        try:
            from shiboken6 import isValid

            return bool(isValid(popup))
        except Exception:
            try:
                popup.objectName()
                return True
            except RuntimeError:
                return False

    def _sync_selected_from_checkboxes(self) -> None:
        if not self._checkboxes:
            return
        live: set[str] = set()
        for value, checkbox in list(self._checkboxes.items()):
            try:
                if checkbox.isChecked():
                    live.add(value)
            except RuntimeError:
                # Widget ja destruido pelo Qt ao fechar o popup.
                return
        self._selected = live

    def _toggle_popup(self) -> None:
        if (
            self._popup is not None
            and self._is_popup_alive(self._popup)
            and self._popup.isVisible()
        ):
            self._close_popup()
            return
        self._open_popup()

    def _clear_pending_delete(self, *_args) -> None:
        self._pending_delete = None

    def _close_popup(self) -> None:
        """Fecha e agenda destroy seguro (nunca destruir no meio do hideEvent)."""
        if self._closing_popup:
            return
        self._closing_popup = True
        try:
            self._sync_selected_from_checkboxes()
            popup = self._popup
            self._popup = None
            self._search = None
            self._select_all_button = None
            self._checkboxes = {}
            if popup is not None and self._is_popup_alive(popup):
                popup._emit_closed = False
                try:
                    popup.closed.disconnect(self._on_popup_closed)
                except (RuntimeError, TypeError):
                    pass
                try:
                    popup.blockSignals(True)
                    if popup.isVisible():
                        popup.hide()
                    # Manter ref Python ate o event loop processar deleteLater;
                    # soltar agora destruiria o C++ ainda no stack do hideEvent.
                    self._pending_delete = popup
                    try:
                        popup.destroyed.connect(self._clear_pending_delete)
                    except RuntimeError:
                        self._pending_delete = None
                    popup.deleteLater()
                except RuntimeError:
                    self._pending_delete = None
            self._update_label()
        finally:
            self._closing_popup = False

    def _on_popup_closed(self) -> None:
        # Clique fora / Escape: o Qt esconde o popup; preservamos a selecao.
        self._close_popup()

    def _open_popup(self) -> None:
        self._close_popup()
        popup = _MultiSelectPopup(None)
        popup.setObjectName("FilterMultiSelectPopup")
        popup.closed.connect(self._on_popup_closed)
        root = QVBoxLayout(popup)
        root.setContentsMargins(10, 8, 10, 8)
        root.setSpacing(6)

        search = QLineEdit(popup)
        search.setPlaceholderText("Buscar...")
        search.setClearButtonEnabled(True)
        search.textChanged.connect(self._filter_visible)
        root.addWidget(search)
        self._search = search

        scroll = QScrollArea(popup)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setMinimumHeight(140)
        scroll.setMaximumHeight(260)
        list_host = QWidget()
        list_layout = QVBoxLayout(list_host)
        list_layout.setContentsMargins(0, 0, 0, 0)
        list_layout.setSpacing(4)
        self._checkboxes = {}

        selected_keys = {value.casefold() for value in self._selected}
        for value in self._options:
            checkbox = QCheckBox(value, list_host)
            checkbox.setChecked(value.casefold() in selected_keys)
            checkbox.stateChanged.connect(
                lambda _state, item=value: self._on_toggled(item)
            )
            self._checkboxes[value] = checkbox
            list_layout.addWidget(checkbox)
        list_layout.addStretch()
        scroll.setWidget(list_host)
        root.addWidget(scroll)

        actions = QHBoxLayout()
        actions.addStretch()
        select_all_button = QPushButton("Selecionar todos", popup)
        select_all_button.setVisible(False)
        select_all_button.setEnabled(False)
        select_all_button.clicked.connect(self._select_all_visible)
        actions.addWidget(select_all_button)
        clear_button = QPushButton("Limpar", popup)
        clear_button.clicked.connect(lambda: self.clear_selection(emit=True))
        actions.addWidget(clear_button)
        root.addLayout(actions)
        self._select_all_button = select_all_button

        popup.adjustSize()
        width = max(self.width(), popup.sizeHint().width(), 220)
        popup.setFixedWidth(width)
        pos = self.mapToGlobal(QPoint(0, self.height()))
        screen = self.screen()
        if screen is not None:
            geo = screen.availableGeometry()
            hint_h = popup.sizeHint().height()
            if pos.y() + hint_h > geo.bottom():
                pos = self.mapToGlobal(QPoint(0, -hint_h))
            if pos.x() + width > geo.right():
                pos.setX(max(geo.left(), geo.right() - width))
        popup.move(pos)
        self._popup = popup
        popup.show()
        search.setFocus(Qt.FocusReason.PopupFocusReason)

    def _filter_visible(self, text: str) -> None:
        needle = str(text or "").strip().casefold()
        visible_count = 0
        for value, checkbox in list(self._checkboxes.items()):
            try:
                show = not needle or needle in value.casefold()
                checkbox.setVisible(show)
                if show:
                    visible_count += 1
            except RuntimeError:
                continue
        self._update_select_all_action(bool(needle), visible_count)

    def _update_select_all_action(self, search_active: bool, visible_count: int) -> None:
        button = self._select_all_button
        if button is None:
            return
        try:
            enabled = search_active and visible_count > 0
            button.setVisible(enabled)
            button.setEnabled(enabled)
        except RuntimeError:
            return

    def _select_all_visible(self) -> None:
        """Marca todas as opcoes atualmente visiveis (lista reduzida pela busca)."""
        changed = False
        for value, checkbox in list(self._checkboxes.items()):
            try:
                if not checkbox.isVisible():
                    continue
                if checkbox.isChecked():
                    self._selected.add(value)
                    continue
                checkbox.blockSignals(True)
                checkbox.setChecked(True)
                checkbox.blockSignals(False)
                self._selected.add(value)
                changed = True
            except RuntimeError:
                continue
        if not changed:
            return
        self._update_label()
        self.selection_changed.emit()

    def _on_toggled(self, value: str) -> None:
        checkbox = self._checkboxes.get(value)
        try:
            checked = bool(checkbox is not None and checkbox.isChecked())
        except RuntimeError:
            return
        if checked:
            self._selected.add(value)
        else:
            self._selected.discard(value)
        self._update_label()
        self.selection_changed.emit()

    def _update_label(self) -> None:
        values = list(self._selected) if not self._checkboxes else self.selected_values()
        # selected_values() reordena pela ordem dos checkboxes; para label
        # preferimos a ordem do catalogo.
        ordered = [value for value in self._options if value in set(values)]
        if not ordered:
            # Selecao orfa (ainda nao no catalogo).
            ordered = list(values)
        if not ordered:
            self.setText(self._placeholder)
            return
        if len(ordered) == 1:
            self.setText(ordered[0])
            return
        if len(ordered) == 2:
            self.setText(", ".join(ordered))
            return
        self.setText(f"{len(ordered)} selecionados")
