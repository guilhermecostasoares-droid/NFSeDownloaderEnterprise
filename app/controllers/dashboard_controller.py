from app.controllers.base_controller import BaseController


class DashboardController(BaseController):
    """
    Controller responsável pela Dashboard.

    Toda comunicação da Dashboard com Services
    deverá passar por esta classe.
    """

    def __init__(self, container):

        super().__init__(container)

    # =====================================================

    @property
    def service(self):

        return self.container.dashboard

    # =====================================================

    def statistics(self):
        """
        Retorna os dados estatísticos da Dashboard.

        Nesta primeira versão apenas devolve o
        DashboardService.
        """

        return self.service.statistics()

    # =====================================================

    def recent_downloads(self, limit=20):

        return self.service.recent_downloads(limit)

    # =====================================================

    def refresh(self):
        """
        Futuramente atualizará os KPIs da Dashboard.
        """

        return self.service.refresh()
