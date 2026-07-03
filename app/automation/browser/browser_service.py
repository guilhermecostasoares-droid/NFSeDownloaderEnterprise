from pathlib import Path
from typing import Optional

from playwright.sync_api import Download

from app.automation.browser.browser_session import BrowserSession


class BrowserService:
    """
    Camada de abstração do Playwright.

    Nenhum outro módulo da aplicação deve acessar
    page.click(), page.fill(), locator() etc.
    """

    def __init__(self, session: BrowserSession):

        self.session = session

    # =====================================================
    # Navegação
    # =====================================================

    def goto(self, url: str):

        self.session.page.goto(url)

    def reload(self):

        self.session.page.reload()

    def back(self):

        self.session.page.go_back()

    def forward(self):

        self.session.page.go_forward()

    # =====================================================
    # Espera
    # =====================================================

    def wait(self, selector: str, timeout: int = 30000):

        self.session.page.wait_for_selector(
            selector,
            timeout=timeout,
        )

    # =====================================================
    # Clique
    # =====================================================

    def click(self, selector: str):

        self.wait(selector)

        self.session.page.locator(selector).click()

    # =====================================================
    # Digitação
    # =====================================================

    def fill(self, selector: str, value):

        self.wait(selector)

        self.session.page.locator(selector).fill(
            str(value)
        )

    # =====================================================
    # Combobox
    # =====================================================

    def select(self, selector: str, value):

        self.wait(selector)

        self.session.page.locator(selector).select_option(
            str(value)
        )

    # =====================================================
    # Checkbox
    # =====================================================

    def check(self, selector: str):

        self.wait(selector)

        self.session.page.locator(selector).check()

    def uncheck(self, selector: str):

        self.wait(selector)

        self.session.page.locator(selector).uncheck()

    # =====================================================
    # Texto
    # =====================================================

    def text(self, selector: str) -> str:

        self.wait(selector)

        texto = self.session.page.locator(selector).text_content()

        return "" if texto is None else texto.strip()

    # =====================================================
    # Valor
    # =====================================================

    def value(self, selector: str) -> str:

        self.wait(selector)

        return self.session.page.locator(selector).input_value()

    # =====================================================
    # Existe?
    # =====================================================

    def exists(self, selector: str) -> bool:

        return self.session.page.locator(selector).count() > 0

    # =====================================================
    # Visível?
    # =====================================================

    def visible(self, selector: str) -> bool:

        locator = self.session.page.locator(selector)

        return locator.count() > 0 and locator.is_visible()

    # =====================================================
    # Screenshot
    # =====================================================

    def screenshot(self, file_name: str):

        path = Path("reports") / file_name

        path.parent.mkdir(exist_ok=True)

        self.session.page.screenshot(path=str(path))

    # =====================================================
    # Download
    # =====================================================

    def save_download(
        self,
        download: Download,
        file_name: Optional[str] = None,
    ) -> str:

        if file_name is None:

            file_name = download.suggested_filename

        destino = self.session.download_folder / file_name

        download.save_as(str(destino))

        return str(destino)

    # =====================================================
    # JavaScript
    # =====================================================

    def execute(self, script: str):

        return self.session.page.evaluate(script)

    # =====================================================
    # Fechar
    # =====================================================

    def close(self):

        self.session.close()