from __future__ import annotations

import json
import re
from pathlib import Path

from app.services.appsheet.appsheet_manifest import get_manifest

FILES = {
    "1CXwWUB--Tw9hma6fJVKEVHYLdtwklBM2nboes77Yth8": "scripts/manual/_html_movimentacoes.html",
    "1Hh2akXb9RRm3pDhSkPbr30K7CLdCMsBYX3BTbNPcLqM": "scripts/manual/_html_base.html",
    "1xcRbRIcufUbTy1Znj6mfvT8fPliKgUtxiFXZPDcRlxE": "scripts/manual/_html_estoque.html",
}


def extract_tabs(html: str) -> list[dict]:
    tabs = []
    for name, gid in re.findall(
        r'items\.push\(\{name:\s*"([^"]+)"[\s\S]*?gid:\s*"([^"]+)"',
        html,
    ):
        decoded = bytes(name, "utf-8").decode("unicode_escape")
        tabs.append({"name": decoded, "gid": gid})
    return tabs


def main() -> None:
    manifest = get_manifest()
    table_names = set(manifest.tables.keys()) if isinstance(manifest.tables, dict) else {
        t.name for t in manifest.tables
    }

    workbooks = {}
    mapping = {}
    for spreadsheet_id, path in FILES.items():
        html = Path(path).read_text(encoding="utf-8", errors="replace")
        title_match = re.search(r"<title>(.*?)</title>", html, re.I | re.S)
        title = re.sub(r"\s+", " ", title_match.group(1) if title_match else "").strip()
        tabs = extract_tabs(html)
        workbooks[spreadsheet_id] = {"title": title, "tabs": tabs}
        print(spreadsheet_id[:12], title, len(tabs))
        for tab in tabs:
            print(" ", tab["name"])
            if tab["name"] in table_names:
                mapping[tab["name"]] = {
                    "spreadsheet_id": spreadsheet_id,
                    "sheet_name": tab["name"],
                    "gid": tab["gid"],
                }

    unmatched = sorted(table_names - set(mapping))
    result = {
        "workbooks": workbooks,
        "table_sheets": mapping,
        "unmatched_tables": unmatched,
        "private_spreadsheets_pending_auth": [
            "1FCRROyuuju0dBzLbpP5gjgNKwOTJdL2vGN4x6sFKpMs",
            "1JzcQNJTEgm6AmjX3t1u-zd2YLccWiJIZKs2UAEsGu1c",
            "1oMHLx5KviN2QTveC5zy4ZIl_fxUI9GqjgIGphJ6B3Tg",
        ],
    }
    Path("scripts/manual/terminal_spreadsheet_map.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print("mapped", len(mapping), "unmatched", len(unmatched))
    print("unmatched:", unmatched)


if __name__ == "__main__":
    main()
