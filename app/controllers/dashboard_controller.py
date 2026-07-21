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

    def recent_records(self, limit=15):

        return self.service.recent_records(limit)

    # =====================================================

    def refresh(self):
        return self.service.refresh()

    # =====================================================

    @property
    def layout_service(self):
        from app.services.dashboard_layout_service import DashboardLayoutService

        return DashboardLayoutService(self.container.config)
