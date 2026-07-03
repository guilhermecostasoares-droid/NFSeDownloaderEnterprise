from collections import defaultdict


class EventBus:
    """
    Event Bus da aplicação.

    Permite comunicação desacoplada entre módulos.
    """

    _instance = None

    # -----------------------------------------------------

    def __new__(cls):

        if cls._instance is None:

            cls._instance = super().__new__(cls)

            cls._instance._subscribers = defaultdict(list)

        return cls._instance

    # -----------------------------------------------------

    def subscribe(
        self,
        event_name,
        callback,
    ):

        self._subscribers[event_name].append(callback)

    # -----------------------------------------------------

    def unsubscribe(
        self,
        event_name,
        callback,
    ):

        if callback in self._subscribers[event_name]:

            self._subscribers[event_name].remove(callback)

    # -----------------------------------------------------

    def publish(
        self,
        event_name,
        event,
    ):

        for callback in self._subscribers[event_name]:

            callback(event)

    # -----------------------------------------------------

    def clear(self):

        self._subscribers.clear()