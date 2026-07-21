from datetime import date

from app.config.config_manager import ConfigManager
from app.services.appsheet.appsheet_client import AppSheetClient

cfg = ConfigManager().get("appsheet", {})
client = AppSheetClient(cfg["app_id"], cfg["application_access_key"], locale="pt-BR")

selectors = [
    "Filter(Agendamentos, DATE([Data Agendamento]) = DATE(2026, 7, 10))",
    'Filter(Agendamentos, AND([Data Agendamento] >= "10/07/2026 00:00:00", '
    '[Data Agendamento] <= "10/07/2026 23:59:59"))',
    'Filter(Agendamentos, CONTAINS([Data Agendamento], "10/07/2026"))',
    'Filter(Agendamentos, CONTAINS([Data Agendamento], "07/06/2026"))',
    'Filter(Agendamentos, CONTAINS([Data Agendamento], "06/30/2026"))',
    'Filter(Descarga, CONTAINS([Data/Hora], "06/30/2026"))',
]

for selector in selectors:
    table = "Descarga" if selector.startswith("Filter(Descarga") else "Agendamentos"
    try:
        rows = client.find(table, selector=selector)
        print(table, selector[:70], "->", len(rows))
    except Exception as exc:
        print(table, selector[:70], "ERR", str(exc)[:120])
