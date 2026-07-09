import logging
from collections import defaultdict
from collections.abc import Callable
from typing import Any

_logger = logging.getLogger(__name__)


class EventBus:
    """
    Event Bus Singleton.

    Responsável pela comunicação desacoplada entre os
    módulos da aplicação.
    """

    _instance = None

    # =====================================================

    def __new__(cls):

        if cls._instance is None:

            cls._instance = super().__new__(cls)

            cls._instance._subscribers = defaultdict(list)

        return cls._instance

    # =====================================================

    def subscribe(
        self,
        event_name: str,
        callback: Callable,
    ) -> None:
        """
        Registra um assinante para um evento.
        """

        if callback not in self._subscribers[event_name]:

            self._subscribers[event_name].append(callback)

    # =====================================================

    def unsubscribe(
        self,
        event_name: str,
        callback: Callable,
    ) -> None:
        """
        Remove um assinante.
        """

        if callback in self._subscribers[event_name]:

            self._subscribers[event_name].remove(callback)

    # =====================================================

    def publish(
        self,
        event_name: str,
        data: Any = None,
    ) -> None:
        """
        Publica um evento para todos os assinantes.
        """

        subscribers = self._subscribers.get(event_name, [])

        for callback in subscribers:

            try:

                callback(data)

            except Exception:
                _logger.exception("Erro no assinante do evento '%s'", event_name)

    # =====================================================

    def clear(self) -> None:
        """
        Remove todos os eventos registrados.
        """

        self._subscribers.clear()

    # =====================================================

    @property
    def subscribers(self):

        return self._subscribers