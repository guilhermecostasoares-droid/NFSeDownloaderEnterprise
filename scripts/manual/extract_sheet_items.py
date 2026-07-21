"""Extract page switcher items array from htmlview."""

from __future__ import annotations

import json
import re
from pathlib import Path

FILES = {
    "movimentacoes": Path("scripts/manual/_html_movimentacoes.html"),
    "base": Path("scripts/manual/_html_base.html"),
}


def extract_items(html: str) -> list[dict]:
    match = re.search(r"var items = (\[.*?\]);", html, flags=re.S)
    if not match:
        return []
    raw = match.group(1)
    # items typically: [["Name", "gid"], ...] or objects
    try:
        data = json.loads(raw)
        return data
    except json.JSONDecodeError:
        # Sometimes single quotes
        try:
            data = json.loads(raw.replace("'", '"'))
            return data
        except json.JSONDecodeError:
            return [{"raw": raw[:2000]}]


def main() -> None:
    result = {}
    for label, path in FILES.items():
        html = path.read_text(encoding="utf-8", errors="replace")
        items = extract_items(html)
        result[label] = items
        print(label, "count", len(items))
        for item in items[:60]:
            print(" ", item)

    Path("scripts/manual/probe_sheet_items.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
