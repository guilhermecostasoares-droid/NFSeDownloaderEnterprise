from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)


class MenuCard(QFrame):
    activated = Signal(str, object)

    def __init__(
        self,
        *,
        icon: str,
        title: str,
        description: str,
        route: str,
        route_args: dict | None = None,
        parent=None,
    ):
        super().__init__(parent)
        self.route = route
        self.route_args = route_args or {}
        self.setObjectName("MenuCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(156)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(10)

        top = QHBoxLayout()
        top.setSpacing(10)

        icon_label = QLabel(icon)
        icon_label.setObjectName("MenuCardIcon")
        icon_label.setFixedSize(42, 42)
        icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        title_label = QLabel(title)
        title_label.setObjectName("MenuCardTitle")
        title_label.setWordWrap(True)

        top.addWidget(icon_label)
        top.addWidget(title_label, 1)

        description_label = QLabel(description)
        description_label.setObjectName("MenuCardDescription")
        description_label.setWordWrap(True)

        action_label = QLabel("Abrir")
        action_label.setObjectName("MenuCardAction")
        action_label.setAlignment(Qt.AlignmentFlag.AlignRight)

        layout.addLayout(top)
        layout.addWidget(description_label, 1)
        layout.addWidget(action_label)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.activated.emit(self.route, self.route_args)
        super().mouseReleaseEvent(event)


class MainMenuPage(QWidget):
    routeRequested = Signal(str, object)

    MODULES = (
        (
            "OP",
            "Operacional",
            "Terminal, armazem, expedicao, viagens e circulacao de veiculos.",
            "module_operacional",
        ),
        (
            "FIN",
            "Financeiro",
            "NFS-e, contas a pagar, contas a receber e documentos fiscais.",
            "module_financeiro",
        ),
        (
            "RH",
            "RH",
            "Colaboradores, operadores, treinamentos, EPI, DDS e ocorrencias.",
            "module_rh",
        ),
        (
            "CTL",
            "Controladoria",
            "Indicadores, metas, auditorias, SGQ, custos e plano de contas.",
            "module_controladoria",
        ),
        (
            "CAD",
            "Cadastros",
            "Relacionamentos, fornecedores, materiais e carga inicial de dados.",
            "module_cadastros",
        ),
        (
            "COM",
            "Comercial",
            "Oportunidades, contratos, clientes, rotas e previsao de receita.",
            "module_comercial",
        ),
        (
            "CFG",
            "Configuracoes",
            "Parametros fiscais, certificados, series, inputs e administracao.",
            "module_configuracoes",
        ),
    )

    def __init__(self):
        super().__init__()
        self.setObjectName("MainMenuPage")
        self.tree: QTreeWidget | None = None
        self.preview_title: QLabel | None = None
        self.preview_subtitle: QLabel | None = None
        self.preview_hint: QLabel | None = None
        self.preview_open_button: QPushButton | None = None
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(12)

        eyebrow = QLabel("EXPEDIRE ENTERPRISE")
        eyebrow.setObjectName("MenuEyebrow")
        title = QLabel("Menu Principal")
        title.setObjectName("MenuTitle")
        subtitle = QLabel("Navegue pelos modulos, grupos e telas em uma arvore compacta.")
        subtitle.setWordWrap(True)
        subtitle.setObjectName("MenuSubtitle")
        layout.addWidget(eyebrow)
        layout.addWidget(title)
        layout.addWidget(subtitle)

        body = QHBoxLayout()
        body.setSpacing(14)

        self.tree = QTreeWidget()
        self.tree.setObjectName("MainNavigationTree")
        self.tree.setHeaderHidden(True)
        self.tree.setRootIsDecorated(True)
        self.tree.setAnimated(True)
        self.tree.setIndentation(18)
        self.tree.setMinimumWidth(300)
        self.tree.setMaximumWidth(420)
        self.tree.itemClicked.connect(self._on_tree_item_clicked)
        self.tree.itemActivated.connect(self._on_tree_item_activated)
        self.tree.itemSelectionChanged.connect(self._on_tree_selection_changed)
        self._populate_tree()

        preview = QFrame()
        preview.setObjectName("MenuPreviewPanel")
        preview_layout = QVBoxLayout(preview)
        preview_layout.setContentsMargins(22, 20, 22, 20)
        preview_layout.setSpacing(8)
        self.preview_title = QLabel("Modulos")
        self.preview_title.setObjectName("MenuPreviewTitle")
        self.preview_title.setWordWrap(True)
        self.preview_subtitle = QLabel("Abra um grupo na arvore e selecione a tela desejada.")
        self.preview_subtitle.setObjectName("MenuPreviewSubtitle")
        self.preview_subtitle.setWordWrap(True)
        self.preview_hint = QLabel("Duplo clique tambem abre itens de navegacao.")
        self.preview_hint.setObjectName("MenuPreviewHint")
        self.preview_hint.setWordWrap(True)
        self.preview_open_button = QPushButton("Abrir")
        self.preview_open_button.setObjectName("PrimaryButton")
        self.preview_open_button.setMinimumHeight(34)
        self.preview_open_button.clicked.connect(self._open_current_item)
        self.preview_open_button.setEnabled(False)
        preview_layout.addWidget(self.preview_title)
        preview_layout.addWidget(self.preview_subtitle)
        preview_layout.addSpacing(8)
        preview_layout.addWidget(self.preview_hint)
        preview_layout.addWidget(self.preview_open_button, alignment=Qt.AlignmentFlag.AlignLeft)
        preview_layout.addStretch()

        body.addWidget(self.tree, 0)
        body.addWidget(preview, 1)
        layout.addLayout(body, 1)

    def _populate_tree(self):
        if self.tree is None:
            return

        from app.ui.windows.amb_module_menus import amb_module_pages

        self.tree.clear()
        root = QTreeWidgetItem(["Modulos"])
        root.setData(0, Qt.ItemDataRole.UserRole, None)
        root.setData(0, Qt.ItemDataRole.UserRole + 1, {})
        root.setData(0, Qt.ItemDataRole.UserRole + 2, "Todas as areas de trabalho do Expedire.")
        self.tree.addTopLevelItem(root)

        module_map = {route: (icon, title, description) for icon, title, description, route in self.MODULES}
        for route_key, (title, subtitle, options) in amb_module_pages().items():
            icon, _title, description = module_map.get(route_key, ("MOD", title, subtitle))
            module_item = QTreeWidgetItem([f"{icon}  {title}"])
            module_item.setData(0, Qt.ItemDataRole.UserRole, route_key)
            module_item.setData(0, Qt.ItemDataRole.UserRole + 1, {})
            module_item.setData(0, Qt.ItemDataRole.UserRole + 2, description or subtitle)
            root.addChild(module_item)

            for topic, topic_options in self._group_options_by_topic(options):
                topic_item = QTreeWidgetItem([topic])
                topic_item.setData(0, Qt.ItemDataRole.UserRole, None)
                topic_item.setData(0, Qt.ItemDataRole.UserRole + 1, {})
                topic_item.setData(
                    0,
                    Qt.ItemDataRole.UserRole + 2,
                    f"{len(topic_options)} telas em {topic}.",
                )
                module_item.addChild(topic_item)

                for option in topic_options:
                    title_text = str(option.get("title") or "Sem titulo")
                    option_item = QTreeWidgetItem([f"{option.get('icon', '')}  {title_text}".strip()])
                    option_item.setData(0, Qt.ItemDataRole.UserRole, option.get("route"))
                    option_item.setData(0, Qt.ItemDataRole.UserRole + 1, option.get("route_args") or {})
                    option_item.setData(0, Qt.ItemDataRole.UserRole + 2, option.get("description") or "")
                    topic_item.addChild(option_item)

        root.setExpanded(True)
        for index in range(root.childCount()):
            root.child(index).setExpanded(index < 2)
        self.tree.setCurrentItem(root)

    def _group_options_by_topic(self, options: tuple[dict, ...]) -> list[tuple[str, list[dict]]]:
        grouped: list[tuple[str, list[dict]]] = []
        by_topic: dict[str, list[dict]] = {}
        for option in options:
            topic = str(option.get("topic") or "Geral")
            if topic not in by_topic:
                by_topic[topic] = []
                grouped.append((topic, by_topic[topic]))
            by_topic[topic].append(option)
        return grouped

    def _on_tree_item_clicked(self, item: QTreeWidgetItem, _column: int):
        self._update_preview(item)
        if item.childCount() == 0:
            self._activate_item(item)

    def _on_tree_selection_changed(self):
        if self.tree is None:
            return
        item = self.tree.currentItem()
        if item is not None:
            self._update_preview(item)

    def _on_tree_item_activated(self, item: QTreeWidgetItem, _column: int):
        self._activate_item(item)

    def _open_current_item(self):
        if self.tree is None:
            return
        item = self.tree.currentItem()
        if item is not None:
            self._activate_item(item)

    def _activate_item(self, item: QTreeWidgetItem):
        route = item.data(0, Qt.ItemDataRole.UserRole)
        if not route:
            item.setExpanded(not item.isExpanded())
            return
        args = item.data(0, Qt.ItemDataRole.UserRole + 1)
        self.routeRequested.emit(str(route), args if isinstance(args, dict) else {})

    def _update_preview(self, item: QTreeWidgetItem):
        if (
            self.preview_title is None
            or self.preview_subtitle is None
            or self.preview_hint is None
            or self.preview_open_button is None
        ):
            return
        text = item.text(0)
        route = item.data(0, Qt.ItemDataRole.UserRole)
        description = item.data(0, Qt.ItemDataRole.UserRole + 2) or ""
        self.preview_title.setText(text)
        self.preview_subtitle.setText(str(description))
        self.preview_hint.setText("Abra para ver a tabela ou tela correspondente." if route else "Expanda para ver os itens.")
        self.preview_open_button.setEnabled(bool(route))


class ModuleMenuPage(QWidget):
    routeRequested = Signal(str, object)

    PRIMARY_ROUTES = {
        "dashboard",
        "estoque_dashboard",
        "transportes_dashboard",
        "management",
        "issuer",
        "equipment",
        "inputs",
        "erp_admin",
        "erp_parties",
        "erp_cost_centers",
        "erp_chart_accounts",
        "erp_contracts",
        "erp_drivers",
        "erp_vehicles",
        "erp_routes",
        "erp_trips",
        "erp_trip_cte_links",
        "erp_trip_document_links",
        "erp_trip_readiness",
        "erp_trip_from_cte",
        "erp_maintenance",
        "erp_payables",
        "erp_receivables",
        "erp_employees",
        "erp_opportunities",
        "erp_transport_docs",
        "erp_cte_manual",
        "erp_cte_batch",
        "erp_cte_profiles",
        "erp_cte_batches",
        "erp_cte_linked_invoices",
        "erp_cte_sync",
        "erp_cte_sync_states",
        "erp_fiscal_certificates",
        "erp_fiscal_series",
        "erp_fiscal_attempts",
    }
    PRIMARY_VIEW_IDS = {
        "home",
        "programacoes",
        "transportes_unificados",
        "checklist_normalizado",
        "estoque_atual",
        "eventos_lote",
        "transportes_terminal",
        "materiais_em_transito",
        "equipamentos_manutencoes",
        "equipamentos_checklists_empilhadeiras",
        "sgq_certificacoes",
        "sst_dds",
        "inventario_rotativo",
        "kpis_operacionais",
    }

    def __init__(self, *, title: str, subtitle: str, options: tuple[dict, ...]):
        super().__init__()
        self.title = title
        self.subtitle = subtitle
        self.options = options
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(34, 30, 34, 30)
        layout.setSpacing(18)

        header = QHBoxLayout()
        title_block = QVBoxLayout()
        title_block.setSpacing(3)
        eyebrow = QLabel("AREA DE TRABALHO")
        eyebrow.setObjectName("MenuEyebrow")
        title = QLabel(self.title)
        title.setObjectName("MenuTitle")
        subtitle = QLabel(self.subtitle)
        subtitle.setWordWrap(True)
        subtitle.setObjectName("MenuSubtitle")
        title_block.addWidget(eyebrow)
        title_block.addWidget(title)
        title_block.addWidget(subtitle)
        header.addLayout(title_block, 1)

        back = QPushButton("Voltar ao menu")
        back.setObjectName("SecondaryButton")
        back.setMinimumHeight(36)
        back.clicked.connect(lambda: self.routeRequested.emit("main_menu", {}))
        header.addWidget(back)
        layout.addLayout(header)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(20)

        for topic, options in self._grouped_options():
            section = QLabel(topic)
            section.setObjectName("MenuSectionTitle")
            section.setStyleSheet(
                "font-size: 14px; font-weight: 800; color: #334155; "
                "padding: 6px 0 0 2px;"
            )
            content_layout.addWidget(section)

            grid = QGridLayout()
            grid.setSpacing(14)
            for index, option in enumerate(options):
                card = MenuCard(
                    icon=option["icon"],
                    title=option["title"],
                    description=option["description"],
                    route=option["route"],
                    route_args=option.get("route_args") or {},
                )
                card.activated.connect(self.routeRequested.emit)
                grid.addWidget(card, index // 3, index % 3)
            content_layout.addLayout(grid)

        content_layout.addStretch()
        scroll.setWidget(content)
        layout.addWidget(scroll, 1)

    def _grouped_options(self) -> list[tuple[str, list[dict]]]:
        groups: list[tuple[str, list[dict]]] = []
        by_topic: dict[str, list[dict]] = {}
        for option in self.options:
            topic = str(option.get("topic") or self._topic_for_option(option))
            if topic not in by_topic:
                by_topic[topic] = []
                groups.append((topic, by_topic[topic]))
            by_topic[topic].append(option)
        return groups

    def _is_primary_option(self, option: dict) -> bool:
        route = str(option.get("route") or "")
        if route in self.PRIMARY_ROUTES:
            return True
        if route.endswith("_dashboard"):
            return True
        view_id = str((option.get("route_args") or {}).get("view_id") or "")
        return view_id in self.PRIMARY_VIEW_IDS

    def _topic_for_option(self, option: dict) -> str:
        route = str(option.get("route") or "")
        if route.endswith("_dashboard") or "dashboard" in str(option.get("title") or "").casefold():
            return "Paineis analiticos"
        module = self.title.casefold()
        title = str(option.get("title") or "").casefold()
        view_id = str((option.get("route_args") or {}).get("view_id") or "").casefold()
        text = f"{title} {view_id}"

        if "nota fiscal" in module:
            if any(token in text for token in ("painel", "gestao de nfs", "emissao")):
                return "Operacao fiscal"
            if any(token in text for token in ("historico", "relatorio")):
                return "Consultas e relatorios"
            return "Cadastros e parametros"

        if "estoque" in module or "estocagem" in module:
            if any(token in text for token in ("estoque", "coleta", "historia", "transportes")):
                return "Operacao de lotes"
            if any(token in text for token in ("moviment", "invent", "prioridades")):
                return "Controle e inventario"
            return "Cadastros e devolucoes"

        if "agendamento" in module:
            if any(token in text for token in ("agenda", "programa", "cargas", "transportes", "coletas", "fila")):
                return "Operacao e fila"
            if "janela" in text:
                return "Janelas"
            if "checklist" in text:
                return "Checklists operacionais"
            return "Governanca operacional"

        if "terminal" in module:
            if any(token in text for token in ("cadastro de equipamentos", "operadores", "usuarios")):
                return "Cadastros"
            if any(token in text for token in ("manutenc", "inspec", "checklist")):
                return "Rotina operacional"
            return "Governanca de equipamentos"

        if "transporte" in module or "transito" in module:
            if any(token in text for token in ("motoristas", "veiculos", "transportadores")):
                return "Frota e condutores"
            return "Documentos e cadastros"

        return "Geral"
