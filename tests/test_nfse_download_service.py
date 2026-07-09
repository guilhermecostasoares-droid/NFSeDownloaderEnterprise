import tempfile
import unittest
from datetime import date
from pathlib import Path

from app.automation.nfse.download_service import NFSeDownloadService
from app.models import InvoiceRequest


def _playwright_ready():
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            browser.close()
        return True
    except Exception:
        return False


@unittest.skipUnless(_playwright_ready(), "Playwright Chromium não instalado")
class NFSeDownloadServiceIntegrationTest(unittest.TestCase):
    def test_downloads_xml_and_pdf_from_matching_invoice(self):
        from app.automation.browser.browser_service import BrowserService
        from app.automation.browser.browser_session import BrowserSession
        from playwright.sync_api import sync_playwright

        fixture = Path(__file__).parent / "fixtures" / "portal_emitidas.html"
        with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            session = BrowserSession(browser, folder)
            session.create()
            service = NFSeDownloadService(BrowserService(session), timeout=10000)
            service.NOTES_URL = fixture.resolve().as_uri()

            results = service.download_interval(
                [
                    InvoiceRequest("000123", 2, date(2026, 6, 15)),
                    InvoiceRequest("000999", 3, date(2026, 6, 15)),
                ],
                date(2026, 6, 15),
                date(2026, 6, 15),
                Path(folder) / "xml",
                Path(folder) / "pdf",
            )
            result = results[0]

            self.assertEqual(result["status"], "Concluído")
            self.assertTrue(Path(result["xml_path"]).exists())
            self.assertTrue(Path(result["pdf_path"]).exists())
            self.assertEqual(results[1]["status"], "Pendente")
            self.assertEqual(session.page.locator("#person").input_value(), "")
            session.close()
            browser.close()

    def test_collects_access_key_without_clicking_download_menu(self):
        from app.automation.browser.browser_service import BrowserService
        from app.automation.browser.browser_session import BrowserSession
        from playwright.sync_api import sync_playwright

        fixture = Path(__file__).parent / "fixtures" / "portal_emitidas.html"
        with tempfile.TemporaryDirectory() as folder, sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            session = BrowserSession(browser, folder)
            session.create()
            service = NFSeDownloadService(BrowserService(session), timeout=10000)
            service.NOTES_URL = fixture.resolve().as_uri()
            invoice = InvoiceRequest("000123", 2, date(2026, 6, 15))

            keys = service.collect_interval_keys(
                [invoice], date(2026, 6, 15), date(2026, 6, 15)
            )

            self.assertEqual(
                keys["000123"],
                "31362071225284506000443260000000012326060003348089",
            )
            self.assertEqual(
                session.page.locator(".menu-content").get_attribute("style"),
                "display:none",
            )
            session.close()
            browser.close()


class NFSeDownloadServiceTest(unittest.TestCase):
    def test_extracts_short_number_from_real_access_key(self):
        access_key = "31362071225284506000443260000003908926060003348089"
        self.assertTrue(NFSeDownloadService._key_matches_number(access_key, "000039089"))
        self.assertFalse(NFSeDownloadService._key_matches_number(access_key, "000039088"))

    def test_extracts_unique_keys_directly_from_portal_html(self):
        key = "31362071225284506000443260000003908926060003348089"
        html = (
            f'<a href="/EmissorNacional/Notas/Download/NFSe/{key}">XML</a>'
            f'<a href="/EmissorNacional/Notas/Download/NFSe/{key}">XML</a>'
        )
        self.assertEqual(NFSeDownloadService._access_keys_from_html(html), [key])


if __name__ == "__main__":
    unittest.main()
