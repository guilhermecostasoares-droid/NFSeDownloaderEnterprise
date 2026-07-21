"""Build table -> spreadsheet mapping from htmlview page switchers."""

from __future__ import annotations

import json
import re
import urllib.request
from pathlib import Path

from app.services.appsheet.appsheet_manifest import get_manifest

SPREADSHEETS = [
    ("1FCRROyuuju0dBzLbpP5gjgNKwOTJdL2vGN4x6sFKpMs", "s1"),
    ("1CXwWUB--Tw9hma6fJVKEVHYLdtwklBM2nboes77Yth8", "movimentacoes"),
    ("1Hh2akXb9RRm3pDhSkPbr30K7CLdCMsBYX3BTbNPcLqM", "base"),
    ("1JzcQNJTEgm6AmjX3t1u-zd2YLccWiJIZKs2UAEsGu1c", "s4"),
    ("1xcRbRIcufUbTy1Znj6mfvT8fPliKgUtxiFXZPDcRlxE", "estoque"),
    ("1oMHLx5KviN2QTveC5zy4ZIl_fxUI9GqjgIGphJ6B3Tg", "s6"),
]


def fetch_html(spreadsheet_id: str) -> str:
    errors = []
    for url in (
        f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/htmlview",
        f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/pubhtml",
        f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/pub?output=html",
    ):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as response:
                return response.read().decode("utf-8", "replace")
        except Exception as exc:  # noqa: BLE001
            errors.append(f"{url}: {exc}")
    raise RuntimeError("; ".join(errors))


def extract_tabs(html: str) -> list[dict]:
    title_match = re.search(r"<title>(.*?)</title>", html, re.I | re.S)
    title = re.sub(r"\s+", " ", title_match.group(1) if title_match else "").strip()
    tabs = []
    for name, gid in re.findall(
        r'items\.push\(\{name:\s*"([^"]+)"[\s\S]*?gid:\s*"([^"]+)"',
        html,
    ):
        tabs.append({"name": name.encode("utf-8").decode("unicode_escape"), "gid": gid})
    # Fallback for pubhtml sheet links
    if not tabs:
        for name, gid in re.findall(
            r'id="sheet-button-(\d+)"[^>]*>[\s\S]*?<span[^>]*>([^<]+)</span>',
            html,
        ):
            tabs.append({"name": name_clean(name if False else gid), "gid": name})
        # Actually swapped - fix:
    if not tabs:
        for gid, name in re.findall(
            r'id="sheet-button-(-?\d+)"[\s\S]{0,200}?>([^<]{1,80})</',
            html,
        ):
            tabs.append({"name": name.strip(), "gid": gid})
    return {"title": title, "tabs": tabs}


def name_clean(value: str) -> str:
    return value


def main() -> None:
    workbook_tabs = {}
    for spreadsheet_id, label in SPREADSHEETS:
        try:
            html = fetch_html(spreadsheet_id)
            Path(f"scripts/manual/_html_{label}.html").write_text(html, encoding="utf-8")
            info = extract_tabs(html)
            workbook_tabs[spreadsheet_id] = {
                "label": label,
                "title": info["title"],
                "tabs": info["tabs"],
            }
            print(label, info["title"], "tabs", len(info["tabs"]))
            for tab in info["tabs"][:8]:
                print(" ", tab)
        except Exception as exc:  # noqa: BLE001
            workbook_tabs[spreadsheet_id] = {"label": label, "error": str(exc)}
            print(label, "ERROR", exc)

    manifest = get_manifest()
    table_names = {table.name for table in manifest.tables}
    mapping = {}
    collisions = []
    for spreadsheet_id, info in workbook_tabs.items():
        for tab in info.get("tabs") or []:
            name = tab["name"]
            # Normalize common encoding issues already handled
            if name in table_names:
                if name in mapping and mapping[name]["spreadsheet_id"] != spreadsheet_id:
                    collisions.append((name, mapping[name], spreadsheet_id))
                mapping[name] = {
                    "spreadsheet_id": spreadsheet_id,
                    "sheet_name": name,
                    "gid": tab["gid"],
                }

    unmatched_tables = sorted(table_names - set(mapping))
    unused_tabs = []
    for spreadsheet_id, info in workbook_tabs.items():
        for tab in info.get("tabs") or []:
            if tab["name"] not in table_names:
                unused_tabs.append(
                    {
                        "spreadsheet_id": spreadsheet_id,
                        "sheet_name": tab["name"],
                        "gid": tab["gid"],
                    }
                )

    result = {
        "workbooks": workbook_tabs,
        "table_sheets": mapping,
        "unmatched_tables": unmatched_tables,
        "unused_tabs": unused_tabs,
        "collisions": collisions,
    }
    Path("scripts/manual/terminal_spreadsheet_map.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print("mapped", len(mapping), "unmatched", len(unmatched_tables), "unused", len(unused_tabs))


if __name__ == "__main__":
    main()
