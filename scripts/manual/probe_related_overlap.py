"""Find a Descarga whose related lotes exist in local cache."""

from __future__ import annotations

from collections import Counter

from app.core.service_container import ServiceContainer


def main() -> None:
    c = ServiceContainer()
    svc = c.terminal_controller.service
    lotes = svc.cache.list_rows("Entrada de lotes", limit=None)
    te_ids = {
        str(row.get("TransporteEntrada") or "").strip().lower()
        for row in lotes
        if row.get("TransporteEntrada")
    }
    print("unique TransporteEntrada", len(te_ids))

    descargas = svc.cache.list_rows("Descarga", limit=None)
    hits = []
    for row in descargas:
        iid = str(row.get("_Id") or "").strip().lower()
        if iid and iid in te_ids:
            hits.append(row)
    print("Descargas with lotes in cache via TransporteEntrada", len(hits))
    if hits:
        row = hits[0]
        iid = str(row.get("_Id"))
        matched = [
            L
            for L in lotes
            if str(L.get("TransporteEntrada") or "").strip().lower() == iid.lower()
        ]
        print(
            "example",
            iid,
            "Transporte",
            row.get("Transporte"),
            "lotes",
            len(matched),
            "Related Lotes",
            str(row.get("Related Lotes") or "")[:100],
        )
        print("lote sample", matched[0].get("Lotes"), matched[0].get("Chave"))

    # Also: match Related Lotes keys against Chave/Lotes in cache
    chave_index = {}
    for L in lotes:
        for field in ("Chave", "Lotes"):
            val = str(L.get(field) or "").strip().lower()
            if val:
                chave_index[val] = L
    key_hits = 0
    for row in descargas:
        related = [
            p.strip().strip('"').lower()
            for p in str(row.get("Related Lotes") or "").replace(";", ",").split(",")
            if p.strip()
        ]
        if related and any(k in chave_index for k in related):
            key_hits += 1
    print("Descargas with Related Lotes keys present in cache", key_hits)

    # Entradas
    ents = svc.cache.list_rows("Entradas", limit=None)
    te_ent = {
        str(row.get("Transporte de Entrada") or "").strip().lower()
        for row in ents
        if row.get("Transporte de Entrada")
    }
    ent_hits = sum(
        1
        for row in descargas
        if str(row.get("_Id") or "").strip().lower() in te_ent
    )
    print("Descargas with Entradas in cache via Transporte de Entrada", ent_hits)


if __name__ == "__main__":
    main()
