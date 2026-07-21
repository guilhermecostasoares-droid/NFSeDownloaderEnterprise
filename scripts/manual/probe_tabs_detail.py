"""Extract sheet tab names from Google Sheets htmlview HTML."""

from __future__ import annotations

import json
import re
import urllib.request
from pathlib import Path

TARGETS = {
    "1CXwWUB--Tw9hma6fJVKEVHYLdtwklBM2nboes77Yth8": "movimentacoes",
    "1Hh2akXb9RRm3pDhSkPbr30K7CLdCMsBYX3BTbNPcLqM": "base",
    "1xcRbRIcufUbTy1Znj6mfvT8fPliKgUtxiFXZPDcRlxE": "estoque",
    "1FCRROyuuju0dBzLbpP5gjgNKwOTJdL2vGN4x6sFKpMs": "a",
    "1JzcQNJTEgm6AmjX3t1u-zd2YLccWiJIZKs2UAEsGu1c": "b",
    "1oMHLx5KviN2QTveC5zy4ZIl_fxUI9GqjgIGphJ6B3Tg": "c",
}


def main() -> None:
    out = {}
    for spreadsheet_id, label in TARGETS.items():
        url = f"https://docs.google.com/spreadsheets/d/{spreadsheet_id}/htmlview"
        entry = {"id": spreadsheet_id, "label": label}
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=30) as response:
                html = response.read().decode("utf-8", "replace")
        except Exception as exc:  # noqa: BLE001
            entry["error"] = str(exc)
            out[label] = entry
            print(label, "ERR", exc)
            continue

        path = Path(f"scripts/manual/_html_{label}.html")
        path.write_text(html, encoding="utf-8")
        title = re.search(r"<title>(.*?)</title>", html, re.I | re.S)
        entry["title"] = re.sub(r"\s+", " ", title.group(1) if title else "").strip()

        # Try several known Google Sheets bootstrap patterns
        patterns = {
            "switcherItem": r"docs-sheet-switcher-item[^>]*>.*?>([^<]{1,80})</",
            "tabName": r"docs-sheet-tab-name[^>]*>\s*([^<]{1,80})\s*<",
            "quotedSheetIdPair": r'"([^"]{1,80})"\s*,\s*(\d{5,})',
            "nameSheetId": r'"name":"([^"]+)","sheetId":(\d+)',
            "gidNameNearby": r'gid=(\d+)[^|]{0,200}?name[^:]{0,20}:\s*"([^"]+)"',
        }
        for key, pattern in patterns.items():
            found = re.findall(pattern, html, flags=re.I | re.S)
            entry[key] = found[:80]

        # Look for items like items:[{name:"Agendamentos"...
        blob = re.search(r"sheetsModel[^;]{0,5000}", html)
        if blob:
            entry["sheetsModel_snip"] = blob.group(0)[:500]
        # Search for known table names presence
        manifest_hits = []
        for name in (
            "Agendamentos",
            "Descarga",
            "Entradas",
            "Entrada de lotes",
            "Coleta Saída",
            "Base de Lotes",
            "Motoristas",
            "Carretas",
            "Fila",
            "Clientes",
            "Faturamentos",
            "Romaneio",
            "Imagens",
            "Avarias",
            "Produtos",
            "Users",
            "XML Notas Fiscais",
            "Movimentações",
            "Inventários",
            "Janelas",
            "Programações",
            "Contratos",
            "Cheques",
            "Tomadores",
        ):
            if name in html:
                manifest_hits.append(name)
        entry["name_hits_in_html"] = manifest_hits
        out[label] = entry
        print(label, entry["title"], "hits", manifest_hits[:15], "tabs", entry.get("tabName", [])[:10])

    Path("scripts/manual/probe_tabs_detail.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
