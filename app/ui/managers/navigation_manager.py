from PySide6.QtWidgets import QStackedWidget


class NavigationManager:

    def __init__(self):
        self.stack = QStackedWidget()
        self.pages = {}

    def add_page(self, name, widget):
        self.pages[name] = widget
        self.stack.addWidget(widget)

    def show(self, name):
        if name in self.pages:
            self.stack.setCurrentWidget(self.pages[name])