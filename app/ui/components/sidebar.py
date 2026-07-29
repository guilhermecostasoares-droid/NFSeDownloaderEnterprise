from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QFrame,
    QLabel,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from app.ui.brand import mark_path


class Sidebar(QFrame):

    pageChanged = Signal(str)
    routeRequested = Signal(str, object)

    MENUS = [
        ("MENU", "Menu Principal", "main_menu"),
        ("IN", "Inputs", "inputs"),
        ("CFG", "Configurações", "settings"),
        ("INFO", "Sobre", "about"),
    ]

    def __init__(self):
        super().__init__()

        self.setObjectName("Sidebar")
        self._expanded = True
        self.setFixedWidth(248)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 22, 18, 18)
        layout.setSpacing(10)

        self.toggle_button = QPushButton("<<")
        self.toggle_button.setObjectName("SidebarToggle")
        self.toggle_button.setToolTip("Recolher menu")
        self.toggle_button.setFixedSize(38, 34)
        self.toggle_button.clicked.connect(self.toggle)
        layout.addWidget(self.toggle_button, alignment=Qt.AlignmentFlag.AlignRight)

        self.logo = QLabel("EXPEDIRE")
        self.logo.setObjectName("SidebarLogo")
        self.logo.setAlignment(Qt.AlignmentFlag.AlignLeft)

        self.logo_mark = QLabel()
        self.logo_mark.setObjectName("SidebarMark")
        self.logo_mark.setFixedSize(48, 48)
        self.logo_mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        pixmap = QPixmap(mark_path())
        if not pixmap.isNull():
            self.logo_mark.setPixmap(
                pixmap.scaled(
                    48,
                    48,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )

        self.subtitle = QLabel("Enterprise Operations")
        self.subtitle.setObjectName("SidebarSubtitle")
        self.subtitle.setAlignment(Qt.AlignmentFlag.AlignLeft)

        layout.addWidget(self.logo_mark)
        layout.addWidget(self.logo)
        layout.addWidget(self.subtitle)
        layout.addSpacing(18)

        self.buttons = []

        for index, (icon, text, _page_key) in enumerate(self.MENUS):
            button = QPushButton(f"{icon}  {text}")
            button.setObjectName("SidebarButton")
            button.setCursor(Qt.PointingHandCursor)
            button.setMinimumHeight(44)
            button.clicked.connect(lambda checked=False, i=index: self.change_page(i))
            layout.addWidget(button)
            self.buttons.append(button)

        self.tree = QTreeWidget()
        self.tree.setObjectName("SidebarNavigationTree")
        self.tree.setHeaderHidden(True)
        self.tree.setRootIsDecorated(True)
        self.tree.setAnimated(True)
        self.tree.setIndentation(14)
        self.tree.itemClicked.connect(self._on_tree_item_clicked)
        self.tree.itemActivated.connect(self._on_tree_item_activated)
        self._populate_tree()
        layout.addWidget(self.tree, 1)

        layout.addStretch()

        self.version = QLabel("Expedire 2026")
        self.version.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.version.setObjectName("SidebarVersion")

        layout.addWidget(self.version)

        self.change_page(0)
        self.set_expanded(False)

    def toggle(self):
        self.set_expanded(not self._expanded)

    def set_expanded(self, expanded: bool):
        self._expanded = bool(expanded)
        self.setFixedWidth(248 if self._expanded else 72)
        self.toggle_button.setText("<<" if self._expanded else ">>")
        self.toggle_button.setToolTip("Recolher menu" if self._expanded else "Exibir menu")
        self.logo.setText("EXPEDIRE" if self._expanded else "EX")
        self.logo.setVisible(self._expanded)
        size = 52 if self._expanded else 40
        self.logo_mark.setFixedSize(size, size)
        self.logo.setAlignment(
            Qt.AlignmentFlag.AlignLeft if self._expanded else Qt.AlignmentFlag.AlignCenter
        )
        self.subtitle.setVisible(self._expanded)
        self.version.setVisible(self._expanded)
        for button, (icon, text, _key) in zip(self.buttons, self.MENUS, strict=False):
            button.setText(f"{icon}  {text}" if self._expanded else icon)
            button.setToolTip(text)
            button.setVisible(not self._expanded)
        self.tree.setVisible(self._expanded)

    def change_page(self, index):
        page_key = self.MENUS[index][2]
        self.pageChanged.emit(page_key)

        for i, button in enumerate(self.buttons):
            button.setProperty("active", i == index)
            button.style().unpolish(button)
            button.style().polish(button)

    def select_page(self, page_key: str):
        for index, (_, _, key) in enumerate(self.MENUS):
            if key == page_key:
                self.change_page(index)
                return

    def _populate_tree(self):
        from app.ui.pages.main_menu_page import MainMenuPage
        from app.ui.windows.amb_module_menus import amb_module_pages

        self.tree.clear()
        shortcuts = QTreeWidgetItem(["Atalhos"])
        shortcuts.setData(0, Qt.ItemDataRole.UserRole, None)
        self.tree.addTopLevelItem(shortcuts)
        for icon, text, route in self.MENUS:
            item = QTreeWidgetItem([f"{icon}  {text}"])
            item.setData(0, Qt.ItemDataRole.UserRole, route)
            item.setData(0, Qt.ItemDataRole.UserRole + 1, {})
            shortcuts.addChild(item)

        root = QTreeWidgetItem(["Modulos"])
        root.setData(0, Qt.ItemDataRole.UserRole, None)
        self.tree.addTopLevelItem(root)

        module_map = {route: (icon, title) for icon, title, _description, route in MainMenuPage.MODULES}
        for route_key, (title, _subtitle, options) in amb_module_pages().items():
            icon, _title = module_map.get(route_key, ("MOD", title))
            module_item = QTreeWidgetItem([f"{icon}  {title}"])
            module_item.setData(0, Qt.ItemDataRole.UserRole, route_key)
            module_item.setData(0, Qt.ItemDataRole.UserRole + 1, {})
            root.addChild(module_item)

            by_topic: dict[str, list[dict]] = {}
            topic_order: list[str] = []
            for option in options:
                topic = str(option.get("topic") or "Geral")
                if topic not in by_topic:
                    by_topic[topic] = []
                    topic_order.append(topic)
                by_topic[topic].append(option)

            for topic in topic_order:
                topic_item = QTreeWidgetItem([topic])
                topic_item.setData(0, Qt.ItemDataRole.UserRole, None)
                module_item.addChild(topic_item)
                for option in by_topic[topic]:
                    text = str(option.get("title") or "Sem titulo")
                    leaf = QTreeWidgetItem([f"{option.get('icon', '')}  {text}".strip()])
                    leaf.setData(0, Qt.ItemDataRole.UserRole, option.get("route"))
                    leaf.setData(0, Qt.ItemDataRole.UserRole + 1, option.get("route_args") or {})
                    topic_item.addChild(leaf)

        shortcuts.setExpanded(True)
        root.setExpanded(True)

    def _on_tree_item_clicked(self, item: QTreeWidgetItem, _column: int):
        if item.childCount() == 0:
            self._activate_tree_item(item)

    def _on_tree_item_activated(self, item: QTreeWidgetItem, _column: int):
        self._activate_tree_item(item)

    def _activate_tree_item(self, item: QTreeWidgetItem):
        route = item.data(0, Qt.ItemDataRole.UserRole)
        if not route:
            item.setExpanded(not item.isExpanded())
            return
        args = item.data(0, Qt.ItemDataRole.UserRole + 1)
        self.routeRequested.emit(str(route), args if isinstance(args, dict) else {})
