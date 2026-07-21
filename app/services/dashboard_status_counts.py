"""Contagens de status operacional para o dashboard."""

from __future__ import annotations

from app.services.management_status_filter import STATUS_FILTER_OPTIONS, status_condition

STATUS_COUNT_QUERIES = {
    key: condition.strip()
    for key, _ in STATUS_FILTER_OPTIONS
    if key != "todos" and (condition := status_condition(key)) is not None
}
