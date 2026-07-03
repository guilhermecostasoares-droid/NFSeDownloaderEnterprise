from PySide6.QtCore import (
    QEasingCurve,
    Property,
    QPropertyAnimation,
    QTimer,
)

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
)


class NotificationWidget(QFrame):
    """
    Notificação corporativa reutilizável.

    Tipos:

        info()
        success()
        warning()
        error()

    """

    COLORS = {
        "info": "#3498DB",
        "success": "#27AE60",
        "warning": "#F39C12",
        "error": "#E74C3C",
    }

    ICONS = {
        "info": "ℹ",
        "success": "✔",
        "warning": "⚠",
        "error": "✖",
    }

    def __init__(self):

        super().__init__()

        self.setObjectName("NotificationWidget")

        self.opacityEffect = QGraphicsOpacityEffect(self)

        self.setGraphicsEffect(self.opacityEffect)

        self.opacityEffect.setOpacity(0)

        layout = QHBoxLayout(self)

        layout.setContentsMargins(15, 10, 15, 10)

        layout.setSpacing(12)

        self.iconLabel = QLabel("ℹ")
        self.iconLabel.setObjectName("NotificationIcon")

        layout.addWidget(self.iconLabel)

        self.messageLabel = QLabel("")
        self.messageLabel.setWordWrap(True)
        self.messageLabel.setObjectName("NotificationMessage")

        layout.addWidget(self.messageLabel)

        layout.addStretch()

        self.closeButton = QPushButton("✕")
        self.closeButton.setObjectName("NotificationClose")

        self.closeButton.clicked.connect(self.hide_notification)

        layout.addWidget(self.closeButton)

        self.anim = QPropertyAnimation(
            self.opacityEffect,
            b"opacity",
        )

        self.anim.setDuration(250)

        self.anim.setEasingCurve(
            QEasingCurve.OutCubic
        )

        self.timer = QTimer()

        self.timer.setSingleShot(True)

        self.timer.timeout.connect(
            self.hide_notification
        )

        self.hide()

    # =========================================================

    def show_message(
        self,
        message,
        kind="info",
        timeout=3500,
    ):

        color = self.COLORS.get(kind, "#3498DB")

        icon = self.ICONS.get(kind, "ℹ")

        self.iconLabel.setText(icon)

        self.messageLabel.setText(message)

        self.setStyleSheet(f"""
            #NotificationWidget{{
                background:{color};
                border-radius:10px;
            }}

            QLabel{{
                background:transparent;
                color:white;
                font-size:12px;
            }}

            QPushButton{{
                border:none;
                background:transparent;
                color:white;
                font-size:14px;
            }}

            QPushButton:hover{{
                background:rgba(255,255,255,0.15);
            }}
        """)

        self.show()

        self.raise_()

        self.anim.stop()

        self.anim.setStartValue(0)

        self.anim.setEndValue(1)

        self.anim.start()

        self.timer.start(timeout)

    # =========================================================

    def hide_notification(self):

        self.anim.stop()

        self.anim.setStartValue(
            self.opacityEffect.opacity()
        )

        self.anim.setEndValue(0)

        self.anim.finished.connect(self.hide)

        self.anim.start()

    # =========================================================

    def info(self, message):

        self.show_message(message, "info")

    # =========================================================

    def success(self, message):

        self.show_message(message, "success")

    # =========================================================

    def warning(self, message):

        self.show_message(message, "warning")

    # =========================================================

    def error(self, message):

        self.show_message(message, "error")