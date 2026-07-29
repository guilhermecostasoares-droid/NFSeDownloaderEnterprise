from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

FISCAL_REGISTRATIONS = (
    (
        "REL",
        "Relacionamentos",
        "Clientes, pagadores, transportadoras, fornecedores e demais partes usadas como tomador, emitente ou parceiro fiscal.",
        "erp_parties",
    ),
    (
        "PFE",
        "Perfis de emissao fiscal",
        "Padroes por empresa, filial, tipo de documento, ambiente, serie, emitente e parametros fiscais.",
        "erp_fiscal_profiles",
    ),
    (
        "CTE",
        "Perfis de emissao CT-e",
        "Perfil usado no CT-e em lote: emitente, IE, CFOP, CST, serie, modal e tomador por filial.",
        "erp_cte_profiles",
    ),
    (
        "NFE",
        "Perfis NF-e",
        "Configuracao NF-e filtrada para a filial ativa.",
        "erp_fiscal_profiles_nfe",
    ),
    (
        "NFS",
        "Perfis NFS-e",
        "Configuracao NFS-e por filial, municipio/provedor, inscricao municipal e codigo de servico.",
        "erp_fiscal_profiles_nfse",
    ),
    (
        "A1",
        "Certificados fiscais",
        "Metadados dos certificados por filial. Senhas permanecem fora do banco.",
        "erp_fiscal_certificates",
    ),
    (
        "SER",
        "Series fiscais",
        "Modelo, serie, ambiente e proximo numero por tipo de documento.",
        "erp_fiscal_series",
    ),
)


class FiscalRegistrationCard(QFrame):
    activated = Signal(str, object)

    def __init__(self, *, icon: str, title: str, description: str, route: str, parent=None):
        super().__init__(parent)
        self.route = route
        self.setObjectName("FiscalRegistrationCard")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(132)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 14, 16, 14)
        layout.setSpacing(8)

        top = QHBoxLayout()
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

        action = QLabel("Abrir")
        action.setObjectName("MenuCardAction")
        action.setAlignment(Qt.AlignmentFlag.AlignRight)

        layout.addLayout(top)
        layout.addWidget(description_label, 1)
        layout.addWidget(action)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.activated.emit(self.route, {})
        super().mouseReleaseEvent(event)


class CadastrosPage(QWidget):
    routeRequested = Signal(str, object)

    def __init__(self, controller=None):
        super().__init__()
        self.controller = controller
        self.setObjectName("CadastrosPage")
        self._build_ui()

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        header = QHBoxLayout()
        title_block = QVBoxLayout()
        title_block.setSpacing(4)

        title = QLabel("Cadastros fiscais")
        title.setObjectName("CadastrosTitle")
        title.setStyleSheet("font-size: 22px; font-weight: 700; color: #18212F;")

        subtitle = QLabel(
            "Cadastros fiscais usam a base unificada de Relacionamentos e os parametros "
            "de emissao separados por empresa e filial."
        )
        subtitle.setWordWrap(True)
        subtitle.setStyleSheet("color: #5c6778; font-size: 13px;")

        title_block.addWidget(title)
        title_block.addWidget(subtitle)
        header.addLayout(title_block, 1)

        relationship_button = QPushButton("Abrir Relacionamentos")
        relationship_button.setMinimumHeight(38)
        relationship_button.setCursor(Qt.CursorShape.PointingHandCursor)
        relationship_button.clicked.connect(lambda: self.routeRequested.emit("erp_parties", {}))
        header.addWidget(relationship_button, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(header)

        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(12)

        for index, (icon, title_text, description, route) in enumerate(FISCAL_REGISTRATIONS):
            card = FiscalRegistrationCard(
                icon=icon,
                title=title_text,
                description=description,
                route=route,
            )
            card.activated.connect(self.routeRequested.emit)
            grid.addWidget(card, index // 3, index % 3)

        layout.addLayout(grid)
        layout.addStretch(1)
