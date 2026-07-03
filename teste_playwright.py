from app.automation.browser.playwright_manager import PlaywrightManager
from app.automation.browser.browser_session import BrowserSession
from app.automation.browser.browser_service import BrowserService


manager = PlaywrightManager()

manager.start()

session = BrowserSession(
    manager.get_browser()
)

session.create()

browser = BrowserService(session)

browser.goto("https://www.google.com")

print("Título:")

print(browser.session.page.title())

input("\nENTER para fechar...")

browser.close()

manager.stop()