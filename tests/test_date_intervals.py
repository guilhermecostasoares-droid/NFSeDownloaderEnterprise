import unittest
from datetime import date

from app.automation.nfse.invoice_utils import build_date_intervals
from app.models import InvoiceRequest


class DateIntervalsTest(unittest.TestCase):
    def test_groups_inclusive_windows_of_at_most_thirty_days(self):
        invoices = [
            InvoiceRequest("1", 2, date(2026, 1, 1)),
            InvoiceRequest("2", 3, date(2026, 1, 30)),
            InvoiceRequest("3", 4, date(2026, 1, 31)),
            InvoiceRequest("4", 5, date(2026, 4, 10)),
        ]

        intervals = build_date_intervals(invoices)

        self.assertEqual(len(intervals), 3)
        self.assertEqual([item.number for item in intervals[0][2]], ["1", "2"])
        self.assertLessEqual((intervals[0][1] - intervals[0][0]).days, 29)
        self.assertEqual(intervals[1][2][0].number, "3")
        self.assertEqual(intervals[2][2][0].number, "4")


if __name__ == "__main__":
    unittest.main()
