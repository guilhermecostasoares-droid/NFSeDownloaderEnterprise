import unittest
from datetime import date, datetime

from app.services.appsheet.window_schedule_service import WindowScheduleService


class WindowScheduleServiceTest(unittest.TestCase):
    def test_generates_default_discharge_windows_for_future_day(self):
        service = WindowScheduleService(
            lambda _table: [],
            now_provider=lambda: datetime(2026, 7, 17, 6, 0),
        )

        slots = service.available_slots("Descarga", date(2026, 7, 18))

        self.assertEqual(len(slots), 11)
        self.assertEqual(slots[0].label, "07:00 - Descarga (Disponivel)")
        self.assertEqual(slots[-1].label, "17:00 - Descarga (Disponivel)")

    def test_occupied_discharge_window_is_not_available(self):
        rows = [
            {
                "TransporteId": "D1",
                "TipoOperacao": "Descarga",
                "JanelaId": "Descarga:2026-07-18:08:00",
                "InicioPrevisto": "18/07/2026 08:00:00",
            }
        ]
        service = WindowScheduleService(
            lambda table: rows if table == "Agendamentos" else [],
            now_provider=lambda: datetime(2026, 7, 17, 6, 0),
        )

        discharge_hours = [
            slot.hour for slot in service.available_slots("Descarga", date(2026, 7, 18))
        ]
        loading_hours = [
            slot.hour
            for slot in service.available_slots("Carregamento", date(2026, 7, 18))
        ]

        self.assertNotIn(8, discharge_hours)
        self.assertIn(8, loading_hours)

    def test_past_windows_are_not_available(self):
        service = WindowScheduleService(
            lambda _table: [],
            now_provider=lambda: datetime(2026, 7, 18, 10, 30),
        )

        hours = [slot.hour for slot in service.available_slots("Descarga", date(2026, 7, 18))]

        self.assertEqual(hours, [11, 12, 13, 14, 15, 16, 17])

    def test_cancelled_or_changed_schedule_releases_previous_window(self):
        rows = [
            {
                "TransporteId": "D1",
                "TipoOperacao": "Descarga",
                "InicioPrevisto": "",
                "DataAgendada": "",
            }
        ]
        service = WindowScheduleService(
            lambda table: rows if table == "Agendamentos" else [],
            now_provider=lambda: datetime(2026, 7, 17, 6, 0),
        )

        hours = [slot.hour for slot in service.available_slots("Descarga", date(2026, 7, 18))]

        self.assertIn(8, hours)

    def test_blocked_window_is_not_available(self):
        rows = [
            {
                "JanelaId": "Descarga:2026-07-18:09:00",
                "TipoOperacao": "Descarga",
                "DataHora": "18/07/2026 09:00:00",
                "Status": "Bloqueada",
                "Bloqueada": "Sim",
                "MotivoBloqueio": "Manutencao",
            }
        ]
        service = WindowScheduleService(
            lambda table: rows if table == "Janelas" else [],
            now_provider=lambda: datetime(2026, 7, 17, 6, 0),
        )

        hours = [slot.hour for slot in service.available_slots("Descarga", date(2026, 7, 18))]
        all_slots = service.window_slots("Descarga", date(2026, 7, 18))

        self.assertNotIn(9, hours)
        self.assertEqual(all_slots[0].status, "Bloqueada")

    def test_expired_window_is_lost(self):
        rows = [
            {
                "JanelaId": "Descarga:2026-07-18:09:00",
                "TipoOperacao": "Descarga",
                "DataHora": "18/07/2026 09:00:00",
                "Status": "Disponivel",
                "Bloqueada": "Nao",
            }
        ]
        service = WindowScheduleService(
            lambda table: rows if table == "Janelas" else [],
            now_provider=lambda: datetime(2026, 7, 18, 10, 0),
        )

        slots = service.window_slots("Descarga", date(2026, 7, 18))

        self.assertEqual(slots[0].status, "Perdida")


if __name__ == "__main__":
    unittest.main()
