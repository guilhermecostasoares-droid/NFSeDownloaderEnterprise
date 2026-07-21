"""Probe Related / REF_ROWS matching for Descarga and peers."""

from __future__ import annotations

from app.core.service_container import ServiceContainer


def main() -> None:
    c = ServiceContainer()
    svc = c.terminal_controller.service

    desc = None
    for row in svc.fetch_rows("Descarga", limit=50) or []:
        if row.get("Related Lotes"):
            desc = row
            break
    if not desc:
        print("No Descarga with Related Lotes")
        return

    iid = str(desc.get("_Id") or "")
    tid = str(desc.get("Transporte") or "")
    print("Descarga _Id=", iid, "Transporte=", tid)
    print("Related Lotes=", str(desc.get("Related Lotes"))[:180])
    print("Related Entradas=", str(desc.get("Related Entradas"))[:180])

    lotes = svc.fetch_rows("Entrada de lotes", limit=None) or []
    m_id = [
        row
        for row in lotes
        if str(row.get("TransporteEntrada") or "").strip().lower() == iid.lower()
    ]
    m_tid = [row for row in lotes if str(row.get("Transporte") or "").strip() == tid]
    print("lotes TransporteEntrada==_Id", len(m_id))
    print("lotes Transporte==Transporte", len(m_tid))
    if m_id:
        sample = m_id[0]
        print(
            " sample lote",
            sample.get("Lotes"),
            "TransporteEntrada",
            sample.get("TransporteEntrada"),
            "Transporte",
            sample.get("Transporte"),
        )

    ents = svc.fetch_rows("Entradas", limit=None) or []
    print("Entradas keys with transporte:")
    if ents:
        for key in sorted(ents[0].keys()):
            if "transp" in key.lower():
                print(" ", key, "=", ents[0].get(key))
    m_e = [
        row
        for row in ents
        if str(row.get("Transporte de Entrada") or "").strip().lower() == iid.lower()
    ]
    print("entradas Transporte de Entrada==_Id", len(m_e))
    if m_e:
        print(" sample NF", m_e[0].get("NF"), m_e[0].get("Row Id"))

    # Related keys direct match
    related_lote_keys = {
        part.strip().strip('"').lower()
        for part in str(desc.get("Related Lotes") or "").replace(";", ",").split(",")
        if part.strip()
    }
    m_keys = [
        row
        for row in lotes
        if str(row.get("Lotes") or row.get("Chave") or row.get("_Id") or "")
        .strip()
        .lower()
        in related_lote_keys
    ]
    print("lotes by Related Lotes keys", len(m_keys))


if __name__ == "__main__":
    main()
