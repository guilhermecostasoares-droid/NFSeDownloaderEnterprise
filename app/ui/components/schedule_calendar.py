"""Widget de agenda diária/semanal/mensal com escala horária (estilo AppSheet)."""

from __future__ import annotations

import calendar
from datetime import date, datetime, time

from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (
    QLabel,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from app.services.appsheet.schedule_service import ScheduleEvent

HOUR_HEIGHT = 56
LEFT_GUTTER = 64
DAY_HEADER_HEIGHT = 32
MIN_EVENT_HEIGHT = 26
START_ONLY_HEIGHT = 28
MONTH_CELL_MIN_HEIGHT = 88
MONTH_HEADER_HEIGHT = 28
EVENT_GAP = 3


class ScheduleTimelineWidget(QWidget):
    event_clicked = Signal(object)
    day_clicked = Signal(object)  # date

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("ScheduleTimeline")
        self._events: list[ScheduleEvent] = []
        self._events_by_day: dict[date, list[ScheduleEvent]] = {}
        self._selected_day = date.today()
        self._week_days: list[date] = []
        self._month_start: date | None = None
        self._mode = "day"
        # duration = bloco início→fim; start_only = linha só no horário agendado
        self._event_style = "duration"
        self.setMouseTracking(True)
        self._hovered_event: ScheduleEvent | None = None
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)

    def set_event_style(self, style: str):
        self._event_style = "start_only" if style == "start_only" else "duration"
        self.update()

    def set_day(self, day: date, events: list[ScheduleEvent]):
        self._mode = "day"
        self._week_days = []
        self._month_start = None
        self._events_by_day = {}
        self._selected_day = day
        self._events = list(events)
        self._update_height()
        self.update()

    def set_week(self, days: list[date], events_by_day: dict[date, list[ScheduleEvent]]):
        self._mode = "week"
        self._week_days = list(days)
        self._month_start = None
        self._events_by_day = dict(events_by_day)
        self._events = []
        for day in days:
            self._events.extend(events_by_day.get(day, []))
        self._update_height()
        self.update()

    def set_month(self, month_start: date, events_by_day: dict[date, list[ScheduleEvent]]):
        self._mode = "month"
        self._week_days = []
        self._month_start = month_start.replace(day=1)
        self._selected_day = self._month_start
        self._events_by_day = dict(events_by_day)
        self._events = []
        for day_events in events_by_day.values():
            self._events.extend(day_events)
        self._update_height()
        self.update()

    def _update_height(self):
        if self._mode == "month" and self._month_start is not None:
            weeks = calendar.Calendar(firstweekday=0).monthdayscalendar(
                self._month_start.year,
                self._month_start.month,
            )
            self.setMinimumHeight(
                MONTH_HEADER_HEIGHT + MONTH_CELL_MIN_HEIGHT * max(4, len(weeks)) + 8
            )
            return
        self.setMinimumHeight(HOUR_HEIGHT * 24 + DAY_HEADER_HEIGHT + 8)

    def minimumSizeHint(self):
        if self._mode == "month":
            return QSize(640, self.minimumHeight())
        width = 420 if self._mode == "day" else max(760, 148 * len(self._week_days))
        return QSize(width, self.minimumHeight())

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillRect(self.rect(), QColor("#ffffff"))

        if self._mode == "month" and self._month_start is not None:
            self._paint_month(painter)
            return

        if self._mode == "week" and self._week_days:
            self._paint_week(painter)
        else:
            content_left = LEFT_GUTTER
            content_width = max(80, self.width() - LEFT_GUTTER)
            self._paint_day(
                painter,
                self._selected_day,
                self._events,
                content_left,
                content_width,
            )

        now = datetime.now()
        if self._mode == "day" and now.date() == self._selected_day:
            self._paint_now_line(painter, now.time(), LEFT_GUTTER, self.width())
        elif self._mode == "week" and self._week_days:
            for index, day in enumerate(self._week_days):
                if day == now.date():
                    column_width = max(
                        1, (self.width() - LEFT_GUTTER) // len(self._week_days)
                    )
                    left = LEFT_GUTTER + index * column_width
                    self._paint_now_line(painter, now.time(), left, left + column_width)
                    break

    def _paint_month(self, painter: QPainter):
        assert self._month_start is not None
        weeks = calendar.Calendar(firstweekday=0).monthdayscalendar(
            self._month_start.year,
            self._month_start.month,
        )
        width = max(1, self.width())
        cell_w = width / 7
        cell_h = max(
            MONTH_CELL_MIN_HEIGHT,
            (self.height() - MONTH_HEADER_HEIGHT) / max(1, len(weeks)),
        )
        weekday_labels = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]
        painter.setPen(QColor("#64748b"))
        font = QFont()
        font.setPointSize(9)
        font.setBold(True)
        painter.setFont(font)
        for col, label in enumerate(weekday_labels):
            painter.drawText(
                int(col * cell_w),
                0,
                int(cell_w),
                MONTH_HEADER_HEIGHT,
                Qt.AlignCenter,
                label,
            )

        today = date.today()
        for row, week in enumerate(weeks):
            for col, day_num in enumerate(week):
                left = int(col * cell_w)
                top = int(MONTH_HEADER_HEIGHT + row * cell_h)
                right = int((col + 1) * cell_w)
                bottom = int(MONTH_HEADER_HEIGHT + (row + 1) * cell_h)
                painter.fillRect(
                    left,
                    top,
                    right - left,
                    bottom - top,
                    QColor("#ffffff") if day_num else QColor("#f1f5f9"),
                )
                painter.setPen(QPen(QColor("#e2e8f0"), 1))
                painter.drawRect(left, top, right - left, bottom - top)
                if not day_num:
                    continue
                day = date(self._month_start.year, self._month_start.month, day_num)
                day_events = self._events_by_day.get(day, [])
                if day == today:
                    painter.fillRect(
                        left + 1, top + 1, right - left - 2, 22, QColor("#e8f5e9")
                    )
                painter.setPen(QColor("#1b5e20") if day == today else QColor("#334155"))
                day_font = QFont()
                day_font.setPointSize(9)
                day_font.setBold(day == today)
                painter.setFont(day_font)
                painter.drawText(left + 6, top + 18, str(day_num))
                chip_top = top + 26
                for event in day_events[:3]:
                    color = QColor(event.color_hex)
                    painter.setBrush(color)
                    painter.setPen(Qt.NoPen)
                    painter.drawRoundedRect(left + 4, chip_top, right - left - 8, 16, 4, 4)
                    text_color = (
                        QColor("#0f172a")
                        if color.lightness() > 165
                        else QColor("#f8fafc")
                    )
                    painter.setPen(text_color)
                    chip_font = QFont()
                    chip_font.setPointSize(7)
                    painter.setFont(chip_font)
                    label = event.title if len(event.title) <= 18 else event.title[:15] + "..."
                    painter.drawText(left + 8, chip_top + 12, label)
                    chip_top += 18
                if len(day_events) > 3:
                    painter.setPen(QColor("#64748b"))
                    more_font = QFont()
                    more_font.setPointSize(7)
                    painter.setFont(more_font)
                    painter.drawText(left + 6, chip_top + 12, f"+{len(day_events) - 3} mais")

    def _paint_week(self, painter: QPainter):
        days = self._week_days or [self._selected_day]
        column_width = max(1, (self.width() - LEFT_GUTTER) // len(days))
        self._paint_hour_labels(painter)
        for index, day in enumerate(days):
            left = LEFT_GUTTER + index * column_width
            day_events = [event for event in self._events if event.start.date() == day]
            self._paint_day_header(painter, day, left, column_width)
            self._paint_grid(painter, left, column_width, top_offset=DAY_HEADER_HEIGHT)
            self._paint_events(painter, day_events, left, column_width)

    def _paint_day(
        self,
        painter: QPainter,
        day: date,
        events: list[ScheduleEvent],
        left: int,
        width: int,
    ):
        self._paint_hour_labels(painter)
        self._paint_day_header(painter, day, left, width)
        self._paint_grid(painter, left, width, top_offset=DAY_HEADER_HEIGHT)
        self._paint_events(painter, events, left, width)

    def _paint_day_header(self, painter: QPainter, day: date, left: int, width: int):
        painter.fillRect(left, 0, width, DAY_HEADER_HEIGHT, QColor("#f8fafc"))
        painter.setPen(QPen(QColor("#e2e8f0"), 1))
        painter.drawRect(left, 0, width, DAY_HEADER_HEIGHT)
        painter.setPen(QColor("#334155"))
        font = QFont()
        font.setPointSize(9)
        font.setBold(True)
        painter.setFont(font)
        weekday = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"][day.weekday()]
        painter.drawText(left + 10, 22, f"{weekday} · {day.strftime('%d/%m')}")

    def _paint_hour_labels(self, painter: QPainter):
        """Escala 12h estilo AppSheet: 1 AM … 11 PM."""
        painter.fillRect(0, 0, LEFT_GUTTER, self.height(), QColor("#ffffff"))
        painter.setPen(QColor("#64748b"))
        font = QFont()
        font.setPointSize(8)
        painter.setFont(font)
        for hour in range(24):
            y = DAY_HEADER_HEIGHT + hour * HOUR_HEIGHT
            label = time(hour=hour).strftime("%I %p").lstrip("0")
            label = label.replace("am", " AM").replace("pm", " PM").replace("  ", " ")
            painter.drawText(
                4,
                y + 4,
                LEFT_GUTTER - 8,
                18,
                Qt.AlignRight | Qt.AlignVCenter,
                label,
            )
            painter.setPen(QPen(QColor("#e2e8f0"), 1))
            painter.drawLine(LEFT_GUTTER - 6, y, LEFT_GUTTER, y)
            painter.setPen(QColor("#64748b"))

    def _paint_grid(self, painter: QPainter, left: int, width: int, *, top_offset: int):
        for hour in range(24):
            y = top_offset + hour * HOUR_HEIGHT
            painter.setPen(QPen(QColor("#eef2f6"), 1))
            painter.drawLine(left, y, left + width, y)
            mid = y + HOUR_HEIGHT // 2
            painter.setPen(QPen(QColor("#f5f7fa"), 1))
            painter.drawLine(left, mid, left + width, mid)
        painter.setPen(QPen(QColor("#dbe3ec"), 1))
        painter.drawLine(left, top_offset, left, top_offset + HOUR_HEIGHT * 24)

    def _paint_events(self, painter: QPainter, events: list[ScheduleEvent], left: int, width: int):
        layout = self._layout_concurrent(events)
        for event, column, columns in layout:
            top = DAY_HEADER_HEIGHT + self._minutes_to_y(
                self._minutes_since_midnight(event.start)
            )
            if self._event_style == "start_only":
                rect_height = START_ONLY_HEIGHT
            else:
                bottom = DAY_HEADER_HEIGHT + self._minutes_to_y(
                    self._minutes_since_midnight(event.end)
                )
                rect_height = int(max(MIN_EVENT_HEIGHT, bottom - top))
            rect_top = int(top)

            usable = max(24, width - 10)
            col_width = max(24, (usable - EVENT_GAP * max(0, columns - 1)) // columns)
            inner_left = left + 5 + column * (col_width + EVENT_GAP)
            inner_width = col_width

            base_color = QColor(event.color_hex)
            if self._hovered_event is event:
                base_color = base_color.lighter(112)

            painter.setBrush(base_color)
            border = (
                base_color.darker(120)
                if base_color.lightness() > 80
                else base_color.lighter(130)
            )
            painter.setPen(QPen(border, 1))
            painter.drawRoundedRect(inner_left, rect_top, inner_width, rect_height, 6, 6)

            text_color = (
                QColor("#0f172a") if base_color.lightness() > 165 else QColor("#f8fafc")
            )
            painter.setPen(text_color)
            font = QFont()
            font.setPointSize(8)
            font.setBold(True)
            painter.setFont(font)
            painter.drawText(
                inner_left + 6,
                rect_top + 4,
                inner_width - 10,
                rect_height - 6,
                Qt.TextWordWrap | Qt.AlignTop | Qt.AlignLeft,
                self._event_label(event),
            )

    def _layout_concurrent(
        self, events: list[ScheduleEvent]
    ) -> list[tuple[ScheduleEvent, int, int]]:
        """Empilha eventos sobrepostos lado a lado (como AppSheet)."""
        if not events:
            return []
        from datetime import timedelta

        ordered = sorted(events, key=lambda item: (item.start, item.end, item.record_id))
        clusters: list[list[ScheduleEvent]] = []
        current: list[ScheduleEvent] = []
        cluster_end: datetime | None = None

        def visual_end(event: ScheduleEvent) -> datetime:
            if self._event_style == "start_only":
                return event.start + timedelta(minutes=30)
            return event.end

        for event in ordered:
            event_end = visual_end(event)
            if not current or (cluster_end is not None and event.start < cluster_end):
                current.append(event)
                cluster_end = max(cluster_end or event_end, event_end)
            else:
                clusters.append(current)
                current = [event]
                cluster_end = event_end
        if current:
            clusters.append(current)

        result: list[tuple[ScheduleEvent, int, int]] = []
        for cluster in clusters:
            column_ends: list[datetime] = []
            assigned: list[tuple[ScheduleEvent, int]] = []
            for event in cluster:
                event_end = visual_end(event)
                placed = False
                for index, end in enumerate(column_ends):
                    if event.start >= end:
                        column_ends[index] = event_end
                        assigned.append((event, index))
                        placed = True
                        break
                if not placed:
                    column_ends.append(event_end)
                    assigned.append((event, len(column_ends) - 1))
            columns = max(1, len(column_ends))
            for event, column in assigned:
                result.append((event, column, columns))
        return result

    def _paint_now_line(self, painter: QPainter, current: time, left: int, right: int):
        y = DAY_HEADER_HEIGHT + self._minutes_to_y(current.hour * 60 + current.minute)
        painter.setPen(QPen(QColor("#10b981"), 2))
        painter.drawLine(left + 2, int(y), right - 2, int(y))
        painter.setBrush(QColor("#10b981"))
        painter.setPen(Qt.NoPen)
        painter.drawEllipse(left - 3, int(y) - 4, 8, 8)

    def _event_label(self, event: ScheduleEvent) -> str:
        title = event.title.strip()
        status = event.status.strip()
        clock = event.start.strftime("%H:%M")
        if status and status.lower() not in title.lower():
            return f"{clock}  {title}\n{status}"
        return f"{clock}  {title}"

    @staticmethod
    def _minutes_since_midnight(value: datetime) -> int:
        return value.hour * 60 + value.minute

    @staticmethod
    def _minutes_to_y(minutes: int) -> float:
        return (minutes / 60.0) * HOUR_HEIGHT

    def mousePressEvent(self, event):
        if self._mode == "month":
            day = self._month_day_at(event.position().x(), event.position().y())
            if day is not None:
                day_events = self._events_by_day.get(day, [])
                if day_events:
                    self.event_clicked.emit(day_events[0])
                else:
                    self.day_clicked.emit(day)
            return
        clicked = self._event_at(event.position().x(), event.position().y())
        if clicked is not None:
            self.event_clicked.emit(clicked)

    def mouseMoveEvent(self, event):
        if self._mode == "month":
            day = self._month_day_at(event.position().x(), event.position().y())
            self.setCursor(Qt.PointingHandCursor if day else Qt.ArrowCursor)
            return
        hovered = self._event_at(event.position().x(), event.position().y())
        if hovered is not self._hovered_event:
            self._hovered_event = hovered
            self.setCursor(Qt.PointingHandCursor if hovered else Qt.ArrowCursor)
            self.update()

    def _month_day_at(self, x: float, y: float) -> date | None:
        if self._month_start is None or y < MONTH_HEADER_HEIGHT:
            return None
        weeks = calendar.Calendar(firstweekday=0).monthdayscalendar(
            self._month_start.year,
            self._month_start.month,
        )
        cell_w = max(1.0, self.width() / 7)
        cell_h = max(
            float(MONTH_CELL_MIN_HEIGHT),
            (self.height() - MONTH_HEADER_HEIGHT) / max(1, len(weeks)),
        )
        col = int(x // cell_w)
        row = int((y - MONTH_HEADER_HEIGHT) // cell_h)
        if row < 0 or row >= len(weeks) or col < 0 or col >= 7:
            return None
        day_num = weeks[row][col]
        if not day_num:
            return None
        return date(self._month_start.year, self._month_start.month, day_num)

    def _event_at(self, x: float, y: float) -> ScheduleEvent | None:
        if self._mode == "week" and self._week_days:
            days = self._week_days
            column_width = max(1, (self.width() - LEFT_GUTTER) // len(days))
            if x < LEFT_GUTTER:
                return None
            index = int((x - LEFT_GUTTER) // column_width)
            if index < 0 or index >= len(days):
                return None
            day = days[index]
            candidates = [event for event in self._events if event.start.date() == day]
            left = LEFT_GUTTER + index * column_width
            width = column_width
        else:
            if x < LEFT_GUTTER:
                return None
            candidates = self._events
            left = LEFT_GUTTER
            width = max(80, self.width() - LEFT_GUTTER)

        for event, column, columns in reversed(self._layout_concurrent(candidates)):
            top = DAY_HEADER_HEIGHT + self._minutes_to_y(
                self._minutes_since_midnight(event.start)
            )
            if self._event_style == "start_only":
                height = START_ONLY_HEIGHT
            else:
                bottom = DAY_HEADER_HEIGHT + self._minutes_to_y(
                    self._minutes_since_midnight(event.end)
                )
                height = max(MIN_EVENT_HEIGHT, bottom - top)
            usable = max(24, width - 10)
            col_width = max(24, (usable - EVENT_GAP * max(0, columns - 1)) // columns)
            inner_left = left + 5 + column * (col_width + EVENT_GAP)
            if inner_left <= x <= inner_left + col_width and top <= y <= top + height:
                return event
        return None


class SchedulePanel(QWidget):
    """Painel com título e scroll da agenda."""

    event_clicked = Signal(object)
    day_clicked = Signal(object)

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setObjectName("SchedulePanel")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(8)

        header = QWidget()
        header_layout = QVBoxLayout(header)
        header_layout.setContentsMargins(4, 0, 4, 0)
        self.title_label = QLabel(title)
        self.title_label.setObjectName("SchedulePanelTitle")
        self.count_label = QLabel("0 agendamentos")
        self.count_label.setObjectName("SchedulePanelCount")
        header_layout.addWidget(self.title_label)
        header_layout.addWidget(self.count_label)
        layout.addWidget(header)

        self.scroll = QScrollArea()
        self.scroll.setObjectName("ScheduleScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.timeline = ScheduleTimelineWidget()
        self.timeline.event_clicked.connect(self.event_clicked.emit)
        self.timeline.day_clicked.connect(self.day_clicked.emit)
        self.scroll.setWidget(self.timeline)
        layout.addWidget(self.scroll, 1)

    def set_event_style(self, style: str):
        self.timeline.set_event_style(style)

    def set_day(self, day: date, events: list[ScheduleEvent]):
        count = len(events)
        if count:
            self.count_label.setText(f"{count} agendamento(s)")
            self.count_label.setStyleSheet(
                "color: #64748b; font-size: 12px; font-weight: 600;"
            )
        else:
            self.count_label.setText("Nenhum registro neste dia")
            self.count_label.setStyleSheet(
                "color: #b45309; font-size: 12px; font-weight: 600;"
            )
        self.timeline.set_day(day, events)
        first_hour = 6
        if events:
            first_hour = max(0, min(events, key=lambda item: item.start).start.hour - 1)
        self._scroll_to_hour(first_hour)

    def set_week(self, days: list[date], events_by_day: dict[date, list[ScheduleEvent]]):
        total = sum(len(items) for items in events_by_day.values())
        if total:
            self.count_label.setText(f"{total} agendamento(s) na semana")
            self.count_label.setStyleSheet(
                "color: #64748b; font-size: 12px; font-weight: 600;"
            )
        else:
            self.count_label.setText("Nenhum registro nesta semana")
            self.count_label.setStyleSheet(
                "color: #b45309; font-size: 12px; font-weight: 600;"
            )
        self.timeline.set_week(days, events_by_day)
        self._scroll_to_hour(6)

    def set_month(self, month_start: date, events_by_day: dict[date, list[ScheduleEvent]]):
        total = sum(len(items) for items in events_by_day.values())
        if total:
            self.count_label.setText(f"{total} agendamento(s) no mês")
            self.count_label.setStyleSheet(
                "color: #64748b; font-size: 12px; font-weight: 600;"
            )
        else:
            self.count_label.setText("Nenhum registro neste mês")
            self.count_label.setStyleSheet(
                "color: #b45309; font-size: 12px; font-weight: 600;"
            )
        self.timeline.set_month(month_start, events_by_day)
        self.scroll.verticalScrollBar().setValue(0)

    def _scroll_to_hour(self, hour: int):
        y = DAY_HEADER_HEIGHT + hour * HOUR_HEIGHT
        self.scroll.verticalScrollBar().setValue(max(0, y - 20))
