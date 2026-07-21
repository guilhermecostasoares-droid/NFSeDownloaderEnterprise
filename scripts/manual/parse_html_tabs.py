"""Find sheet switcher entries in saved htmlview files."""

from __future__ import annotations

import json
import re
from pathlib import Path

FILES = {
    "movimentacoes": Path("scripts/manual/_html_movimentacoes.html"),
    "base": Path("scripts/manual/_html_base.html"),
}


def main() -> None:
    for label, path in FILES.items():
        html = path.read_text(encoding="utf-8", errors="replace")
        print("====", label, "len", len(html))
        # Print lines containing sheet-related markers
        markers = (
            "docs-sheet",
            "sheetName",
            "sheet-button",
            "gid=",
            "sheets",
            "Agendamentos",
            "Descarga",
            "Motoristas",
        )
        hits = []
        for idx, line in enumerate(html.splitlines()):
            lower = line.lower()
            if any(marker.lower() in line for marker in markers):
                if len(line) > 300:
                    # extract nearby names
                    names = re.findall(r">([A-Za-zÀ-ú0-9 /_\-]{2,40})<", line)
                    hits.append((idx, "LONG", names[:30], line[:120]))
                else:
                    hits.append((idx, line.strip()[:240]))
        for item in hits[:40]:
            print(item)

        # Extract all text between >...< that looks like sheet tabs near gid list
        # Google sometimes embeds: items:[["Sheet1",0],["Sheet2",1]]
        for pattern in [
            r"\[\s*\"([^\"]{1,60})\"\s*,\s*\d+\s*\]",
            r"sheetName\\\":\\\"([^\\\"]+)\\\"",
            r"\\\\x22([^\\\\]{1,60})\\\\x22,(\d{6,})",
        ]:
            found = re.findall(pattern, html)
            print("pattern", pattern[:40], "->", found[:40])


if __name__ == "__main__":
    main()
