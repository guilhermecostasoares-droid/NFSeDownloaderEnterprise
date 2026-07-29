from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
VALID_ENVIRONMENTS = {"desenvolvimento", "homologacao", "producao", "teste"}


def load_environment_files() -> None:
    """Load .env and .env.<environment> without overriding existing variables."""
    _load_dotenv(PROJECT_ROOT / ".env")
    _load_dotenv(PROJECT_ROOT / f".env.{current_environment()}")


def current_environment() -> str:
    value = (
        os.environ.get("EXPEDIRE_ENV")
        or os.environ.get("APP_ENV")
        or "homologacao"
    )
    normalized = str(value).strip().casefold()
    return normalized if normalized in VALID_ENVIRONMENTS else "homologacao"


def environment_suffix() -> str:
    return current_environment().upper().replace("-", "_")


def database_dsn() -> str:
    load_environment_files()
    suffix = environment_suffix()
    candidates = (
        f"EXPEDIRE_POSTGRES_DSN_{suffix}",
        "EXPEDIRE_POSTGRES_DSN",
        "DATABASE_URL",
    )
    for name in candidates:
        dsn = os.environ.get(name, "").strip()
        if dsn:
            return dsn
    raise RuntimeError(
        "Configure EXPEDIRE_POSTGRES_DSN_HOMOLOGACAO, "
        "EXPEDIRE_POSTGRES_DSN_PRODUCAO ou EXPEDIRE_POSTGRES_DSN."
    )


def _load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))
