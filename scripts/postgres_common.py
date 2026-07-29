"""Utilitarios compartilhados para scripts PostgreSQL do piloto Neon."""

from __future__ import annotations

import os
from pathlib import Path

from app.core.environment import database_dsn, load_environment_files

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def load_dotenv() -> None:
    load_environment_files()


def postgres_dsn() -> str:
    try:
        return database_dsn()
    except RuntimeError as error:
        raise SystemExit(str(error)) from error
