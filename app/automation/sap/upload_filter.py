import re
import time

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from app.automation.sap.upload_models import SapUploadError
from app.automation.sap.upload_shared import SapUploadSharedMixin


class SapUploadFilterMixin:
    """Parte da automação SAP — ver SapUploadService."""

    def _dismiss_wrong_filter_dialog(self):
        try:
            text = self.page.locator('body').inner_text(timeout=500)
        except PlaywrightTimeoutError:
            return
        if 'Filtro CTe e NFSe' not in text or 'Data da Nota fiscal' in text:
            return
        for label in ('Cancelar', 'Fechar'):
            if self._click_text_button(label):
                self.page.wait_for_timeout(300)
                return
        try:
            self.page.keyboard.press('Escape')
            self.page.wait_for_timeout(300)
        except Exception:
            pass

    def _open_filter_dialog(self):
        if self._filter_dialog_visible():
            return True
        self._dismiss_wrong_filter_dialog()
        if self._open_grid_filter_near_search():
            return True
        for selector in ('[title*="Filtrar" i]', '[aria-label*="Filtrar" i]', '[title*="Filtro" i]', '[aria-label*="Filtro" i]'):
            locator = self.page.locator(selector)
            count = min(locator.count(), 20)
            for index in range(count):
                candidate = locator.nth(index)
                try:
                    if not candidate.is_visible():
                        continue
                    label = ' '.join(str(candidate.get_attribute(name) or '') for name in ('title', 'aria-label', 'id', 'class')).lower()
                    if 'ajuda' in label or 'help' in label:
                        continue
                    candidate.click(timeout=1000)
                    self.page.wait_for_timeout(500)
                    if self._filter_dialog_visible():
                        return True
                    self._dismiss_wrong_filter_dialog()
                except Exception:
                    continue
        return False

    def _open_grid_filter_near_search(self):
        anchors = []
        for selector in ('text="Pesquisa:"', 'text="Pesquisa"', 'input[placeholder*="Pesquisa" i]', 'input[title*="Pesquisa" i]', 'input[aria-label*="Pesquisa" i]'):
            locator = self.page.locator(selector)
            count = min(locator.count(), 10)
            for index in range(count):
                candidate = locator.nth(index)
                try:
                    if not candidate.is_visible():
                        continue
                    box = candidate.bounding_box()
                    if box:
                        anchors.append(box)
                except Exception:
                    continue
        for box in anchors:
            y = box['y'] + box['height'] / 2
            for offset in (120, 95, 70, 45, 25):
                x = box['x'] - offset
                if x <= 0:
                    continue
                try:
                    self.page.mouse.click(x, y)
                    self.page.wait_for_timeout(500)
                    if self._filter_dialog_visible():
                        return True
                    self._dismiss_wrong_filter_dialog()
                except Exception:
                    continue
        return False

    def _filter_dialog_visible(self):
        try:
            text = self.page.locator('body').inner_text(timeout=1000)
        except PlaywrightTimeoutError:
            return False
        return 'Data da Nota fiscal' in text and ('Confirmar' in text or 'Cancelar' in text)

    def _fill_filter_dialog(self, start_date: str, end_date: str):
        wait_logged = False
        while True:
            self._raise_if_cancelled()
            inputs = self._filter_date_inputs()
            if len(inputs) >= 2:
                break
            if not wait_logged:
                self.on_log('INFO', 'Aguardando os campos De/Ate do filtro de data do SAP ficarem visiveis.')
                wait_logged = True
            self.page.wait_for_timeout(1000)
        for locator, value in zip(inputs[:2], (start_date, end_date), strict=False):
            locator.fill('')
            locator.type(value, delay=20)
            locator.press('Tab')
        if not self._click_text_button('Confirmar'):
            self.page.keyboard.press('Enter')
        self.page.wait_for_timeout(1500)
        if self._filter_dialog_visible() and self._click_text_button('Confirmar'):
            self.page.wait_for_timeout(1500)
        if self._filter_dialog_visible():
            raise SapUploadError('Nao consegui confirmar o filtro de data no SAP.')
        self._wait_grid_after_filter()

    def _filter_date_inputs(self):
        candidates = []
        for locator in self._visible_text_inputs():
            try:
                box = locator.bounding_box()
                if not box:
                    continue
                attrs = ' '.join(str(locator.get_attribute(name) or '') for name in ('placeholder', 'title', 'aria-label', 'id', 'class')).lower()
                if 'pesquisa' in attrs or 'search' in attrs:
                    continue
                value = str(locator.input_value(timeout=300) or '').strip()
                if value and (not re.fullmatch('\\d{0,2}[./-]?\\d{0,2}[./-]?\\d{0,4}', value)):
                    continue
                center_y = box['y'] + box['height'] / 2
                center_x = box['x'] + box['width'] / 2
                if center_y > 420:
                    continue
                candidates.append((center_y, center_x, locator))
            except Exception:
                continue
        candidates.sort(key=lambda item: (item[0], item[1]))
        if len(candidates) <= 2:
            return [item[2] for item in candidates]
        best_pair = None
        best_score = None
        for first_index, first in enumerate(candidates):
            for second in candidates[first_index + 1:]:
                vertical_distance = abs(second[0] - first[0])
                horizontal_distance = abs(second[1] - first[1])
                if vertical_distance > 70:
                    continue
                if horizontal_distance > 80:
                    continue
                score = vertical_distance + horizontal_distance / 10
                if best_score is None or score < best_score:
                    best_score = score
                    best_pair = (first, second)
        if best_pair:
            pair = sorted(best_pair, key=lambda item: item[0])
            return [item[2] for item in pair]
        return [item[2] for item in candidates[:2]]
