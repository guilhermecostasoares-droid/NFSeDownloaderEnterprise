"""Probe why Related Lotes keys don't match local cache."""

from __future__ import annotations

from app.core.service_container import ServiceContainer


def main() -> None:
    c = ServiceContainer()
    ctrl = c.terminal_controller
    svc = ctrl.service

    for table in ("Descarga", "Entrada de lotes", "Entradas", "Romaneio", "CheckList descarga"):
        meta = ctrl.cache_meta(table)
        print(table, meta)

    desc = None
    for row in svc.fetch_rows("Descarga", limit=50) or []:
        if row.get("Related Lotes"):
            desc = row
            break
    assert desc is not None
    iid = str(desc.get("_Id"))
    related = [
        p.strip().strip('"')
        for p in str(desc.get("Related Lotes") or "").replace(";", ",").split(",")
        if p.strip()
    ]
    print("sample related keys", related[:3])

    # Load without limit from cache directly
    raw = svc.cache.list_rows("Entrada de lotes", limit=None) if svc.cache else []
    print("cache Entrada de lotes count", len(raw))
    needle = iid.lower()
    hits = []
    for row in raw:
        blob = " ".join(str(v) for v in row.values() if v not in (None, ""))
        if needle in blob.lower():
            hits.append(row)
    print("rows containing _Id in any field", len(hits))
    if hits:
        r = hits[0]
        print("hit keys sample", {k: r.get(k) for k in list(r.keys())[:20]})
        for k, v in r.items():
            if needle in str(v).lower():
                print("  field", k, "=", v)

    # Exact related key search
    related_l = {k.lower() for k in related}
    key_hits = []
    for row in raw:
        for field in ("Lotes", "Chave", "_Id", "Row Id", "Key"):
            val = str(row.get(field) or "").strip().lower()
            if val in related_l:
                key_hits.append((field, row.get(field)))
                break
    print("exact related key hits", len(key_hits), key_hits[:5])

    # TransporteEntrada values sample
    te_vals = {}
    for row in raw[:200]:
        te = str(row.get("TransporteEntrada") or "").strip()
        if te:
            te_vals[te] = te_vals.get(te, 0) + 1
    print("TransporteEntrada sample", list(te_vals.items())[:10])
    print("iid in TransporteEntrada values?", iid in te_vals)


if __name__ == "__main__":
    main()
