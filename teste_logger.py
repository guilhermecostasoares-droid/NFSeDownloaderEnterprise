from app.services import LoggerService
from app.core import EventBus

logger = LoggerService()

bus = EventBus()


def mostrar(event):

    print(event.level)

    print(event.payload)

    print()


bus.subscribe(

    "log",

    mostrar,

)

logger.info("Sistema iniciado")

logger.success("Login realizado")

logger.warning("PDF já existe")

logger.error("Portal indisponível")