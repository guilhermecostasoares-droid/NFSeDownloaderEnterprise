import unittest
from datetime import date

from app.automation.sap.upload_helpers import digits, format_sap_date
from app.automation.sap.upload_models import SapUploadItem
from app.automation.sap.upload_service import SapUploadService


class UploadHelpersTest(unittest.TestCase):
    def test_format_sap_date(self):
        self.assertEqual(format_sap_date(date(2026, 6, 15)), "15 de jun de 2026")

    def test_digits_strips_non_numeric(self):
        self.assertEqual(digits("NF-123/456"), "123456")

    def test_service_exposes_public_api(self):
        self.assertTrue(hasattr(SapUploadService, "upload"))
        self.assertTrue(hasattr(SapUploadService, "check_upload_status"))
        item = SapUploadItem("1", "2051949", date(2026, 6, 1), "a.xml", "b.pdf")
        self.assertEqual(item.customer_invoice, "2051949")
