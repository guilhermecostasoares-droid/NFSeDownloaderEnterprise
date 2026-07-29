"""Factory do backend Terminal."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from app.core.tenant_context import TenantContext
from app.services.appsheet.appsheet_client import AppSheetError
from app.services.appsheet.postgres_terminal_client import PostgresTerminalClient

CONFIG_DIR = Path(__file__).resolve().parents[2] / "config"
PROJECT_ROOT = Path(__file__).resolve().parents[3]


def resolve_backend_name(config: dict[str, Any]) -> str:
    """Retorna o backend ativo do Terminal."""
    del config
    return "postgres"


def is_terminal_configured(config: dict[str, Any]) -> bool:
    del config
    return bool(_postgres_dsn_configured())


def build_terminal_cache(config: dict[str, Any], *, database=None):
    del database
    from app.repositories.postgres_appsheet_cache_repository import (
        PostgresAppSheetCacheRepository,
    )

    try:
        tenant = TenantContext.from_config(config)
        return PostgresAppSheetCacheRepository(
            company_id=tenant.company_id,
            branch_id=tenant.branch_id,
        )
    except RuntimeError as error:
        raise AppSheetError(str(error)) from error


def build_terminal_client(config: dict[str, Any], *, database=None, cache=None):
    """Constroi o cliente do Terminal conforme o backend configurado."""
    cache = cache or build_terminal_cache(config, database=database)
    return PostgresTerminalClient(cache)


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


def _postgres_dsn_configured() -> str:
    env_path = PROJECT_ROOT / ".env"
    if env_path.exists():
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            if key.strip() == "EXPEDIRE_POSTGRES_DSN":
                dsn = value.strip().strip('"').strip("'")
                if dsn:
                    return dsn
    return os.environ.get("EXPEDIRE_POSTGRES_DSN", "").strip()
