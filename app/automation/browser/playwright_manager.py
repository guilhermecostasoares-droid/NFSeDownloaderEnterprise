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
        channel="msedge",
    ):

        if self.playwright:

            return

        self.playwright = sync_playwright().start()

        options = {
            "headless": headless,
            "args": ["--start-maximized"],
        }

        try:
            self.browser = self.playwright.chromium.launch(
                channel=channel,
                **options,
            )
            self.channel_used = channel
        except Exception:
            # Fallback para instalações sem Edge. Usuário/senha e GOV.BR
            # continuam funcionando no Chromium fornecido pelo Playwright.
            self.browser = self.playwright.chromium.launch(**options)
            self.channel_used = "chromium"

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
