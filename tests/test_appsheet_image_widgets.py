import unittest

from app.ui.pages.appsheet_image_widgets import _drive_file_id


class AppSheetImageWidgetTests(unittest.TestCase):
    def test_extracts_drive_id_from_query_url(self):
        self.assertEqual(
            _drive_file_id("https://drive.google.com/uc?export=view&id=FILE123"),
            "FILE123",
        )

    def test_extracts_drive_id_from_file_url(self):
        self.assertEqual(
            _drive_file_id("https://drive.google.com/file/d/FILE456/view"),
            "FILE456",
        )

    def test_ignores_non_drive_url(self):
        self.assertEqual(_drive_file_id("https://example.com/image.jpg"), "")


if __name__ == "__main__":
    unittest.main()
