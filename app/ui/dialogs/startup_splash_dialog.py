"""Splash pós-login com progresso do warmup do Terminal/Neon."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QLabel,
    QProgressBar,
    QVBoxLayout,
)


class StartupSplashDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Expedire Enterprise")
        self.setModal(True)
        self.setWindowFlags(
            Qt.WindowType.Dialog
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setFixedSize(440, 180)
        self.setObjectName("StartupSplashDialog")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(28, 28, 28, 28)
        layout.setSpacing(12)

        title = QLabel("Expedire Enterprise")
        title.setObjectName("StartupSplashTitle")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 20px; font-weight: 700; color: #1a2332;")
        layout.addWidget(title)

        self.status_label = QLabel("Preparando o sistema…")
        self.status_label.setObjectName("StartupSplashStatus")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.status_label.setStyleSheet("color: #5c6778; font-size: 13px;")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setValue(0)
        self.progress.setTextVisible(True)
        layout.addWidget(self.progress)

        tip = QLabel("Aquecendo conexão e dados operacionais frequentes.")
        tip.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tip.setStyleSheet("color: #94a3b8; font-size: 11px;")
        layout.addWidget(tip)

    def set_progress(self, percent: int, message: str = ""):
        value = max(0, min(100, int(percent)))
        self.progress.setValue(value)
        if message:
            self.status_label.setText(str(message))
