import sys

from app.core.event_bus import EventBus
from app.core.events import LogEvent
from app.ui.bridge import UIEventBridge
from PySide6.QtWidgets import QApplication

app = QApplication(sys.argv)

bridge = UIEventBridge()


def recebeu(event):

    print()

    print("Qt recebeu:")

    print(event.level)

    print(event.payload)


bridge.log_received.connect(recebeu)

bus = EventBus()

bus.publish(

    "log",

    LogEvent(

        name="LOGIN",

        payload="Conectado com sucesso",

        level="SUCCESS",

    ),

)

app.processEvents()
