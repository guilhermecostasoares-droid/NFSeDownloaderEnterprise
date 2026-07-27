import unittest

from app.services.appsheet.appsheet_manifest import get_manifest
from app.services.appsheet.column_types import (
    AppSheetType,
    format_display_value,
    resolve_appsheet_type,
    serialize_widget_value,
)
from app.services.appsheet.default_values import apply_initial_defaults


class ColumnTypesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        get_manifest.cache_clear()
        cls.manifest = get_manifest()

    def test_programacoes_date_and_color(self):
        table = self.manifest.get_table("Programações")
        self.assertIsNotNone(table)
        carregamento = table.column("Data de Carregamento")
        color = table.column("Color")
        self.assertEqual(carregamento.resolved_type().appsheet_type, AppSheetType.DATE)
        self.assertEqual(color.resolved_type().appsheet_type, AppSheetType.COLOR)
        self.assertIn("Red", color.resolved_type().enum_values)

    def test_agendamentos_operation_enum_datetime(self):
        table = self.manifest.get_table("Agendamentos")
        self.assertIsNotNone(table)
        operation = table.column("TipoOperacao")
        self.assertEqual(operation.resolved_type().appsheet_type, AppSheetType.ENUM)
        self.assertIn("Carregamento", operation.resolved_type().enum_values)
        scheduled = table.column("DataAgendada")
        self.assertEqual(scheduled.resolved_type().appsheet_type, AppSheetType.DATETIME)

    def test_transport_label_color_resolves_as_color(self):
        transport = self.manifest.get_table("Transportes")
        event = self.manifest.get_table("Eventos do Lote")
        self.assertEqual(
            transport.column("Cor Etiqueta Marcação").resolved_type().appsheet_type,
            AppSheetType.COLOR,
        )
        self.assertEqual(
            event.column("Cor Etiqueta Marcação").resolved_type().appsheet_type,
            AppSheetType.COLOR,
        )

    def test_motoristas_ativo_enum(self):
        table = self.manifest.get_table("Motoristas")
        ativo = table.column("Ativo")
        self.assertEqual(ativo.resolved_type().appsheet_type, AppSheetType.ENUM)
        self.assertIn("Ativo", ativo.resolved_type().enum_values)

    def test_format_yesno_and_date(self):
        yes = resolve_appsheet_type(column_name="X", enum_values=("Y", "N"))
        # force yesno via tokens
        yes = resolve_appsheet_type(
            column_name="Flag",
            enum_values=("t", "true", "y", "yes", "1", "f", "false", "n", "no", "0"),
        )
        self.assertEqual(format_display_value("Y", yes), "Sim")
        date_info = resolve_appsheet_type(
            column_name="Data prevista",
            openapi_format="date",
        )
        self.assertEqual(
            format_display_value("10/07/2026", date_info),
            "10/07/2026",
        )

    def test_image_column_name_resolves_as_image(self):
        info = resolve_appsheet_type(column_name="Imagem")
        self.assertEqual(info.appsheet_type, AppSheetType.IMAGE)

    def test_file_column_names_resolve_as_file(self):
        for name in ("Arquivo", "PDFArquivo", "XMLArquivo", "Evidencia"):
            with self.subTest(name=name):
                info = resolve_appsheet_type(column_name=name)
                self.assertEqual(info.appsheet_type, AppSheetType.FILE)

    def test_compact_dates_and_time_are_typed(self):
        self.assertEqual(
            resolve_appsheet_type(column_name="DataHora").appsheet_type,
            AppSheetType.DATETIME,
        )
        self.assertEqual(
            resolve_appsheet_type(column_name="VencimentoCNH").appsheet_type,
            AppSheetType.DATE,
        )
        self.assertEqual(
            resolve_appsheet_type(column_name="Hora").appsheet_type,
            AppSheetType.TIME,
        )

    def test_serialize_date(self):
        info = resolve_appsheet_type(column_name="Data", openapi_format="date")
        from datetime import date

        self.assertEqual(serialize_widget_value(date(2026, 7, 10), info), "10/07/2026")

    def test_all_tables_have_typed_columns(self):
        typed = 0
        for table in self.manifest.tables.values():
            for column in table.columns:
                self.assertIsNotNone(column.resolved_type())
                if column.resolved_type().appsheet_type != AppSheetType.TEXT:
                    typed += 1
        self.assertGreater(typed, 100)

    def test_transportes_uses_operational_types_and_refs(self):
        table = self.manifest.get_table("Transportes")
        self.assertEqual(
            table.column("DataPrevista").resolved_type().appsheet_type,
            AppSheetType.DATETIME,
        )
        self.assertEqual(
            table.column("Destino").resolved_type().appsheet_type,
            AppSheetType.ENUM_LIST,
        )
        self.assertEqual(
            table.column("Transportadora").resolved_type().ref_table,
            "Transportadores",
        )
        self.assertEqual(
            table.column("ConferenteId").resolved_type().ref_table,
            "Users",
        )

    def test_governance_and_checklists_use_real_types(self):
        checklist = self.manifest.get_table("Checklists Empilhadeiras")
        self.assertEqual(
            checklist.column("DataHora").resolved_type().appsheet_type,
            AppSheetType.DATETIME,
        )
        self.assertEqual(
            checklist.column("PDFArquivo").resolved_type().appsheet_type,
            AppSheetType.FILE,
        )
        homologacao = self.manifest.get_table("Homologacoes")
        self.assertEqual(
            homologacao.column("EquipamentoId").resolved_type().ref_table,
            "Equipamentos",
        )
        self.assertEqual(
            homologacao.column("Evidencia").resolved_type().appsheet_type,
            AppSheetType.FILE,
        )

    def test_initial_defaults_reduce_manual_fields(self):
        table = self.manifest.get_table("Checklist Entrada Operacional")
        values = apply_initial_defaults(
            table,
            {"ChecklistEntradaId": "CHK-1"},
            {"CPF": "123", "name": "Joao", "Filial": "JML"},
        )
        self.assertEqual(values["Responsavel"], "123")
        self.assertEqual(values["Filial"], "JML")
        self.assertEqual(values["Status"], "Aberto")
        self.assertRegex(values["DataHora"], r"\d{2}/\d{2}/\d{4} \d{2}:\d{2}:")


if __name__ == "__main__":
    unittest.main()
