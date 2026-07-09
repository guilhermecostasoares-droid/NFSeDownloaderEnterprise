import re
import time

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from app.automation.sap.upload_helpers import digits
from app.automation.sap.upload_models import SapUploadError, SapUploadItem


class SapUploadSharedMixin:
    """Parte da automação SAP — ver SapUploadService."""

    @staticmethod
    def _box_inside(box, container):
        center_x = box['x'] + box['width'] / 2
        center_y = box['y'] + box['height'] / 2
        return container['x'] <= center_x <= container['x'] + container['width'] and container['y'] <= center_y <= container['y'] + container['height']

    def _visible_text_inputs(self):
        result = []
        inputs = self.page.locator('input')
        count = min(inputs.count(), 100)
        for index in range(count):
            locator = inputs.nth(index)
            try:
                input_type = (locator.get_attribute('type') or 'text').lower()
                if input_type in {'hidden', 'checkbox', 'radio', 'file', 'button', 'submit'}:
                    continue
                if locator.is_visible():
                    result.append(locator)
            except Exception:
                continue
        return result

    def _click_text_button(self, text: str):
        selectors = [f'text="{text}"', f'button:has-text("{text}")', f'[role="button"]:has-text("{text}")', f'.sapUiBtn:has-text("{text}")']
        for selector in selectors:
            locators = self.page.locator(selector)
            try:
                count = min(locators.count(), 20)
            except Exception:
                continue
            for index in range(count):
                locator = locators.nth(index)
                try:
                    if locator.is_visible():
                        locator.click(timeout=2000)
                        return True
                except Exception:
                    continue
        return False

    def _click_first_available_button(self, labels):
        return any(self._click_text_button(label) for label in labels)

    def _raise_if_cancelled(self):
        if self.cancel_event is not None and self.cancel_event.is_set():
            raise SapUploadError('Operação cancelada pelo usuário.')

    @staticmethod
    def _digits(value):
        return re.sub('\\D', '', str(value or ''))
