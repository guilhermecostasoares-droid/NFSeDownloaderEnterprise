import unittest

from app.services.appsheet.appsheet_manifest import TableColumn
from app.services.appsheet.column_types import AppSheetType, ColumnTypeInfo
from app.services.appsheet.column_widgets import (
    RefLookupWidget,
    build_column_widget,
    read_column_widget,
    set_column_widget_value,
)
from app.ui.pages.cte_emission_page import CteBatchPage, CteSyncPage
from app.ui.pages.erp_foundation_page import ErpListPage, ErpRecordDialog, ErpReferenceField
from PySide6.QtWidgets import QApplication, QDateEdit, QDateTimeEdit, QDoubleSpinBox


class ColumnWidgetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_ref_widget_reads_and_updates_key_with_display_label(self):
        column = TableColumn(
            name="Cliente",
            data_type="string",
            type_info=ColumnTypeInfo(
                AppSheetType.REF,
                ref_table="Clientes",
                ref_key="CLIENTE",
            ),
        )

        widget = build_column_widget(
            column,
            value="001",
            ref_options_loader=lambda _table, _column: [
                {"key": "001", "label": "001 - ACME"},
                {"key": "002", "label": "002 - BRAVO"},
            ],
        )

        self.assertIsInstance(widget, RefLookupWidget)
        self.assertEqual(read_column_widget(widget, column), "001")
        self.assertEqual(widget.label.text(), "001 - ACME")

        set_column_widget_value(widget, "002", column)

        self.assertEqual(read_column_widget(widget, column), "002")
        self.assertEqual(widget.label.text(), "002 - BRAVO")

    def test_erp_record_dialog_uses_reference_field_for_customer_id(self):
        class Controller:
            def list_records(self, kind, term="", limit=500):
                self.last = (kind, term, limit)
                return [{"id": 7, "code": "C-7", "name": "Cliente Teste"}]

        dialog = ErpRecordDialog(
            {
                "title": "Teste",
                "fields": [
                    ("title_number", "Titulo", "text"),
                    ("customer_id", "Cliente ID", "text"),
                ],
            },
            {"customer_id": 7},
            controller=Controller(),
        )

        self.assertIsInstance(dialog.widgets["customer_id"], ErpReferenceField)
        self.assertEqual(dialog.values()["customer_id"], "7")

    def test_erp_record_dialog_uses_datetime_and_numeric_widgets(self):
        dialog = ErpRecordDialog(
            {
                "title": "Viagem",
                "fields": [
                    ("planned_departure_at", "Saida prevista", "datetime"),
                    ("planned_arrival_at", "Chegada prevista", "datetime"),
                    ("freight_value", "Valor frete", "text"),
                    ("weight", "Peso", "text"),
                    ("due_date", "Vencimento", "text"),
                ],
            },
            {
                "planned_departure_at": "2026-08-01T08:30:00",
                "planned_arrival_at": "2026-08-01T10:30:00",
                "freight_value": "1200,50",
                "weight": "34,750",
                "due_date": "2026-08-15",
            },
            controller=None,
        )

        self.assertIsInstance(dialog.widgets["planned_departure_at"], QDateTimeEdit)
        self.assertIsInstance(dialog.widgets["planned_arrival_at"], QDateTimeEdit)
        self.assertIsInstance(dialog.widgets["freight_value"], QDoubleSpinBox)
        self.assertIsInstance(dialog.widgets["weight"], QDoubleSpinBox)
        self.assertIsInstance(dialog.widgets["due_date"], QDateEdit)
        self.assertEqual(dialog.values()["planned_departure_at"], "2026-08-01T08:30:00")
        self.assertEqual(dialog.values()["due_date"], "2026-08-15")

    def test_cte_batch_page_uses_numeric_and_date_widgets(self):
        class Controller:
            def list_cte_profiles(self):
                return []

            def list_companies(self):
                return []

            def list_branches(self, company_id=""):
                return []

        page = CteBatchPage(Controller())
        sync_page = CteSyncPage(Controller())

        self.assertIsInstance(page.fields["total_freight_value"], QDoubleSpinBox)
        self.assertEqual(page.fields["total_freight_value"].decimals(), 2)
        self.assertIsInstance(sync_page.fields["date_from"], QDateEdit)
        self.assertIsInstance(sync_page.fields["date_to"], QDateEdit)
        self.assertIsInstance(sync_page.fields["max_batches"], QDoubleSpinBox)

    def test_cte_linked_invoice_page_has_import_nfe_action(self):
        class Controller:
            def list_records(self, _kind, term="", filters=None, limit=500):
                return []

        page = ErpListPage(Controller(), "cte_linked_invoices")

        self.assertIsNotNone(page.import_nfe_button.parentWidget())
        self.assertEqual(page.import_nfe_button.text(), "Importar NF-e por chave")


if __name__ == "__main__":
    unittest.main()
