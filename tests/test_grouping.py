import unittest
from datetime import datetime

from app.services.appsheet.grouping import (
    build_groups,
    group_bucket,
    pick_default_date_column,
    sort_rows,
)


class GroupingTests(unittest.TestCase):
    def test_group_bucket_day_month_year(self):
        label, key = group_bucket("10/07/2026 14:30:00", "day")
        self.assertEqual(label, "10/07/2026")
        self.assertEqual(key, (2026, 7, 10))

        label, key = group_bucket("10/07/2026", "month")
        self.assertEqual(label, "julho de 2026")
        self.assertEqual(key, (2026, 7))

        label, key = group_bucket("10/07/2026", "year")
        self.assertEqual(label, "2026")
        self.assertEqual(key, (2026,))

    def test_build_groups_orders_newest_first(self):
        rows = [
            {"Data": "01/06/2026", "Nome": "A"},
            {"Data": "10/07/2026", "Nome": "B"},
            {"Data": "05/07/2026", "Nome": "C"},
        ]
        groups = build_groups(rows, "Data", "day")
        labels = [label for label, _ in groups]
        self.assertEqual(labels[0], "10/07/2026")
        self.assertEqual(labels[-1], "01/06/2026")

    def test_sort_rows_by_date_desc(self):
        rows = [
            {"CampoLivre2": "01/06/2026 08:00:00"},
            {"CampoLivre2": "10/07/2026 08:00:00"},
            {"CampoLivre2": "05/07/2026 08:00:00"},
        ]
        sorted_rows = sort_rows(rows, "CampoLivre2", ascending=False)
        self.assertEqual(sorted_rows[0]["CampoLivre2"], "10/07/2026 08:00:00")
        self.assertEqual(sorted_rows[-1]["CampoLivre2"], "01/06/2026 08:00:00")

    def test_pick_default_date_column(self):
        self.assertEqual(
            pick_default_date_column(["Transporte", "CampoLivre2", "Status"]),
            "CampoLivre2",
        )


if __name__ == "__main__":
    unittest.main()
