from app.core.service_container import ServiceContainer


def main():
    container = ServiceContainer()
    service = container.nfse_shared_sync_service
    remote = {
        str(row.get("SyncKey") or "").strip()
        for row in service._client().find("NFS-e")
        if str(row.get("SyncKey") or "").strip()
    }
    rows = container.database.query(
        """
        SELECT customer_invoice, COALESCE(transport_code, '') AS transport_code
        FROM service_invoices
        """
    )
    missing = 0
    blank_keys = 0
    missing_examples = []
    for row in rows:
        key = service.sync_key(row["customer_invoice"], row["transport_code"])
        if key == "|":
            blank_keys += 1
            continue
        if key not in remote:
            service.enqueue_key(key)
            missing += 1
            if len(missing_examples) < 10:
                missing_examples.append(
                    {
                        "customer_invoice": row["customer_invoice"],
                        "transport_code": row["transport_code"],
                        "sync_key": key,
                    }
                )
    print(
        {
            "remote": len(remote),
            "local": len(rows),
            "blank_keys": blank_keys,
            "missing_queued": missing,
            "pending": service.pending_count(),
            "missing_examples": missing_examples,
        }
    )


if __name__ == "__main__":
    main()
