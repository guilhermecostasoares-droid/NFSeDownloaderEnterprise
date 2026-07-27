"""Utilitarios compartilhados para scripts PostgreSQL do piloto Neon."""

from __future__ import annotations

import os
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]


def load_dotenv() -> None:
    env_path = PROJECT_ROOT / ".env"
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def postgres_dsn() -> str:
    load_dotenv()
    dsn = os.environ.get("EXPEDIRE_POSTGRES_DSN", "").strip()
    if not dsn:
        raise SystemExit(
            "Defina EXPEDIRE_POSTGRES_DSN no ambiente ou no arquivo .env."
        )
    return dsn
