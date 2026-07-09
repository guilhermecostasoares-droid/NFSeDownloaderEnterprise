from app.automation.browser.browser_service import BrowserService
from app.services.logger_service import LoggerService
from app.services.selector_service import SelectorService


class LoginService:
    """
    Responsável pelo login no portal NFSe.
    """

    def __init__(
        self,
        browser: BrowserService,
        logger: LoggerService | None = None,
        selector: SelectorService | None = None,
    ):
        self.browser = browser
        self.logger = logger or LoggerService()
        self.selector = selector or SelectorService()

    # =====================================================

    def open(self):

        url = self.selector.get(
            "portal",
            "url",
        )

        self.logger.info(
            f"Abrindo portal: {url}"
        )

        self.browser.goto(url)

    # =====================================================

    def login(
        self,
        username,
        password,
    ):

        self.open()

        self.logger.info("Preenchendo usuário")

        self.browser.fill(

            self.selector.get(
                "login",
                "username",
            ),

            username,

        )

        self.logger.info("Preenchendo senha")

        self.browser.fill(

            self.selector.get(
                "login",
                "password",
            ),

            password,

        )

        self.logger.info("Clicando em Entrar")

        self.browser.click(

            self.selector.get(
                "login",
                "button",
            )

        )

        self.logger.success("Login realizado")
