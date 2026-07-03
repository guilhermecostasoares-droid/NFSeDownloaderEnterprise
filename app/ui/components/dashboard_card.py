from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
)


class DashboardCard(QFrame):
    """
    Card reutilizável para KPIs do sistema.

    Exemplo:

        DashboardCard(
            title="XML Baixados",
            value="1520",
            icon="📄",
            color="#2E86DE",
            footer="+18 hoje"
        )
    """

    def __init__(
        self,
        title: str,
        value: str = "0",
        icon: str = "📄",
        color: str = "#2E86DE",
        footer: str = "",
    ):
        super().__init__()

        self.color = color

        self.setObjectName("DashboardCard")

        self.setMinimumHeight(135)
        self.setMaximumHeight(150)

        self.setSizePolicy(
            QSizePolicy.Expanding,
            QSizePolicy.Fixed,
        )

        self._create_shadow()

        layout = QVBoxLayout(self)

        layout.setContentsMargins(18, 18, 18, 18)

        layout.setSpacing(8)

        # =====================================================
        # Header
        # =====================================================

        header = QHBoxLayout()

        self.iconLabel = QLabel(icon)

        self.iconLabel.setFont(
            QFont("Segoe UI Emoji", 18)
        )

        self.titleLabel = QLabel(title)

        self.titleLabel.setStyleSheet("""
            font-size:13px;
            color:#666666;
            font-weight:600;
        """)

        header.addWidget(self.iconLabel)

        header.addSpacing(8)

        header.addWidget(self.titleLabel)

        header.addStretch()

        layout.addLayout(header)

        # =====================================================
        # Valor
        # =====================================================

        self.valueLabel = QLabel(value)

        self.valueLabel.setFont(
            QFont("Segoe UI", 28, QFont.Bold)
        )

        self.valueLabel.setStyleSheet(
            f"color:{self.color};"
        )

        layout.addWidget(self.valueLabel)

        # =====================================================
        # Rodapé
        # =====================================================

        self.footerLabel = QLabel(footer)

        self.footerLabel.setStyleSheet("""
            color:#888888;
            font-size:11px;
        """)

        layout.addStretch()

        layout.addWidget(self.footerLabel)

    # =========================================================

    def _create_shadow(self):

        shadow = QGraphicsDropShadowEffect()

        shadow.setBlurRadius(22)

        shadow.setXOffset(0)

        shadow.setYOffset(2)

        shadow.setColor(
            QColor(0, 0, 0, 45)
        )

        self.setGraphicsEffect(shadow)

    # =========================================================

    def setValue(self, value):

        self.valueLabel.setText(str(value))

    def value(self):

        return self.valueLabel.text()

    # =========================================================

    def setFooter(self, text):

        self.footerLabel.setText(text)

    # =========================================================

    def setTitle(self, title):

        self.titleLabel.setText(title)

    # =========================================================

    def setIcon(self, icon):

        self.iconLabel.setText(icon)

    # =========================================================

    def setColor(self, color):

        self.color = color

        self.valueLabel.setStyleSheet(
            f"color:{color};"
        )