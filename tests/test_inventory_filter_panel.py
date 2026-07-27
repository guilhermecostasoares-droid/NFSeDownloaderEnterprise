from datetime import date

from PySide6.QtCore import QDate
from PySide6.QtWidgets import QApplication

from app.ui.components.inventory_filter_panel import InventoryFilterPanel


def _ensure_app():
    return QApplication.instance() or QApplication([])


def test_inventory_filter_catalog_options_are_searchable():
    _ensure_app()
    panel = InventoryFilterPanel()
    panel.set_catalog_options(
        {
            "status_fiscal": ["AG", "RE"],
            "status_operacional": ["OK", "NOK", "Expedido"],
            "clientes": ["BMB VESPASIANO", "JAL"],
            "materiais": ["151381", "127326"],
            "descricoes": ["FM 31,75 1010 L 210 012BARRAS ESPECIAIS", "FM 7,00 4135"],
        }
    )

    assert "RE" in panel.status_fiscal.options()
    assert "AG" in panel.status_fiscal.options()
    assert "OK" in panel.status_operacional.options()
    assert "JAL" in panel.cliente.options()
    assert "151381" in panel.material.options()
    assert "FM 7,00 4135" in panel.descricao.options()

    panel.cliente.set_selected_values(["JAL"])
    panel.material.set_selected_values(["151381"])
    panel.nf.setText("123")

    rows = [
        {
            "Status Fiscal": "RE",
            "Status Operacional": "OK",
            "Nome Cliente": "JAL",
            "Material": "151381",
            "Descricao Material": "FM 31,75 1010 L 210 012BARRAS ESPECIAIS",
            "NF": "12345",
            "Data Recebimento": "2026-01-10",
            "Data Expedicao": "",
        },
        {
            "Status Fiscal": "AG",
            "Status Operacional": "NOK",
            "Nome Cliente": "BMB VESPASIANO",
            "Material": "127326",
            "Descricao Material": "FM 7,00 4135",
            "NF": "99999",
            "Data Recebimento": "2026-02-01",
            "Data Expedicao": "2026-02-15",
        },
    ]
    filtered = panel.apply_to_rows(rows)
    assert len(filtered) == 1
    assert filtered[0]["Nome Cliente"] == "JAL"


def test_inventory_filter_multi_select_matches_any_selected():
    _ensure_app()
    panel = InventoryFilterPanel()
    panel.set_catalog_options(
        {
            "status_fiscal": ["AG", "RE"],
            "status_operacional": ["OK", "NOK"],
            "clientes": ["JAL", "BMB", "ACME"],
            "materiais": ["MAT-1", "MAT-2"],
            "descricoes": ["Desc A", "Desc B"],
        }
    )
    panel.status_fiscal.set_selected_values(["AG", "RE"])
    panel.cliente.set_selected_values(["JAL", "BMB"])

    rows = [
        {"Status Fiscal": "AG", "Nome Cliente": "JAL"},
        {"Status Fiscal": "RE", "Nome Cliente": "BMB"},
        {"Status Fiscal": "RE", "Nome Cliente": "ACME"},
    ]
    filtered = panel.apply_to_rows(rows)
    assert len(filtered) == 2
    assert {row["Nome Cliente"] for row in filtered} == {"JAL", "BMB"}


def test_filter_multi_select_checkbox_toggle_persists_selection():
    """Clique no checkbox deve gravar a selecao (estoque e transportes)."""
    from app.ui.components.filter_multi_select import FilterMultiSelect

    _ensure_app()
    widget = FilterMultiSelect("Status")
    widget.set_options(["AG", "RE", "OK", "Liberado", "Programado"])
    assert widget.selected_values() == []

    widget._open_popup()
    assert "AG" in widget._checkboxes
    widget._checkboxes["AG"].setChecked(True)
    widget._checkboxes["RE"].setChecked(True)
    assert set(widget.selected_values()) == {"AG", "RE"}
    assert widget.text() == "AG, RE"

    # Fecha o popup (como o usuario faz ao clicar Aplicar) e a selecao permanece.
    widget._close_popup()
    assert set(widget.selected_values()) == {"AG", "RE"}
    assert widget.text() == "AG, RE"

    widget._open_popup()
    widget._checkboxes["AG"].setChecked(False)
    widget._close_popup()
    assert widget.selected_values() == ["RE"]
    assert widget.text() == "RE"


