"""User-local encrypted secret helpers for desktop settings."""

from __future__ import annotations

import base64
import ctypes
import os
from ctypes import wintypes
from typing import Any


class SecureLocalSecretError(RuntimeError):
    pass


class _DataBlob(ctypes.Structure):
    _fields_ = [
        ("cbData", wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_ubyte)),
    ]


def protect_secret(secret: str) -> str:
    value = str(secret or "")
    if not value:
        return ""
    if os.name != "nt":
        raise SecureLocalSecretError("Armazenamento protegido disponivel somente no Windows.")
    encrypted = _crypt_protect(value.encode("utf-8"))
    return "dpapi:" + base64.b64encode(encrypted).decode("ascii")


def reveal_secret(protected_value: str) -> str:
    raw = str(protected_value or "")
    if not raw or not raw.startswith("dpapi:") or os.name != "nt":
        return ""
    try:
        encrypted = base64.b64decode(raw.removeprefix("dpapi:"), validate=True)
        return _crypt_unprotect(encrypted).decode("utf-8")
    except Exception:
        return ""


def secret_from_config(config: Any, name: str) -> str:
    settings = config if isinstance(config, dict) else {}
    secrets = settings.get("secure_secrets", {})
    if not isinstance(secrets, dict):
        return ""
    return reveal_secret(str(secrets.get(name) or ""))


def set_config_secret(config_manager: Any, name: str, secret: str) -> None:
    current = config_manager.get("secure_secrets", {}) or {}
    secrets = dict(current) if isinstance(current, dict) else {}
    secrets[name] = protect_secret(secret)
    config_manager.set("secure_secrets", secrets)


def _crypt_protect(data: bytes) -> bytes:
    blob_in = _blob_from_bytes(data)
    blob_out = _DataBlob()
    if not ctypes.windll.crypt32.CryptProtectData(
        ctypes.byref(blob_in),
        None,
        None,
        None,
        None,
        0x01,
        ctypes.byref(blob_out),
    ):
        raise SecureLocalSecretError("Nao foi possivel proteger o segredo local.")
    return _bytes_from_blob(blob_out)


def _crypt_unprotect(data: bytes) -> bytes:
    blob_in = _blob_from_bytes(data)
    blob_out = _DataBlob()
    if not ctypes.windll.crypt32.CryptUnprotectData(
        ctypes.byref(blob_in),
        None,
        None,
        None,
        None,
        0x01,
        ctypes.byref(blob_out),
    ):
        raise SecureLocalSecretError("Nao foi possivel abrir o segredo local.")
    return _bytes_from_blob(blob_out)


def _blob_from_bytes(data: bytes) -> _DataBlob:
    buffer = (ctypes.c_ubyte * len(data)).from_buffer_copy(data)
    return _DataBlob(len(data), buffer)


def _bytes_from_blob(blob: _DataBlob) -> bytes:
    try:
        return ctypes.string_at(blob.pbData, blob.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(blob.pbData)
