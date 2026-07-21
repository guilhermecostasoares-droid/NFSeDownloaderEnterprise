"""Factory do backend Terminal baseado somente no SQLite local."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from app.services.appsheet.appsheet_client import AppSheetError
from app.services.appsheet.sqlite_terminal_client import SQLiteTerminalClient

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"
PROJECT_ROOT = Path(__file__).resolve().parents[3]


def resolve_backend_name(config: dict[str, Any]) -> str:
    """Retorna o backend ativo do Terminal.

    A aplicacao nao escolhe mais Google Sheets/AppSheet em tempo de execucao.
    Configuracoes antigas sao ignoradas para manter a inicializacao local e
    previsivel.
    """
    del config
    return "sqlite"


def is_terminal_configured(config: dict[str, Any]) -> bool:
    del config
    return True


def build_terminal_client(config: dict[str, Any], *, database=None):
    """Constroi o cliente local SQLite do Terminal."""
    del config
    if database is None:
        raise AppSheetError("Backend SQLite requer a instancia do banco local.")
    from app.repositories.appsheet_cache_repository import AppSheetCacheRepository

    return SQLiteTerminalClient(AppSheetCacheRepository(database))


def _resolve_credentials_path(raw: Any) -> Path | None:
    """Mantido apenas para compatibilidade com imports antigos em testes/scripts."""
    text = str(raw or "").strip()
    if not text:
        return None
    path = Path(text)
    if path.is_absolute():
        return path
    for base in (CONFIG_DIR, PROJECT_ROOT, Path.cwd()):
        candidate = (base / path).resolve()
        if candidate.exists():
            return candidate
    return (CONFIG_DIR / path).resolve()