def test_filter_multi_select_select_all_visible_when_searching():
    """Com busca ativa, 'Selecionar todos' marca so as opcoes visiveis."""
    from app.ui.components.filter_multi_select import FilterMultiSelect

    _ensure_app()
    widget = FilterMultiSelect("Status")
    widget.set_options(["Alpha", "Alpine", "Beta", "Gamma"])
    changed: list[int] = []
    widget.selection_changed.connect(lambda: changed.append(1))

    widget._open_popup()
    assert widget._select_all_button is not None
    assert not widget._select_all_button.isVisible()
    assert not widget._select_all_button.isEnabled()

    widget._search.setText("Alp")
    assert widget._checkboxes["Alpha"].isVisible()
    assert widget._checkboxes["Alpine"].isVisible()
    assert not widget._checkboxes["Beta"].isVisible()
    assert widget._select_all_button.isVisible()
    assert widget._select_all_button.isEnabled()

    widget._select_all_visible()
    assert set(widget.selected_values()) == {"Alpha", "Alpine"}
    assert widget.text() == "Alpha, Alpine"
    assert len(changed) == 1

    # Ja selecionados: nao emite de novo.
    widget._select_all_visible()
    assert len(changed) == 1

    # Sem texto de busca o botao some; selecao filtrada permanece.
    widget._search.clear()
    assert not widget._select_all_button.isVisible()
    assert set(widget.selected_values()) == {"Alpha", "Alpine"}

    # Busca sem resultados nao oferece selecionar todos.
    widget._search.setText("zzzz")
    assert not widget._select_all_button.isVisible()
    assert not widget._select_all_button.isEnabled()

    widget._close_popup()
    assert set(widget.selected_values()) == {"Alpha", "Alpine"}


def test_filter_multi_select_outside_hide_does_not_destroy_during_event():
    """Clique fora/Escape nao pode destruir o popup no meio do hideEvent.

    Regressao: soltar a ultima ref Python durante hideEvent deletava o C++
    ainda no stack e fechava o app ao usar filtros enum/lista.
    """
    import gc

    from app.ui.components.filter_multi_select import FilterMultiSelect

    app = _ensure_app()
    widget = FilterMultiSelect("Status")
    widget.set_options(["AG", "RE", "OK", "Liberado"])
    widget.show()
    app.processEvents()

    widget._open_popup()
    assert widget._popup is not None
    widget._checkboxes["AG"].setChecked(True)
    widget._checkboxes["Liberado"].setChecked(True)
    app.processEvents()

    # Simula dismiss do Qt.Popup (clique fora / perda de foco).
    widget._popup.hide()
    app.processEvents()
    gc.collect()
    app.processEvents()

    assert widget._popup is None
    assert set(widget.selected_values()) == {"AG", "Liberado"}
    assert "AG" in widget.text() or "2 selecionados" in widget.text()

    # Ciclos rapidos open/hide + GC (antigo caminho de crash).
    for _ in range(25):
        widget._open_popup()
        app.processEvents()
        popup = widget._popup
        assert popup is not None
        popup.hide()
        app.processEvents()
        gc.collect()
        app.processEvents()
        assert widget._popup is None

    assert set(widget.selected_values()) == {"AG", "Liberado"}


