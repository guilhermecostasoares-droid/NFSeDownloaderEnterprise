from __future__ import annotations

import os
import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from PySide6.QtCore import Qt
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from app.services.appsheet.column_types import AppSheetType, ColumnTypeInfo

IMAGE_COLUMN_RE = re.compile(r"(imagem|image|foto|photo|fotograf)", re.IGNORECASE)
DRIVE_FILE_RE = re.compile(r"/d/([^/]+)")


def is_image_column(column_name: str, type_info: ColumnTypeInfo | None = None) -> bool:
    if type_info and type_info.appsheet_type == AppSheetType.IMAGE:
        return True
    return bool(IMAGE_COLUMN_RE.search(column_name or ""))


def build_image_value_widget(value: object, *, max_width: int = 420, max_height: int = 260) -> QWidget:
    text = str(value or "").strip()
    host = QWidget()
    layout = QVBoxLayout(host)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(6)

    image = QLabel()
    image.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    image.setMinimumHeight(80)

    pixmap = _load_pixmap(text)
    if pixmap and not pixmap.isNull():
        scaled = pixmap.scaled(
            max_width,
            max_height,
            Qt.KeepAspectRatio,
            Qt.SmoothTransformation,
        )
        image.setPixmap(scaled)
        layout.addWidget(image)
        return host

    fallback = QLabel("Imagem indisponível" if text else "Sem imagem")
    fallback.setWordWrap(True)
    fallback.setStyleSheet("color:#475569;")
    layout.addWidget(fallback)
    return host


def _load_pixmap(value: str) -> QPixmap | None:
    if not value:
        return None
    local = _resolve_local_image(value)
    if local is not None:
        pixmap = QPixmap(str(local))
        if not pixmap.isNull():
            return pixmap
    return None


def _resolve_local_image(value: str) -> Path | None:
    raw = value.strip().strip('"')
    if not raw:
        return None
    path = Path(raw)
    if path.is_absolute() and path.exists():
        return path
    normalized = raw.replace("/", os.sep)
    for root in _image_roots():
        candidate = root / normalized
        if candidate.exists():
            return candidate
        if os.sep in normalized:
            candidate = root / Path(normalized).name
            if candidate.exists():
                return candidate
    return None


def _image_roots() -> list[Path]:
    roots: list[Path] = []
    env = os.environ.get("EXPEDIRE_APPSHEET_IMAGE_ROOTS", "")
    for raw in env.split(os.pathsep):
        if raw.strip():
            roots.append(Path(raw.strip()))

    home = Path.home()
    roots.extend(
        [
            Path.cwd(),
            Path.cwd() / "downloads",
            Path.cwd() / "downloads" / "transport_photos",
            home / "NFSeDownloaderEnterprise" / "transport_photos",
        ]
    )
    result: list[Path] = []
    seen: set[str] = set()
    for root in roots:
        key = str(root)
        if key in seen:
            continue
        seen.add(key)
        if root.exists():
            result.append(root)
    return result


def _drive_file_id(value: str) -> str:
    parsed = urlparse(value)
    if "drive.google.com" not in parsed.netloc:
        return ""
    query_id = parse_qs(parsed.query).get("id", [""])[0]
    if query_id:
        return query_id
    match = DRIVE_FILE_RE.search(parsed.path)
    return match.group(1) if match else ""
