import os
import sys
from collections import Counter
from datetime import date

sys.path.insert(0, os.path.abspath("."))

from app.config.config_manager import ConfigManager
from app.controllers.terminal_controller import TerminalController
from app.core.service_container import ServiceContainer

container = ServiceContainer()
container._config = ConfigManager()
ctrl = TerminalController(container)

today = date.today()
print("Today:", today)

for table, field in [("Agendamentos", "Data/Hora"), ("Descarga", "CampoLivre2")]:
    rows = ctrl.fetch_rows(table, limit=10)
    print(f"\n=== {table} sample {field} ===")
    for row in rows[:5]:
        print(" ", field, "=", row.get(field))
        print("  Transporte =", row.get("Transporte"))

rows = ctrl.fetch_rows("Agendamentos", limit=500)
dates = Counter()
for row in rows:
    val = row.get("Data/Hora") or row.get("Data Agendamento")
    if val:
        dates[str(val)[:10]] += 1
print("\nAgendamentos Data/Hora date prefixes:", dates.most_common(10))

rows_d = ctrl.fetch_rows("Descarga", limit=500)
dates_d = Counter()
for row in rows_d:
    val = row.get("CampoLivre2") or row.get("Data/Hora")
    if val:
        dates_d[str(val)[:10]] += 1
print("Descarga CampoLivre2 date prefixes:", dates_d.most_common(10))

from app.services.appsheet.schedule_service import ScheduleService, SCHEDULE_SOURCES

svc = ScheduleService(ctrl._build_client())
for source in SCHEDULE_SOURCES:
    for test_day in [today, date(2026, 6, 7), date(2026, 6, 30)]:
        events = svc.fetch_day_events(source, test_day)
        print(f"{source.title} {test_day}: {len(events)} events")
