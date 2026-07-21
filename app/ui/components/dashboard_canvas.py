from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget


class DashboardDragHandle(QFrame):
    """Área superior usada para arrastar o quadro."""

    def __init__(self, parent_frame):
        super().__init__(parent_frame)
        self._parent_frame = parent_frame
        self.setObjectName("DashboardDragHandle")
        self.setFixedHeight(30)
        self.setCursor(Qt.SizeAllCursor)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 4, 10, 4)
        label = QLabel("⠿  Arraste para mover")
        label.setObjectName("DashboardDragHandleLabel")
        layout.addWidget(label)

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            self._parent_frame.begin_drag(event.globalPosition().toPoint())
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.LeftButton:
            self._parent_frame.drag_to(event.globalPosition().toPoint())
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._parent_frame.end_drag()
        super().mouseReleaseEvent(event)


class DashboardWidgetFrame(QFrame):
    """Quadro do dashboard com alça de arraste."""

    moved = Signal(str, int, int)

    def __init__(self, widget_id: str, content: QWidget, parent: QWidget):
        super().__init__(parent)
        self.widget_id = widget_id
        self._drag_origin: QPoint | None = None
        self._frame_origin: QPoint | None = None
        self.setObjectName("DashboardWidgetFrame")

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(DashboardDragHandle(self))
        layout.addWidget(content)

    def begin_drag(self, global_pos: QPoint):
        self.raise_()
        self._drag_origin = global_pos
        self._frame_origin = self.pos()

    def drag_to(self, global_pos: QPoint):
        if self._drag_origin is None or self._frame_origin is None:
            return
        delta = global_pos - self._drag_origin
        self.move(self._frame_origin + delta)

    def end_drag(self):
        if self._drag_origin is not None:
            self.moved.emit(self.widget_id, self.x(), self.y())
        self._drag_origin = None
        self._frame_origin = None


class DashboardCanvas(QWidget):
    """Área livre onde os quadros do dashboard são posicionados."""

    widget_moved = Signal(str, int, int)

    def __init__(self):
        super().__init__()
        self.setObjectName("DashboardCanvas")
        self._frames: dict[str, DashboardWidgetFrame] = {}
        self.setMinimumSize(1200, 720)

    def set_frame(self, widget_id: str, content: QWidget, geometry: dict):
        frame = self._frames.get(widget_id)
        if frame is None:
            frame = DashboardWidgetFrame(widget_id, content, self)
            frame.moved.connect(self._on_frame_moved)
            self._frames[widget_id] = frame

        frame.setGeometry(
            geometry.get("x", 20),
            geometry.get("y", 20),
            geometry.get("w", 300),
            geometry.get("h", 155),
        )
        frame.setVisible(geometry.get("visible", True))
        frame.show()
        self._resize_to_content()

    def hide_frame(self, widget_id: str):
        frame = self._frames.get(widget_id)
        if frame is not None:
            frame.hide()

    def remove_missing(self, active_ids: set[str]):
        for widget_id in list(self._frames.keys()):
            if widget_id not in active_ids:
                frame = self._frames.pop(widget_id)
                frame.setParent(None)
                frame.deleteLater()
        self._resize_to_content()

    def _on_frame_moved(self, widget_id: str, x: int, y: int):
        self._resize_to_content()
        self.widget_moved.emit(widget_id, x, y)

    def _resize_to_content(self):
        max_bottom = 720
        max_right = 1200
        for frame in self._frames.values():
            if not frame.isVisible():
                continue
            max_bottom = max(max_bottom, frame.y() + frame.height() + 40)
            max_right = max(max_right, frame.x() + frame.width() + 40)
        self.setMinimumSize(max_right, max_bottom)