def test_transportes_filter_multi_select_survives_apply_catalog_refresh():
    """Mesmo fluxo do painel de Transportes: marcar, refresh de catalogo, Aplicar."""
    from app.ui.components.view_filter_panels import (
        TransportesFilterPanel,
        TransportesTerminalFilterPanel,
    )

    _ensure_app()
    for panel in (TransportesFilterPanel(), TransportesTerminalFilterPanel()):
        if isinstance(panel, TransportesFilterPanel):
            panel.set_catalog_options(
                {
                    "tipos_operacao": ["Descarga", "Carregamento"],
                    "status": ["Liberado", "Programado"],
                    "transportadoras": ["TSG"],
                    "destinos": ["AMJM"],
                    "motoristas": ["João"],
                }
            )
            panel.status._open_popup()
            panel.status._checkboxes["Liberado"].setChecked(True)
            panel.status._close_popup()
            panel.tipo_operacao._open_popup()
            panel.tipo_operacao._checkboxes["Descarga"].setChecked(True)
            panel.tipo_operacao._close_popup()
        else:
            panel.set_catalog_options(
                {
                    "status": ["Liberado", "Programado"],
                    "operacoes": ["Descarga", "Carregamento"],
                    "transportadoras": ["TSG"],
                    "destinos": ["AMJM"],
                    "motoristas": ["João"],
                }
            )
            panel.status._open_popup()
            panel.status._checkboxes["Liberado"].setChecked(True)
            panel.status._close_popup()
            panel.operacoes._open_popup()
            panel.operacoes._checkboxes["Descarga"].setChecked(True)
            panel.operacoes._close_popup()

        # Simula refresh de defaults vazios no Aplicar.
        panel.set_catalog_options(
            {
                "tipos_operacao": [],
                "status": [],
                "operacoes": [],
                "transportadoras": [],
                "destinos": [],
                "motoristas": [],
            }
        )
        selected = panel.selected_filters()
        assert "Liberado" in selected["status"]
        if isinstance(panel, TransportesFilterPanel):
            assert "Descarga" in selected["tipo_operacao"]
        else:
            assert "Descarga" in selected["operacoes"]


def test_inventory_filter_date_range_and_descricao():
    _ensure_app()
    panel = InventoryFilterPanel()
    panel.set_catalog_options(
        {
            "status_fiscal": ["AG", "RE"],
            "status_operacional": ["OK"],
            "clientes": ["Cliente A"],
            "materiais": ["MAT-1"],
            "descricoes": ["Bobina zincada", "Chapa preta"],
        }
    )
    rows = [
        {
            "Status Fiscal": "RE",
            "Status Operacional": "OK",
            "Nome Cliente": "Cliente A",
            "Material": "MAT-1",
            "Descricao Material": "Bobina zincada",
            "NF": "1",
            "Data Recebimento": "10/01/2026",
            "Data Expedicao": "",
        },
        {
            "Status Fiscal": "RE",
            "Status Operacional": "OK",
            "Nome Cliente": "Cliente A",
            "Material": "MAT-1",
            "Descricao Material": "Chapa preta",
            "NF": "2",
            "Data Recebimento": "01/03/2026",
            "Data Expedicao": "05/03/2026",
        },
    ]
    panel.descricao.set_selected_values(["Bobina zincada"])
    panel.recebimento_de.setDate(QDate(2026, 1, 1))
    panel.recebimento_ate.setDate(QDate(2026, 1, 31))

    filtered = panel.apply_to_rows(rows)
    assert len(filtered) == 1
    assert filtered[0]["NF"] == "1"
    assert panel.selected_filters()["recebimento_de"] == date(2026, 1, 1)


def test_inventory_filter_clear_resets_dates():
    _ensure_app()
    panel = InventoryFilterPanel()
    panel.expedicao_de.setDate(QDate(2026, 2, 1))
    panel.nf.setText("ABC")
    panel.clear_filters()
    assert panel.nf.text() == ""
    assert panel.expedicao_de.is_empty()
    assert panel.selected_filters()["expedicao_de"] is None
    # Internamente guarda o mes atual para o popup do calendario.
    assert panel.expedicao_de.date() == QDate.currentDate()
    assert panel.apply_to_rows([{"NF": "ABC"}]) == [{"NF": "ABC"}]


