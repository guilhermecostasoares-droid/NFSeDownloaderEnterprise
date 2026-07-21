import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from app.database.database import Database
from app.database.migrations import Migrations

db = Database()
Migrations.sync_issue_status_from_nfse(db)
cur = db.connection.cursor()
for status in ("Emitida", "Emissão Pendente", "Sem custo SAP"):
    cur.execute(
        "SELECT COUNT(*) FROM service_invoices WHERE issue_status = ?",
        (status,),
    )
    print(f"{status}: {cur.fetchone()[0]}")
cur.execute(
    """
    SELECT COUNT(*) FROM service_invoices
    WHERE issue_status NOT IN ('Emitida', 'Emissão Pendente', 'Sem custo SAP')
    """
)
print(f"outros: {cur.fetchone()[0]}")
db.close()
