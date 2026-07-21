from __future__ import annotations

import json
import re
from pathlib import Path

FILES = {
    "1CXwWUB--Tw9hma6fJVKEVHYLdtwklBM2nboes77Yth8": "scripts/manual/_html_movimentacoes.html",
    "1Hh2akXb9RRm3pDhSkPbr30K7CLdCMsBYX3BTbNPcLqM": "scripts/manual/_html_base.html",
    "1xcRbRIcufUbTy1Znj6mfvT8fPliKgUtxiFXZPDcRlxE": "scripts/manual/_html_estoque.html",
}

ALIASES = {
    "Janelas de Carregamento": "Janelas de carregamento",
    "Usuários": "Users",
}

out = {}
for sid, path in FILES.items():
    html = Path(path).read_text(encoding="utf-8", errors="replace")
    for name, gid in re.findall(
        r'items\.push\(\{name:\s*"([^"]+)"[\s\S]*?gid:\s*"([^"]+)"', html
    ):
        table = ALIASES.get(name, name)
        out[table] = {"spreadsheet_id": sid, "sheet_name": name, "gid": gid}

Path("scripts/manual/exact_tabs.json").write_text(
    json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8"
)
print(len(out))
for k, v in sorted(out.items()):
    print(f"{k} -> {v['sheet_name']} gid={v['gid']} wb={v['spreadsheet_id'][:8]}")
