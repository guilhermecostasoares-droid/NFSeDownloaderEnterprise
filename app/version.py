from __future__ import annotations

import os
import tomllib
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

APP_VERSION = "1.0.0"
APP_BUILD = os.environ.get("EXPEDIRE_BUILD", "").strip()
GIT_SHA = os.environ.get("GITHUB_SHA", os.environ.get("EXPEDIRE_GIT_SHA", "")).strip()


def app_version() -> str:
    try:
        return version("expedire-enterprise")
    except PackageNotFoundError:
        pyproject = Path(__file__).resolve().parents[1] / "pyproject.toml"
        if pyproject.exists():
            try:
                data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
                return str(data.get("project", {}).get("version") or APP_VERSION)
            except Exception:
                return APP_VERSION
        return APP_VERSION


def version_payload(environment: str) -> dict[str, str]:
    sha = GIT_SHA[:12] if GIT_SHA else ""
    return {
        "app": "Expedire Enterprise",
        "version": app_version(),
        "build": APP_BUILD,
        "environment": environment,
        "gitSha": sha,
    }


def version_label(environment: str) -> str:
    payload = version_payload(environment)
    parts = [f"v{payload['version']}", environment]
    if payload["build"]:
        parts.append(f"build {payload['build']}")
    if payload["gitSha"]:
        parts.append(payload["gitSha"])
    return " | ".join(parts)
