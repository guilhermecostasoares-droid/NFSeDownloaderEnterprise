class BaseController:
    """
    Classe base de todos os Controllers da aplicação.

    O Controller é responsável por intermediar a comunicação
    entre a Interface (UI) e os Services.

    Nenhum Controller deve instanciar Services,
    Repositories ou Database diretamente.

    Todas as dependências devem ser obtidas através
    do ServiceContainer.
    """

    def __init__(self, container):

        self.container = container

    # =====================================================

    @property
    def logger(self):

        return self.container.logger

    # =====================================================

    @property
    def event_bus(self):

        return self.container.event_bus

    # =====================================================

    @property
    def config(self):

        return self.container.config