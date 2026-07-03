from PySide6.QtCore import (
    Qt,
    QTimer,
    Signal,
)

from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
)


class SearchBox(QFrame):
    """
    Campo de pesquisa corporativo.

    Signals:

        searchChanged(text)

        searchSubmitted(text)

        cleared()
    """

    searchChanged = Signal(str)
    searchSubmitted = Signal(str)
    cleared = Signal()

    def __init__(
        self,
        placeholder="Pesquisar...",
        delay=350,
    ):
        super().__init__()

        self.setObjectName("SearchBox")

        self.delay = delay

        layout = QHBoxLayout(self)

        layout.setContentsMargins(12, 6, 12, 6)

        layout.setSpacing(8)

        #
        # Ícone
        #

        self.icon = QLabel("🔍")

        self.icon.setObjectName("SearchIcon")

        layout.addWidget(self.icon)

        #
        # Campo
        #

        self.edit = QLineEdit()

        self.edit.setObjectName("SearchLineEdit")

        self.edit.setPlaceholderText(placeholder)

        layout.addWidget(self.edit)

        #
        # Limpar
        #

        self.clearButton = QPushButton("✕")

        self.clearButton.setObjectName("SearchClear")

        self.clearButton.setFixedSize(24, 24)

        layout.addWidget(self.clearButton)

        #
        # Timer
        #

        self.timer = QTimer()

        self.timer.setSingleShot(True)

        self.timer.timeout.connect(
            self._emit_search
        )

        #
        # Eventos
        #

        self.edit.textChanged.connect(
            self._text_changed
        )

        self.edit.returnPressed.connect(
            self._submit
        )

        self.clearButton.clicked.connect(
            self.clear
        )

    # =========================================================

    def _text_changed(self):

        self.timer.start(self.delay)

    # =========================================================

    def _emit_search(self):

        self.searchChanged.emit(
            self.edit.text()
        )

    # =========================================================

    def _submit(self):

        self.searchSubmitted.emit(
            self.edit.text()
        )

    # =========================================================

    def text(self):

        return self.edit.text()

    # =========================================================

    def setText(self, text):

        self.edit.setText(text)

    # =========================================================

    def clear(self):

        self.edit.clear()

        self.cleared.emit()

    # =========================================================

    def setPlaceholder(self, text):

        self.edit.setPlaceholderText(text)

    # =========================================================

    def setDelay(self, ms):

        self.delay = ms

    # =========================================================

    def setFocus(self):

        self.edit.setFocus()

    # =========================================================

    def selectAll(self):

        self.edit.selectAll()