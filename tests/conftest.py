from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
PYTEST_TEMP_ROOT = PROJECT_ROOT / ".tmp"
PYTEST_TEMP_ROOT.mkdir(exist_ok=True)
os.environ.setdefault("TMP", str(PYTEST_TEMP_ROOT))
os.environ.setdefault("TEMP", str(PYTEST_TEMP_ROOT))
os.environ.setdefault("TMPDIR", str(PYTEST_TEMP_ROOT))
tempfile.tempdir = str(PYTEST_TEMP_ROOT)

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
