"""Utilitários de numeração de RPS municipal."""

from __future__ import annotations

import re
from pathlib import Path
from xml.etree import ElementTree as ET


def extract_rps_number_from_xml(content: str | bytes) -> int | None:
    """Extrai IdentificacaoRps/Numero de um XML ABRASF (NFS-e ou RPS)."""
    if isinstance(content, bytes):
        text = content.decode("utf-8", errors="ignore")
    else:
        text = str(content or "")
    if not text.strip():
        return None
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        match = re.search(
            r"<IdentificacaoRps[^>]*>\s*<Numero>\s*(\d+)\s*</Numero>",
            text,
            flags=re.IGNORECASE | re.DOTALL,
        )
        return int(match.group(1)) if match else None

    for node in root.iter():
        local = node.tag.split("}")[-1] if "}" in str(node.tag) else str(node.tag)
        if local != "IdentificacaoRps":
            continue
        for child in list(node):
            child_local = child.tag.split("}")[-1] if "}" in child.tag else child.tag
            if child_local == "Numero" and (child.text or "").strip().isdigit():
                return int((child.text or "").strip())
    return None


def find_max_rps_in_folder(folder: str | Path) -> int:
    """Varre XMLs locais e retorna o maior número de RPS encontrado."""
    path = Path(folder or "")
    if not path.is_dir():
        return 0
    maximum = 0
    for file_path in path.rglob("*.xml"):
        try:
            number = extract_rps_number_from_xml(file_path.read_bytes())
        except Exception:
            continue
        if number and number > maximum:
            maximum = number
    return maximum
