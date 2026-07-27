from __future__ import annotations

from pathlib import Path

import pytest

SLOW_TEST_FILES = {
    "test_nfse_download_service.py",
    "test_postgres_cache_repository_filters.py",
    "test_sap_terminal_api.py",
    "test_sap_terminal_events.py",
    "test_management_upload_import.py",
    "test_management_entrada_import.py",
}


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        filename = Path(str(item.fspath)).name
        if filename in SLOW_TEST_FILES:
            item.add_marker(pytest.mark.slow)
            item.add_marker(pytest.mark.integration)
