"""Discover Terminal spreadsheet tab names and Bases de Dados mapping via AppSheet."""

from __future__ import annotations

import json
import re
import urllib.request
from pathlib import Path

from app.config.config_manager import ConfigManager
from app.services.appsheet.appsheet_client import AppSheetClient
from app.services.appsheet.appsheet_manifest import get_manifest

IDS = {
    "1FCRROyuuju0dBzLbpP5gjgNKwOTJdL2vGN4x6sFKpMs": "unknown_1",
    "1CXwWUB--Tw9hma6fJVKEVHYLdtwklBM2nboes77Yth8": "movimentacoes",
    "1Hh2akXb9RRm3pDhSkPbr30K7CLdCMsBYX3BTbNPcLqM": "base",
    "1JzcQNJTEgm6AmjX3t1u-zd2YLccWiJIZKs2UAEsGu1c": "unknown_2",
    "1xcRbRIcufUbTy1Znj6mfvT8fPliKgUtxiFXZPDcRlxE": "estoque",
    "1oMHLx5KviN2QTveC5zy4ZIl_fxUI9GqjgIGphJ6B3Tg": "unknown_3",
}


def probe_html(spreadsheet_id: str) -> dict:
    url = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/htmlview"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=25) as response:
            html = response.read().decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        return {"id": spreadsheet_id, "error": str(exc)}

    title_match = re.search(r"<title>(.*?)</title>", html, re.I | re.S)
    title = re.sub(r"\s+", " ", title_match.group(1) if title_match else "").strip()
    # Sheet names often appear as ["Name",gid,...] in bootstrap JSON
    tabs = re.findall(r'\["([^"\\]{1,80})",\d+,\d+,\d+\]', html)
    tabs2 = re.findall(r'"name"\s*:\s*"([^"]{1,80})"\s*,\s*"sheetId"\s*:\s*\d+', html)
    gids = re.findall(r"[?&]gid=(\d+)", html)
    return {
        "id": spreadsheet_id,
        "title": title,
        "tabs": tabs[:50] or tabs2[:50],
        "gids_sample": gids[:20],
        "html_len": len(html),
    }


def main() -> None:
    html_results = [probe_html(sid) for sid in IDS]
    Path("scripts/manual/probe_sheets_html.json").write_text(
        json.dumps(html_results, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print("HTML probe done")

    cfg = ConfigManager().all()
    apps = cfg.get("appsheet") or {}
    client = AppSheetClient(
        apps["app_id"],
        apps["application_access_key"],
        locale=apps.get("locale", "pt-BR"),
        timezone=apps.get("timezone", "America/Sao_Paulo"),
    )

    for table_name in ("Bases de Dados", "Cadastros", "Importação"):
        try:
            rows = client.find(
                table_name,
                selector=(
                    f'Top(OrderBy(Filter("{table_name}", TRUE), [_RowNumber], FALSE), 50)'
                ),
            )
        except Exception as exc:  # noqa: BLE001
            print(table_name, "ERROR", exc)
            continue
        print(table_name, "rows", len(rows))
        if rows:
            print(" columns", list(rows[0].keys())[:40])
            Path(f"scripts/manual/probe_table_{table_name.replace(' ', '_')}.json").write_text(
                json.dumps(rows[:20], indent=2, ensure_ascii=False),
                encoding="utf-8",
            )

    # Also dump first row keys for priority tables to confirm they exist
    for table_name in ("Agendamentos", "Descarga", "Entradas", "Entrada de lotes"):
        try:
            rows = client.find(
                table_name,
                selector=(
                    f'Top(OrderBy(Filter("{table_name}", TRUE), [_RowNumber], FALSE), 1)'
                ),
            )
            print(table_name, "ok", list(rows[0].keys())[:8] if rows else "empty")
        except Exception as exc:  # noqa: BLE001
            print(table_name, "ERROR", exc)


if __name__ == "__main__":
    main()
