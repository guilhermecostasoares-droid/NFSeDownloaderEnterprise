from app.automation.browser.playwright_manager import PlaywrightManager
from app.automation.browser.browser_session import BrowserSession
from app.automation.browser.browser_service import BrowserService
from app.automation.nfse.login_service import LoginService


manager = PlaywrightManager()

manager.start()

session = BrowserSession(
    manager.get_browser()
)

session.create()

browser = BrowserService(session)

login = LoginService(browser)

login.open()

input("ENTER para fechar...")

browser.close()

manager.stop()