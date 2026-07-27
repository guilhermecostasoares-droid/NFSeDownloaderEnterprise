"""Resumo de peso exibido junto ao contador de linhas do Estoque Atual."""

from PySide6.QtWidgets import QApplication

from app.ui.pages.appsheet_view_widgets import AppSheetTableView


def _ensure_app():
    return QApplication.instance() or QApplication([])


def _inventory_rows():
    return [
        {"Lote": "L1", "Peso Atual": "1.234,50"},
        {"Lote": "L2", "Peso Atual": "500,00"},
        {"Lote": "L3", "Peso Atual": ""},
    ]


def test_inventory_mode_shows_weight_sum_in_count_label():
    _ensure_app()
    view = AppSheetTableView()
    view.set_inventory_mode(True)
    view.set_rows(_inventory_rows(), ["Lote", "Peso Atual"])

    text = view.count_label.text()
    assert "3 registro(s)" in text
    assert "Peso atual" in text
    assert "1734.5" in text


def test_non_inventory_mode_does_not_show_weight_sum():
    _ensure_app()
    view = AppSheetTableView()
    view.set_inventory_mode(False)
    view.set_rows(_inventory_rows(), ["Lote", "Peso Atual"])

    text = view.count_label.text()
    assert "3 registro(s)" in text
    assert "Peso atual" not in text


def test_server_filtered_rows_keep_full_weight_sum_beyond_render_cap():
    """Servidor pode devolver >350 linhas (sem teto de 500): soma usa o total, nao so a pagina renderizada."""
    _ensure_app()
    view = AppSheetTableView()
    view.set_inventory_mode(True)
    many_rows = [{"Lote": f"L{i}", "Peso Atual": "10,00"} for i in range(400)]
    view.set_rows(many_rows, ["Lote", "Peso Atual"], server_filtered=True)

    text = view.count_label.text()
    assert "400 registro(s)" in text
    assert "Peso atual: 4000" in text
