from PySide6.QtWidgets import QStackedWidget


class NavigationManager:
    def __init__(self):
        self.stack = QStackedWidget()
        self.pages = []
        self.page_map = {}

    def add_page(self, name: str, widget):
        """Adiciona uma nova página."""
        self.pages.append(widget)
        self.page_map[name] = widget
        self.stack.addWidget(widget)

    def show(self, name: str):
        """Exibe uma página pelo nome."""
        if name in self.page_map:
            self.stack.setCurrentWidget(self.page_map[name])

    def show_index(self, index: int):
        """Exibe uma página pelo índice."""
        if 0 <= index < self.stack.count():
            self.stack.setCurrentIndex(index)

    def count(self):
        return self.stack.count()