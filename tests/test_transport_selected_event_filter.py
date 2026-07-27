"""Filtro de eventos do lote na tela Carregamento Selecionado."""

from app.ui.pages.terminal_transport_selected_dialog import (
    filter_related_panel_rows,
    is_saida_lot_event,
)


def test_is_saida_lot_event_accepts_saida_and_expedicao():
    assert is_saida_lot_event({"Tipo Evento": "Saida"})
    assert is_saida_lot_event({"TipoEvento": "Expedicao"})
    assert is_saida_lot_event({"Tipo Evento": "Expedição Fiscal"})
    assert is_saida_lot_event({"Tipo Evento": "Separacao", "Status": "Expedido"})


def test_is_saida_lot_event_rejects_other_types():
    assert not is_saida_lot_event({"Tipo Evento": "Separacao"})
    assert not is_saida_lot_event({"Tipo Evento": "Recepcao"})
    assert not is_saida_lot_event({"Tipo Evento": "MarcacaoFisica"})
    assert not is_saida_lot_event({})


def test_filter_related_panel_rows_only_saidas_for_eventos():
    rows = [
        {"EventoId": "1", "Tipo Evento": "Separacao"},
        {"EventoId": "2", "Tipo Evento": "Saida"},
        {"EventoId": "3", "Tipo Evento": "Recepcao"},
        {"EventoId": "4", "Tipo Evento": "Expedicao"},
    ]
    filtered = filter_related_panel_rows("Eventos do Lote", rows)
    assert [row["EventoId"] for row in filtered] == ["2", "4"]


def test_filter_related_panel_rows_passthrough_other_tables():
    rows = [{"Tipo Evento": "Separacao"}]
    assert filter_related_panel_rows("Fotos Transporte", rows) == rows
