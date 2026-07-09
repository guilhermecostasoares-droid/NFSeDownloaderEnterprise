from pathlib import Path

from playwright.sync_api import (
    Browser,
    BrowserContext,
    Page,
)


class BrowserSession:
    """
    Representa uma sessão completa do navegador.

    Guarda:

    • Browser
    • Context
    • Página atual
    • Downloads
    • StorageState
    """

    def __init__(
        self,
        browser: Browser,
        download_folder="downloads",
    ):

        self.browser = browser

        self.context: BrowserContext | None = None

        self.page: Page | None = None

        self.download_folder = Path(download_folder)

        self.download_folder.mkdir(parents=True, exist_ok=True)

    # =====================================================

    def create(self):

        self.context = self.browser.new_context(

            viewport=None,

            accept_downloads=True,

        )

        self.page = self.context.new_page()

    # =====================================================

    def goto(
        self,
        url: str,
    ):

        self.page.goto(url)

    # =====================================================

    def reload(self):

        self.page.reload()

    # =====================================================

    def back(self):

        self.page.go_back()

    # =====================================================

    def forward(self):

        self.page.go_forward()

    # =====================================================

    def close(self):

        if self.context:

            self.context.close()

            self.context = None

            self.page = None

    # =====================================================

    def save_storage(
        self,
        path="storage.json",
    ):

        self.context.storage_state(

            path=path

        )

    # =====================================================

    def load_storage(
        self,
        path="storage.json",
    ):

        if not Path(path).exists():

            return False

        self.close()

        self.context = self.browser.new_context(

            storage_state=path,

            viewport=None,

            accept_downloads=True,

        )

        self.page = self.context.new_page()

        return True
