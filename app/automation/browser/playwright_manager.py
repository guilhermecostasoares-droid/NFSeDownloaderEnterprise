from playwright.sync_api import (
    Browser,
    Playwright,
    sync_playwright,
)


class PlaywrightManager:

    def __init__(self):

        self.playwright: Playwright | None = None

        self.browser: Browser | None = None

    # =====================================================

    def start(
        self,
        headless=False,
    ):

        if self.playwright:

            return

        self.playwright = sync_playwright().start()

        self.browser = self.playwright.chromium.launch(

            headless=headless,

            args=[

                "--start-maximized",

            ],

        )

    # =====================================================

    def get_browser(self):

        return self.browser

    # =====================================================

    def stop(self):

        if self.browser:

            self.browser.close()

            self.browser = None

        if self.playwright:

            self.playwright.stop()

            self.playwright = None