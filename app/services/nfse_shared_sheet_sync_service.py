from __future__ import annotations

from typing import Any

from app.models import ServiceInvoiceRecord

NFSE_SHARED_TABLE = "NFS-e"


class NfseSharedSheetSyncService:
    """Compatibilidade para a antiga sincronizacao com Sheets.

    A base oficial agora e somente o SQLite local. Este servico permanece para
    que telas e chamadas antigas retornem de forma previsivel sem abrir rede.
    """

    def __init__(self, config: dict[str, Any], db):
        self.config = config
        self.db = db

    def is_configured(self) -> bool:
        return False

    def pull_remote_changes(self, *, max_age_seconds: int | None = None) -> dict[str, int]:
        del max_age_seconds
        return {"remote_rows": 0, "imported": 0, "skipped_pending": 0}

    def enqueue_record(self, record: ServiceInvoiceRecord | None) -> None:
        del record

    def enqueue_key(self, sync_key: str, operation: str = "upsert") -> None:
        del sync_key, operation

    def enqueue_records_by_ids(self, record_ids: list[int]) -> int:
        del record_ids
        return 0

    def enqueue_all(self) -> int:
        return 0

    def flush_pending(self, *, limit: int = 250) -> dict[str, int | str]:
        del limit
        return {"pushed": 0, "failed": 0, "pending": 0, "status": "disabled"}

    def pending_count(self) -> int:
        return 0

    @staticmethod
    def sync_key(customer_invoice: str, transport_code: str = "") -> str:
        invoice = "".join(char for char in str(customer_invoice or "") if char.isdigit())
        transport = "".join(char for char in str(transport_code or "") if char.isdigit())
        return f"{invoice}|{transport}"
