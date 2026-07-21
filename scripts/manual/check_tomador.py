import sqlite3

conn = sqlite3.connect("database/nfse_enterprise.db")
conn.row_factory = sqlite3.Row
rows = conn.execute(
    """
    SELECT COUNT(*) AS cnt FROM service_invoices
    WHERE (center IS NOT NULL AND center != '')
      AND (customer_name IS NULL OR customer_name = '')
    """
).fetchone()
print("Has center but no customer_name:", rows["cnt"])
sample = conn.execute(
    """
    SELECT customer_invoice, center, customer_name, service_value
    FROM service_invoices
    WHERE (center IS NOT NULL AND center != '')
      AND (customer_name IS NULL OR customer_name = '')
    LIMIT 5
    """
).fetchall()
print("Samples:", [dict(row) for row in sample])
recips = conn.execute(
    "SELECT code, name FROM service_recipients WHERE code = ?",
    ("9840",),
).fetchall()
print("Recipient 9840:", [dict(row) for row in recips])
conn.close()
