"""Predicados multi-selecao (op 'in') aplicados em memoria pelo repositorio Postgres.

Cobre o caminho usado quando a tabela de destino ainda nao foi materializada
(_filter_payloads_in_memory), sem depender de uma conexao real com o banco.
"""

from app.repositories.postgres_appsheet_cache_repository import (
    PostgresAppSheetCacheRepository,
)
from app.services.appsheet.server_query_filters import panel_filters_to_column_predicates


def test_row_matches_predicates_in_op_matches_any_selected_value():
    predicates = [
        {"op": "in", "columns": ("StatusFiscal", "Status Fiscal"), "values": ["AG", "RE"]}
    ]
    assert PostgresAppSheetCacheRepository._row_matches_predicates(
        {"StatusFiscal": "AG"}, predicates
    )
    assert PostgresAppSheetCacheRepository._row_matches_predicates(
        {"StatusFiscal": "RE"}, predicates
    )
    assert not PostgresAppSheetCacheRepository._row_matches_predicates(
        {"StatusFiscal": "Faturado SAP"}, predicates
    )


def test_row_matches_predicates_eq_stays_single_value():
    predicates = [{"op": "eq", "columns": ("Status Operacional",), "value": "OK"}]
    assert PostgresAppSheetCacheRepository._row_matches_predicates(
        {"Status Operacional": "OK"}, predicates
    )
    assert not PostgresAppSheetCacheRepository._row_matches_predicates(
        {"Status Operacional": "NOK"}, predicates
    )


def test_estoque_multi_select_predicates_match_in_memory_end_to_end():
    """selected_filters() do painel -> predicados -> matching em memoria."""
    filters = {
        "status_fiscal": ["AG", "RE"],
        "cliente": ["Arcelor", "JAL"],
    }
    predicates = panel_filters_to_column_predicates("Estoque Atual", filters)

    matching_row = {"StatusFiscal": "RE", "NomeCliente": "JAL"}
    other_status_row = {"StatusFiscal": "Faturado SAP", "NomeCliente": "JAL"}
    other_client_row = {"StatusFiscal": "AG", "NomeCliente": "Outro Cliente"}

    assert PostgresAppSheetCacheRepository._row_matches_predicates(
        matching_row, predicates
    )
    assert not PostgresAppSheetCacheRepository._row_matches_predicates(
        other_status_row, predicates
    )
    assert not PostgresAppSheetCacheRepository._row_matches_predicates(
        other_client_row, predicates
    )


def test_transportes_date_range_accepts_iso_and_br_formats():
    from datetime import date

    predicates = [
        {
            "op": "date_range",
            "columns": ("DataPrevista", "Data prevista"),
            "start": date(2026, 7, 1),
            "end": date(2026, 7, 31),
        }
    ]
    assert PostgresAppSheetCacheRepository._row_matches_predicates(
        {"DataPrevista": "2026-07-03 00:00:00"}, predicates
    )
    assert PostgresAppSheetCacheRepository._row_matches_predicates(
        {"DataPrevista": "15/07/2026"}, predicates
    )
    assert not PostgresAppSheetCacheRepository._row_matches_predicates(
        {"DataPrevista": "2026-06-30 00:00:00"}, predicates
    )
    assert not PostgresAppSheetCacheRepository._row_matches_predicates(
        {"DataPrevista": "01/08/2026"}, predicates
    )
