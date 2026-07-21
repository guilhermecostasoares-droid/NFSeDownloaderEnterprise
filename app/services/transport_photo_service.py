"""Armazenamento local de evidencias fotograficas dos transportes."""

from __future__ import annotations

import shutil
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any


class TransportPhotoError(RuntimeError):
    pass


class TransportPhotoService:
    FOLDER_NAME = "transport_photos"

    def __init__(self, config: Any):
        self.config = config

    def upload(self, image_path: str) -> str:
        source = Path(image_path)
        if not source.is_file():
            raise TransportPhotoError("Selecione um arquivo de imagem valido.")

        target_dir = self._target_dir()
        target_dir.mkdir(parents=True, exist_ok=True)
        filename = f"{datetime.now():%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:8]}{source.suffix.lower()}"
        target = target_dir / filename
        try:
            shutil.copy2(source, target)
        except OSError as exc:
            raise TransportPhotoError(f"Nao foi possivel salvar a imagem localmente: {exc}") from exc
        return str(target.resolve())

    def _target_dir(self) -> Path:
        configured = str(self.config.get("transport_photo_folder", "") or "").strip()
        if configured:
            return Path(configured).expanduser()
        download_folder = Path(str(self.config.get("download_folder", "downloads") or "downloads"))
        return download_folder / self.FOLDER_NAME
