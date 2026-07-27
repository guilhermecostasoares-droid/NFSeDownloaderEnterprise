from app.controllers.base_controller import BaseController


class EquipmentController(BaseController):
    """Controller da governanca de equipamentos Expedire."""

    def list_equipments(
        self,
        term: str = "",
        *,
        status: str = "",
        equipment_type: str = "",
        criticality: str = "",
    ):
        return self.container.equipment_governance_service.list_equipments(
            term=term,
            status=status,
            equipment_type=equipment_type,
            criticality=criticality,
        )

    def create_equipment(self, values: dict):
        return self.container.equipment_governance_service.create_equipment(values)

    def update_equipment(self, equipment_id: str, values: dict):
        return self.container.equipment_governance_service.update_equipment(equipment_id, values)

    def delete_equipment(self, equipment_id: str) -> None:
        self.container.equipment_governance_service.delete_equipment(equipment_id)

    def is_configured(self) -> bool:
        return self.container.equipment_governance_service.is_configured()

    def find_related(self, table_name: str, equipment_id: str):
        return self.container.equipment_governance_service.find_related_rows(
            table_name, equipment_id
        )

    def add_related(self, table_name: str, equipment_id: str, values: dict):
        return self.container.equipment_governance_service.add_related_row(
            table_name, equipment_id, values
        )

    def edit_related(self, table_name: str, values: dict):
        return self.container.equipment_governance_service.edit_related_row(
            table_name, values
        )

    def delete_related(self, table_name: str, values: dict) -> None:
        self.container.equipment_governance_service.delete_related_row(table_name, values)

    def export_forklift_checklist_pdf(self, values: dict) -> str:
        return self.container.equipment_governance_service.export_forklift_checklist_pdf(values)
