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
            "SGQ",
            "Sistema de Gestao da Qualidade",
            "ISO, evidencias, NCs, requisitos AMB2026 e homologacao operacional.",
            "module_sgq",
        ),
        (
            "FT",
            "Implantacao de novo armazem (Footprint)",
            "Cronograma, milestones, status reports e go-live de footprint.",
            "module_footprint",
        ),
        (
            "EQ",
            "Governanca de Equipamentos",
            "Cadastro, homologacao GA AM, manutencoes, pecas e checklists de startup.",
            "module_equipamentos",
        ),
        (
            "SST",
            "Saude e Seguranca",
            "DDS, EPI, ocorrencias, inspecao de patio, treinamentos e operadores.",
            "module_sst",
        ),
        (
            "EST",
            "Qualidade de Estocagem",
            "Gestão de Estoque, FIFO, P/C/E, inventario rotativo e historia do lote.",
            "module_estoque",
        ),
        (
            "CHK",
            "Checklists Operacionais",
            "Entrada, saida, veiculo/EPI e checklist normalizado (modelo TSG).",
            "module_checklists",
        ),
        (
            "TRN",
            "Gestao de Materiais em Transito",
            "Painel previsto x recebido, transportes ativos e notas fiscais.",
            "module_transito",
        ),
        (
            "MET",
            "Metodologias e Interacao Operacional",
            "Agenda, SAP Fiori, janelas, frota e cadastros operacionais.",
            "module_metodologias",
        ),
        (
            "KPI",
            "Gestao Operacional e Indicadores",
            "KPIs, metas, bom-dia operacional, avaliacao mensal e RO.",
            "module_indicadores",
        ),
        (
            "NF",
            "NFS-e e Inputs",
            "Gestao fiscal de servico e modelos de input para Neon.",
            "module_suporte",
        ),
    )

    def __init__(self):
        super().__init__()
        self.setObjectName("MainMenuPage")
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(34, 30, 34, 30)
        layout.setSpacing(22)

        eyebrow = QLabel("EXPEDIRE ENTERPRISE")
        eyebrow.setObjectName("MenuEyebrow")
        title = QLabel("Menu Principal")
        title.setObjectName("MenuTitle")
        subtitle = QLabel("Escolha uma area de trabalho para acessar as tarefas correspondentes.")
        subtitle.setWordWrap(True)
        subtitle.setObjectName("MenuSubtitle")
        layout.addWidget(eyebrow)
        layout.addWidget(title)
        layout.addWidget(subtitle)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 12, 0)
        content_layout.setSpacing(0)

        grid = QGridLayout()
        grid.setSpacing(18)
        for index, (icon, title_text, description, route) in enumerate(self.MODULES):
            card = MenuCard(
                icon=icon,
                title=title_text,
                description=description,
                route=route,
            )
            card.activated.connect(self.routeRequested.emit)
            grid.addWidget(card, index // 2, index % 2)
        content_layout.addLayout(grid)
        content_layout.addStretch()

        scroll.setWidget(content)
        layout.addWidget(scroll, 1)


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
        "motoristas",
        "veiculos_unificados",
        "transportadores",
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
            if not self._is_primary_option(option):
                continue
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
