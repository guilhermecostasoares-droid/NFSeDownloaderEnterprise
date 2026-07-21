"""Probe Google Spreadsheet titles/tabs without auth (best-effort)."""

from __future__ import annotations

import json
import re
import urllib.request
from pathlib import Path

IDS = [
    "1FCRROyuuju0dBzLbpP5gjgNKwOTJdL2vGN4x6sFKpMs",
    "1CXwWUB--Tw9hma6fJVKEVHYLdtwklBM2nboes77Yth8",
    "1Hh2akXb9RRm3pDhSkPbr30K7CLdCMsBYX3BTbNPcLqM",
    "1JzcQNJTEgm6AmjX3t1u-zd2YLccWiJIZKs2UAEsGu1c",
    "1xcRbRIcufUbTy1Znj6mfvT8fPliKgUtxiFXZPDcRlxE",
    "1oMHLx5KviN2QTveC5zy4ZIl_fxUI9GqjgIGphJ6B3Tg",
]


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=25) as response:
        return response.read().decode("utf-8", "replace")


def extract_title(html: str) -> str:
    match = re.search(r"<title>(.*?)</title>", html, re.I | re.S)
    if not match:
        return ""
    return re.sub(r"\s+", " ", match.group(1)).strip()


def extract_tabs(html: str) -> list[str]:
    patterns = [
        r'"sheets":\[(.*?)\](?:,\"spreadsheetId\"|\},"tables")',
        r'\["([^"]{1,80})",\d+,\d+,\d+\]',
        r'"title":"([^"]{1,80})","sheetId":\d+',
        r'docs-sheet-tab-name[^>]*>\s*(?:<[^>]+>)?([^<]{1,80})',
    ]
    names: list[str] = []
    for pattern in patterns:
        found = re.findall(pattern, html)
        for item in found:
            text = item if isinstance(item, str) else str(item)
            text = text.strip()
            if text and text not in names and len(text) < 80:
                names.append(text)
        if names:
            break
    return names


def main() -> None:
    results = []
    for spreadsheet_id in IDS:
        entry = {"id": spreadsheet_id, "title": "", "tabs": [], "error": ""}
        for suffix in ("htmlview", "pubhtml"):
            url = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/{suffix}"
            try:
                html = fetch(url)
            except Exception as exc:  # noqa: BLE001
                entry["error"] = f"{suffix}: {exc}"
                continue
            entry["title"] = extract_title(html)
            entry["tabs"] = extract_tabs(html)
            entry["error"] = ""
            entry["probe"] = suffix
            entry["html_len"] = len(html)
            if entry["tabs"] or "Google Sheets" in entry["title"]:
                break
        results.append(entry)
        print(json.dumps(entry, ensure_ascii=False))

    out = Path("scripts/manual/probe_terminal_spreadsheets_result.json")
    out.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print("wrote", out)


if __name__ == "__main__":
    main()
