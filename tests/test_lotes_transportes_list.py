import unittest

from app.services.appsheet.lotes_operacionais import (
    append_transport_id,
    build_lote_transporte_row,
    make_lote_transporte_id,
    merge_transport_ids,
    transport_ids_from_row,
)


class LotesTransportesListTest(unittest.TestCase):
    def test_merge_dedupes_and_keeps_order(self):
        self.assertEqual(
            merge_transport_ids("TR-1, TR-2", "TR-2; TR-3", "TR-1"),
            "TR-1, TR-2, TR-3",
        )

    def test_append_transport_id(self):
        self.assertEqual(append_transport_id("TR-1", "TR-2"), "TR-1, TR-2")
        self.assertEqual(append_transport_id("TR-1", "TR-1"), "TR-1")

    def test_remove_transport_id(self):
        from app.services.appsheet.lotes_operacionais import remove_transport_id

        self.assertEqual(remove_transport_id("TR-1, TR-2", "TR-1"), "TR-2")
        self.assertEqual(remove_transport_id("TR-1", "TR-1"), "")

    def test_transport_ids_from_legacy_columns(self):
        self.assertEqual(
            transport_ids_from_row(
                {
                    "TransporteEntrada": "TR-IN",
                    "TransporteSaida": "TR-OUT",
                    "Transportes": "TR-IN",
                }
            ),
            "TR-IN, TR-OUT",
        )

    def test_make_lote_transporte_id(self):
        self.assertEqual(make_lote_transporte_id("L1", "TR-1"), "L1|TR-1")
        self.assertEqual(make_lote_transporte_id("", "TR-1"), "")

    def test_build_lote_transporte_row(self):
        row = build_lote_transporte_row(
            lote="L1",
            transporte_id="TR-1",
            tipo_operacao="Carregamento",
            numero_transporte="610",
            peso="12.5",
            origem="Teste",
        )
        self.assertEqual(row["LoteTransporteId"], "L1|TR-1")
        self.assertEqual(row["LoteId"], "L1")
        self.assertEqual(row["TransporteId"], "TR-1")
        self.assertEqual(row["TipoOperacao"], "Carregamento")
        self.assertEqual(row["Origem"], "Teste")
        self.assertNotIn("NumeroTransporte", row)
        self.assertNotIn("Peso", row)


if __name__ == "__main__":
    unittest.main()
