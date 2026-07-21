"""Cópia de PDFs de NFS-e já baixados para uma pasta de destino."""

from __future__ import annotations

import shutil
from pathlib import Path


def pdf_file_ready(record) -> Path | None:
    path = Path(str(getattr(record, "pdf_path", "") or "").strip())
    if path.is_file() and path.stat().st_size > 0:
        return path
    return None


def partition_records_by_pdf(records):
    """Separa registros com PDF válido dos que ainda não têm download."""
    available = []
    missing = []
    for record in records or []:
        path = pdf_file_ready(record)
        if path is not None:
            available.append((record, path))
        else:
            missing.append(record)
    return available, missing


def unique_destination(destination: Path, filename: str) -> Path:
    target = destination / filename
    if not target.exists():
        return target
    stem = target.stem
    suffix = target.suffix
    index = 2
    while True:
        candidate = destination / f"{stem}_{index}{suffix}"
        if not candidate.exists():
            return candidate
        index += 1


def copy_pdfs_to_folder(records, destination_folder):
    """
    Copia PDFs já baixados para a pasta destino.

    Retorna dict com contagens e caminhos.
    """
    destination = Path(destination_folder)
    destination.mkdir(parents=True, exist_ok=True)

    available, missing = partition_records_by_pdf(records)
    copied = []
    errors = []

    for record, source in available:
        try:
            target = unique_destination(destination, source.name)
            shutil.copy2(source, target)
            copied.append(str(target))
        except OSError as error:
            label = (
                str(getattr(record, "nfse_number", "") or "").strip()
                or str(getattr(record, "customer_invoice", "") or "").strip()
                or source.name
            )
            errors.append(f"{label}: {error}")

    return {
        "destination": str(destination.resolve()),
        "copied": len(copied),
        "missing": len(missing),
        "errors": errors,
        "copied_paths": copied,
        "missing_records": missing,
    }