def test_optional_date_edit_shows_blank_and_opens_on_current_month():
    from app.ui.components.advanced_filter_panel import OptionalDateEdit

    _ensure_app()
    edit = OptionalDateEdit()
    assert edit.is_empty()
    assert edit.date_or_none() is None
    assert edit.textFromDateTime(edit.dateTime()) == "—"
    assert edit.date() == QDate.currentDate()

    edit.setDate(QDate(2026, 3, 15))
    assert not edit.is_empty()
    assert edit.date_or_none() == date(2026, 3, 15)

    edit.clear()
    assert edit.is_empty()
    assert edit.date_or_none() is None
    assert edit.date() == QDate.currentDate()


def test_inventory_filter_ignores_empty_rows_when_catalog_loaded():
    _ensure_app()
    panel = InventoryFilterPanel()
    panel.set_catalog_options(
        {
            "status_fiscal": ["AG", "RE"],
            "status_operacional": ["OK"],
            "clientes": ["JAL"],
            "materiais": ["151381"],
            "descricoes": ["Desc"],
        }
    )
    panel.populate_values([])
    assert "JAL" in panel.cliente.options()
    assert "151381" in panel.material.options()
    assert "AG" in panel.status_fiscal.options()
    assert "OK" in panel.status_operacional.options()


def test_inventory_filter_statuses_refresh_from_stock_rows():
    _ensure_app()
    panel = InventoryFilterPanel()
    panel.set_catalog_options(
        {
            "status_fiscal": ["AG"],
            "status_operacional": ["OK"],
            "clientes": ["JAL"],
            "materiais": ["151381"],
            "descricoes": ["Desc"],
        }
    )
    panel.populate_values(
        [
            {"Status Fiscal": "Faturado SAP", "Status Operacional": "Em transito"},
            {"Status Fiscal": "RE", "Status Operacional": "OK"},
            {"Status Fiscal": "Faturado SAP", "Status Operacional": "Em transito"},
        ]
    )
    assert "Faturado SAP" in panel.status_fiscal.options()
    assert "RE" in panel.status_fiscal.options()
    # Merge preserva o valor original do catalogo alem dos novos vindos do estoque.
    assert "AG" in panel.status_fiscal.options()
    assert "Em transito" in panel.status_operacional.options()
    assert "OK" in panel.status_operacional.options()
    # Cadastro de cliente/material nao e sobrescrito pelo estoque quando catalogo ja veio.
    assert "JAL" in panel.cliente.options()


def test_inventory_filter_keeps_selection_when_defaults_wipe_catalog():
    """Defaults assincronos com listas vazias nao podem apagar a selecao do usuario."""
    _ensure_app()
    panel = InventoryFilterPanel()
    panel.set_catalog_options(
        {
            "status_fiscal": ["AG", "RE"],
            "status_operacional": ["OK", "NOK"],
            "clientes": ["JAL", "METALAC"],
            "materiais": ["151381"],
            "descricoes": ["Desc A"],
        }
    )
    panel.status_fiscal.set_selected_values(["RE"])
    panel.cliente.set_selected_values(["METALAC"])
    panel.material.set_selected_values(["151381"])

    # Simula o refresh de defaults (antes do worker) que limpava clientes/materiais.
    panel.set_catalog_options(
        {
            "status_fiscal": ["AG", "RE"],
            "status_operacional": ["Expedido", "NOK", "OK", "SAP"],
            "clientes": [],
            "materiais": [],
            "descricoes": [],
        }
    )

    selected = panel.selected_filters()
    assert selected["status_fiscal"] == ["RE"]
    assert selected["cliente"] == ["METALAC"]
    assert selected["material"] == ["151381"]
    assert "METALAC" in panel.cliente.options()
    assert "151381" in panel.material.options()
