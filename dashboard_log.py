from datetime import datetime

from PySide6.QtGui import QColor
from PySide6.QtGui import QTextCharFormat
from PySide6.QtGui import QTextCursor

from PySide6.QtWidgets import QTextEdit
from PySide6.QtWidgets import QVBoxLayout
from PySide6.QtWidgets import QWidget

from app.ui.bridge import UIEventBridge


class DashboardLog(QWidget):

    MAX_LINES = 500

    def __init__(self):

        super().__init__()

        self.bridge = UIEventBridge()

        self._build_ui()

        self._connect()

    # -----------------------------------------------------

    def _build_ui(self):

        layout = QVBoxLayout(self)

        layout.setContentsMargins(0,0,0,0)

        self.editor = QTextEdit()

        self.editor.setReadOnly(True)

        layout.addWidget(self.editor)

    # -----------------------------------------------------

    def _connect(self):

        self.bridge.log_received.connect(

            self._append_log

        )

    # -----------------------------------------------------

    def _append_log(self,event):

        cursor = self.editor.textCursor()

        cursor.movePosition(QTextCursor.End)

        fmt = QTextCharFormat()

        cores = {

            "INFO":"#FFFFFF",

            "SUCCESS":"#27AE60",

            "WARNING":"#F39C12",

            "ERROR":"#E74C3C",

            "CRITICAL":"#8E44AD",

        }

        fmt.setForeground(

            QColor(

                cores.get(

                    event.level,

                    "#FFFFFF",

                )

            )

        )

        cursor.insertText(

            f"[{datetime.now():%H:%M:%S}] ",

            fmt,

        )

        cursor.insertText(

            event.payload + "\n",

            fmt,

        )

        self.editor.setTextCursor(cursor)

        self.editor.ensureCursorVisible()

        self._trim()

    # -----------------------------------------------------

    def _trim(self):

        doc = self.editor.document()

        while doc.blockCount() > self.MAX_LINES:

            cursor = QTextCursor(doc)

            cursor.movePosition(QTextCursor.Start)

            cursor.select(QTextCursor.BlockUnderCursor)

            cursor.removeSelectedText()

            cursor.deleteChar()

    # -----------------------------------------------------

    def clear(self):

        self.editor.clear()