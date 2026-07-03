from PySide6.QtCore import (
    Qt,
    QRectF,
)

from PySide6.QtGui import (
    QColor,
    QFont,
    QPainter,
    QPen,
)

from PySide6.QtWidgets import QWidget


class ProgressRing(QWidget):
    """
    Indicador circular de progresso.

    Exemplo:

        ring = ProgressRing()

        ring.setValue(35)
    """

    def __init__(
        self,
        diameter=140,
        thickness=10,
        color="#2E86DE",
    ):

        super().__init__()

        self._value = 0

        self._diameter = diameter

        self._thickness = thickness

        self._color = QColor(color)

        self.setFixedSize(
            diameter,
            diameter,
        )

    # =========================================================

    def value(self):

        return self._value

    # =========================================================

    def setValue(self, value):

        value = max(0, min(100, value))

        self._value = value

        self.update()

    # =========================================================

    def paintEvent(self, event):

        painter = QPainter(self)

        painter.setRenderHint(QPainter.Antialiasing)

        rect = QRectF(
            self._thickness,
            self._thickness,
            self.width() - self._thickness * 2,
            self.height() - self._thickness * 2,
        )

        #
        # Fundo
        #

        pen = QPen()

        pen.setWidth(self._thickness)

        pen.setColor(QColor("#DDDDDD"))

        painter.setPen(pen)

        painter.drawArc(
            rect,
            0,
            360 * 16,
        )

        #
        # Progresso
        #

        pen.setColor(self._color)

        painter.setPen(pen)

        angle = int(self._value * 360 / 100)

        painter.drawArc(
            rect,
            90 * 16,
            -angle * 16,
        )

        #
        # Texto
        #

        painter.setPen(Qt.black)

        painter.setFont(
            QFont(
                "Segoe UI",
                18,
                QFont.Bold,
            )
        )

        painter.drawText(
            self.rect(),
            Qt.AlignCenter,
            f"{self._value}%",
        )