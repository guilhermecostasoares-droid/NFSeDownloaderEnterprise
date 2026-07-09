import re
import time
from pathlib import Path

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from app.automation.sap.upload_models import SapUploadError
from app.automation.sap.upload_shared import SapUploadSharedMixin


class SapUploadAttachmentMixin:
    """Parte da automação SAP — ver SapUploadService."""

    def _attach_files(self, xml_path: str, pdf_path: str, row):
        self.on_log('INFO', 'Anexando XML e PDF no Portal Logística.')
        self._ensure_attachment_dialog_open(row)
        existing = self._existing_attachment_flags(xml_path, pdf_path)
        if existing['xml']:
            self.on_log('INFO', 'XML ja esta anexado no SAP; pulando XML.')
        else:
            self._attach_with_file_chooser(xml_path)
            self._wait_after_attachment_operation()
            self._ensure_attachment_dialog_open(row)
            existing = self._existing_attachment_flags(xml_path, pdf_path)
            existing['xml'] = True
        if existing['pdf']:
            self.on_log('INFO', 'PDF ja esta anexado no SAP; pulando PDF.')
        else:
            if not existing['xml']:
                raise SapUploadError('O XML precisa estar anexado antes do PDF, mas o SAP nao confirmou o XML.')
            self._ensure_attachment_dialog_open(row)
            self._attach_with_file_chooser(pdf_path)
            self._wait_after_attachment_operation()
        self._close_attachment_dialog()
        self.page.wait_for_timeout(1500)

    def _ensure_attachment_dialog_open(self, row):
        if self._attachment_dialog_box():
            return
        self._wait_until_not_busy(max_wait_ms=60000)
        if not self._click_row_nfse_attach_button(row):
            raise SapUploadError("Botao 'Anexar NFS-e' nao encontrado.")
        if not self._wait_attachment_dialog_visible():
            raise SapUploadError('A janela de anexos do SAP nao abriu.')

    def _wait_after_attachment_operation(self):
        self._wait_until_not_busy(max_wait_ms=90000)
        self.page.wait_for_timeout(1000)

    def _wait_attachment_dialog_visible(self, timeout_ms: int=15000):
        deadline = time.monotonic() + timeout_ms / 1000
        while time.monotonic() < deadline:
            self._raise_if_cancelled()
            if self._attachment_dialog_box():
                return True
            self.page.wait_for_timeout(500)
        return False

    def _existing_attachment_flags(self, xml_path: str, pdf_path: str):
        text = self._attachment_dialog_text().lower()
        xml_name = Path(xml_path).name.lower()
        pdf_name = Path(pdf_path).name.lower()
        invoice_digits = self._digits(xml_name) or self._digits(pdf_name)

        def has_attachment(extension: str, expected_name: str):
            if expected_name and expected_name in text:
                return True
            if invoice_digits and invoice_digits in self._digits(text) and (extension in text):
                return True
            return False
        return {'xml': has_attachment('.xml', xml_name), 'pdf': has_attachment('.pdf', pdf_name)}

    def _attachment_dialog_text(self):
        try:
            return self.page.locator('body').inner_text(timeout=1000)
        except PlaywrightTimeoutError:
            return ''

    def _close_attachment_dialog(self):
        for label in ('Fechar', 'OK'):
            if self._click_attachment_dialog_button(label):
                self.page.wait_for_timeout(500)
                return True
        return False

    def _attach_with_file_chooser(self, file_path: str):
        filename = Path(file_path).name
        self.on_log('INFO', f'Selecionando arquivo para anexo: {filename}.')
        if not self._set_attachment_file(file_path):
            raise SapUploadError('Nao consegui selecionar o arquivo na janela de anexos do SAP.')
        if not self._wait_attachment_file_selected(filename):
            raise SapUploadError(f'O arquivo {filename} nao ficou selecionado na janela de anexos do SAP.')
        if not self._click_attachment_attach_by_position():
            if not self._wait_click_attachment_dialog_button('Anexar'):
                raise SapUploadError("Botao 'Anexar' da janela de anexos nao encontrado.")
        if not self._wait_attachment_registered(filename, timeout_ms=8000):
            self.on_log('INFO', f'Reforcando clique no botao Anexar para o arquivo {filename}.')
            if not self._click_attachment_attach_by_position():
                if not self._wait_click_attachment_dialog_button('Anexar'):
                    raise SapUploadError("Botao 'Anexar' da janela de anexos nao encontrado.")
        if not self._wait_attachment_registered(filename):
            raise SapUploadError(f'O SAP nao confirmou o anexo do arquivo {filename}.')

    def _set_attachment_file(self, file_path: str):
        for click_browse in (lambda: self._click_attachment_dialog_button('Procurar'), self._click_attachment_browse_by_position):
            try:
                with self.page.expect_file_chooser(timeout=7000) as chooser_info:
                    if not click_browse():
                        continue
                chooser_info.value.set_files(file_path)
                return True
            except PlaywrightTimeoutError:
                self.page.wait_for_timeout(500)
                if self._set_attachment_file_input(file_path):
                    return True
                continue
        return self._set_attachment_file_input(file_path)

    def _set_attachment_file_input(self, file_path: str):
        dialog_box = self._attachment_dialog_box()
        inputs = self.page.locator('input[type="file"]')
        try:
            count = min(inputs.count(), 20)
        except Exception:
            return False
        for index in range(count):
            locator = inputs.nth(index)
            try:
                box = locator.bounding_box()
                if dialog_box and box and (not self._box_inside(box, dialog_box)):
                    continue
                locator.set_input_files(file_path)
                return True
            except Exception:
                continue
        return False

    def _click_attachment_browse_by_position(self):
        button_box = self._attachment_button_box('Procurar')
        if button_box:
            try:
                self.page.mouse.click(button_box['x'] + button_box['width'] / 2, button_box['y'] + button_box['height'] / 2)
                return True
            except Exception:
                pass
        file_field_box = self._attachment_file_field_box()
        if file_field_box:
            try:
                self.page.mouse.click(file_field_box['x'] + file_field_box['width'] + 45, file_field_box['y'] + file_field_box['height'] / 2)
                return True
            except Exception:
                pass
        dialog_box = self._attachment_dialog_box()
        if not dialog_box:
            return False
        x = dialog_box['x'] + dialog_box['width'] * 0.78
        y = dialog_box['y'] + dialog_box['height'] - 70
        try:
            self.page.mouse.click(x, y)
            return True
        except Exception:
            return False

    def _wait_click_attachment_dialog_button(self, text: str, timeout_ms: int=10000):
        deadline = time.monotonic() + timeout_ms / 1000
        while time.monotonic() < deadline:
            self._raise_if_cancelled()
            if self._click_attachment_dialog_button(text):
                return True
            if text.lower() == 'anexar' and self._click_attachment_attach_by_position():
                return True
            self.page.wait_for_timeout(500)
        return False

    def _wait_attachment_file_selected(self, filename: str, timeout_ms: int=10000):
        deadline = time.monotonic() + timeout_ms / 1000
        while time.monotonic() < deadline:
            self._raise_if_cancelled()
            if self._attachment_file_field_contains(filename):
                return True
            self.page.wait_for_timeout(300)
        return False

    def _attachment_file_field_contains(self, filename: str):
        dialog_box = self._attachment_dialog_box()
        inputs = self.page.locator('input')
        try:
            count = min(inputs.count(), 80)
        except Exception:
            return False
        wanted = filename.lower()
        for index in range(count):
            locator = inputs.nth(index)
            try:
                if not locator.is_visible():
                    continue
                box = locator.bounding_box()
                if dialog_box and box and (not self._box_inside(box, dialog_box)):
                    continue
                value = str(locator.input_value(timeout=300) or '').lower()
                if wanted in value:
                    return True
            except Exception:
                continue
        try:
            text = self.page.locator('body').inner_text(timeout=700).lower()
            return wanted in text and 'anexos do ct-e' in text
        except PlaywrightTimeoutError:
            return False

    def _wait_attachment_registered(self, filename: str, timeout_ms: int=20000):
        deadline = time.monotonic() + timeout_ms / 1000
        while time.monotonic() < deadline:
            self._raise_if_cancelled()
            if self._dismiss_attachment_confirmation(filename):
                return True
            if self._attachment_list_contains(filename):
                return True
            if self._attachment_success_message_visible(filename):
                return True
            self.page.wait_for_timeout(700)
        return False

    def _dismiss_attachment_confirmation(self, filename: str):
        try:
            text = self.page.locator('body').inner_text(timeout=700)
        except PlaywrightTimeoutError:
            return False
        normalized = re.sub('\\s+', ' ', text).lower()
        markers = ('anexado', 'anexo', 'arquivo', 'incluido', 'incluído', 'gravado', 'salvo', 'sucesso', 'parametros informados', 'parâmetros informados', 'registro')
        if not any(marker in normalized for marker in markers):
            return False
        for label in ('OK', 'Ok', 'Confirmar', 'Fechar'):
            if self._click_confirmation_button(label):
                self.page.wait_for_timeout(700)
                return True
        try:
            self.page.keyboard.press('Enter')
            self.page.wait_for_timeout(700)
            return True
        except Exception:
            return False

    def _click_confirmation_button(self, text: str):
        selectors = [f'button:has-text("{text}")', f'[role="button"]:has-text("{text}")', f'input[value*="{text}" i]', f'text="{text}"']
        for selector in selectors:
            locators = self.page.locator(selector)
            try:
                count = min(locators.count(), 20)
            except Exception:
                continue
            for index in range(count):
                locator = locators.nth(index)
                try:
                    if not locator.is_visible():
                        continue
                    box = locator.bounding_box()
                    if not box:
                        continue
                    locator.click(timeout=2000)
                    return True
                except Exception:
                    continue
        return False

    def _attachment_list_contains(self, filename: str):
        locators = self.page.locator(f'text="{filename}"')
        try:
            count = min(locators.count(), 20)
        except Exception:
            return False
        dialog_box = self._attachment_dialog_box()
        visible_hits = 0
        for index in range(count):
            locator = locators.nth(index)
            try:
                if not locator.is_visible():
                    continue
                box = locator.bounding_box()
                if dialog_box and box and (not self._box_inside(box, dialog_box)):
                    continue
                visible_hits += 1
            except Exception:
                continue
        return visible_hits >= 1

    def _attachment_file_field_cleared(self, filename: str):
        dialog_box = self._attachment_dialog_box()
        inputs = self.page.locator('input')
        try:
            count = min(inputs.count(), 50)
        except Exception:
            return False
        found_field = False
        checked_field = False
        for index in range(count):
            locator = inputs.nth(index)
            try:
                if not locator.is_visible():
                    continue
                box = locator.bounding_box()
                if dialog_box and box and (not self._box_inside(box, dialog_box)):
                    continue
                checked_field = True
                value = str(locator.input_value(timeout=300) or '')
                if filename in value:
                    found_field = True
            except Exception:
                continue
        return checked_field and (not found_field)

    def _attachment_success_message_visible(self, filename: str):
        try:
            text = self.page.locator('body').inner_text(timeout=700)
        except PlaywrightTimeoutError:
            return False
        normalized = re.sub('\\s+', ' ', text).lower()
        success_markers = ('anexado', 'incluido', 'incluído', 'gravado', 'salvo', 'sucesso')
        return filename.lower() in normalized and any(marker in normalized for marker in success_markers)

    def _click_attachment_attach_by_position(self):
        attach_box = self._attachment_button_box('Anexar')
        if attach_box:
            try:
                self.page.mouse.click(attach_box['x'] + attach_box['width'] / 2, attach_box['y'] + attach_box['height'] / 2)
                return True
            except Exception:
                pass
        browse_box = self._attachment_button_box('Procurar')
        if browse_box:
            x = browse_box['x'] + browse_box['width'] + 45
            y = browse_box['y'] + browse_box['height'] / 2
        elif self._attachment_file_field_box():
            file_field_box = self._attachment_file_field_box()
            x = file_field_box['x'] + file_field_box['width'] + 125
            y = file_field_box['y'] + file_field_box['height'] / 2
        else:
            dialog_box = self._attachment_dialog_box()
            if not dialog_box:
                return False
            x = dialog_box['x'] + dialog_box['width'] * 0.88
            y = dialog_box['y'] + dialog_box['height'] - 70
        try:
            self.page.mouse.click(x, y)
            return True
        except Exception:
            return False

    def _attachment_button_box(self, text: str):
        dialog_box = self._attachment_dialog_box()
        selectors = [f'input[value*="{text}" i]', f'button:has-text("{text}")', f'[role="button"]:has-text("{text}")', f'text=/{re.escape(text)}/i', f'text="{text}"']
        for selector in selectors:
            locators = self.page.locator(selector)
            try:
                count = min(locators.count(), 20)
            except Exception:
                continue
            for index in range(count):
                locator = locators.nth(index)
                try:
                    if not locator.is_visible():
                        continue
                    box = locator.bounding_box()
                    if not box:
                        continue
                    if dialog_box and (not self._box_inside(box, dialog_box)):
                        continue
                    if self._locator_looks_disabled(locator):
                        continue
                    return box
                except Exception:
                    continue
        return None

    def _attachment_file_field_box(self):
        dialog_box = self._attachment_dialog_box()
        if not dialog_box:
            return None
        inputs = self.page.locator('input')
        try:
            count = min(inputs.count(), 80)
        except Exception:
            return None
        candidates = []
        for index in range(count):
            locator = inputs.nth(index)
            try:
                if not locator.is_visible():
                    continue
                input_type = (locator.get_attribute('type') or 'text').lower()
                if input_type in {'hidden', 'checkbox', 'radio', 'file', 'button', 'submit'}:
                    continue
                box = locator.bounding_box()
                if not box or not self._box_inside(box, dialog_box):
                    continue
                if box['width'] < 150:
                    continue
                candidates.append(box)
            except Exception:
                continue
        if not candidates:
            return None
        return max(candidates, key=lambda box: (box['y'], box['width']))

    def _click_attachment_dialog_button(self, text: str):
        dialog_box = self._attachment_dialog_box()
        selectors = [f'input[value*="{text}" i]', f'[title*="{text}" i]', f'[aria-label*="{text}" i]', f'button:has-text("{text}")', f'[role="button"]:has-text("{text}")', f'text=/{re.escape(text)}/i', f'text="{text}"']
        for selector in selectors:
            locators = self.page.locator(selector)
            try:
                count = min(locators.count(), 20)
            except Exception:
                continue
            for index in range(count):
                locator = locators.nth(index)
                try:
                    if not locator.is_visible():
                        continue
                    box = locator.bounding_box()
                    if not box:
                        continue
                    if dialog_box and (not self._box_inside(box, dialog_box)):
                        continue
                    if self._locator_looks_disabled(locator):
                        continue
                    locator.click(timeout=2000)
                    return True
                except Exception:
                    continue
        return False

    def _locator_looks_disabled(self, locator):
        try:
            disabled = locator.evaluate('\n                (element) => {\n                    let node = element;\n                    for (let depth = 0; node && depth < 5; depth += 1, node = node.parentElement) {\n                        const cls = String(node.className || "").toLowerCase();\n                        const aria = String(node.getAttribute && node.getAttribute("aria-disabled") || "").toLowerCase();\n                        const disabledAttr = Boolean(node.disabled || (node.hasAttribute && node.hasAttribute("disabled")));\n                        const style = window.getComputedStyle(node);\n                        if (disabledAttr || aria === "true" || cls.includes("disabled") || cls.includes("dsbl")) {\n                            return true;\n                        }\n                        if (style.pointerEvents === "none" || Number(style.opacity || "1") < 0.25) {\n                            return true;\n                        }\n                    }\n                    return false;\n                }\n                ')
            return bool(disabled)
        except Exception:
            return False

    def _attachment_dialog_box(self):
        try:
            box = self.page.evaluate('\n                () => {\n                    const markers = ["Anexos do CT-e", "Nome do Arquivo", "Baixar Todos"];\n                    const visible = (element) => {\n                        const rect = element.getBoundingClientRect();\n                        const style = window.getComputedStyle(element);\n                        return rect.width > 0 && rect.height > 0 && style.display !== "none" && style.visibility !== "hidden";\n                    };\n                    const textOf = (element) => (element.innerText || element.textContent || "").trim();\n                    const all = Array.from(document.querySelectorAll("body *")).filter(visible);\n                    const marker = all.find((element) => markers.some((value) => textOf(element).includes(value)));\n                    if (!marker) return null;\n                    let node = marker;\n                    const viewportWidth = window.innerWidth || 1920;\n                    const viewportHeight = window.innerHeight || 1080;\n                    let best = null;\n                    for (let depth = 0; node && depth < 10; depth += 1, node = node.parentElement) {\n                        const rect = node.getBoundingClientRect();\n                        if (rect.width >= 500 && rect.height >= 250 && rect.width <= viewportWidth && rect.height <= viewportHeight) {\n                            best = rect;\n                        }\n                    }\n                    if (!best) best = marker.getBoundingClientRect();\n                    return { x: best.x, y: best.y, width: best.width, height: best.height };\n                }\n                ')
            if box and box.get('width', 0) > 0 and (box.get('height', 0) > 0):
                return {'x': max(0, float(box['x'])), 'y': max(0, float(box['y'])), 'width': float(box['width']), 'height': float(box['height'])}
        except Exception:
            pass
        for selector in ('text=Anexos do CT-e', 'text=Nome do Arquivo', 'text=Baixar Todos'):
            locators = self.page.locator(selector)
            try:
                count = min(locators.count(), 10)
            except Exception:
                continue
            for index in range(count):
                locator = locators.nth(index)
                try:
                    if not locator.is_visible():
                        continue
                    box = locator.bounding_box()
                    if box:
                        return {'x': max(0, box['x'] - 40), 'y': max(0, box['y'] - 40), 'width': 1050, 'height': 520}
                except Exception:
                    continue
        return None

    def _click_row_nfse_attach_button(self, row):
        self._wait_until_not_busy(max_wait_ms=60000)
        if self._click_row_button_by_text(row):
            return True
        if self._click_row_cell_under_attach_header(row):
            return True
        return self._click_row_attach_fallback(row)

    def _click_row_button_by_text(self, row):
        controls = row.locator('button, [role="button"], a, .sapUiBtn, .sapMBtn, .sapMBtnBase')
        count = min(controls.count(), 50)
        for index in range(count):
            control = controls.nth(index)
            try:
                if not control.is_visible():
                    continue
                label = ' '.join(str(control.get_attribute(name) or '') for name in ('title', 'aria-label', 'id', 'class'))
                try:
                    label = f'{label} {control.inner_text(timeout=300)}'
                except Exception:
                    pass
                normalized = label.lower()
                if 'icms' in normalized or 'guia' in normalized:
                    continue
                if 'nfs' in normalized or 'nfse' in normalized or 'anexar n' in normalized:
                    self._wait_until_not_busy(max_wait_ms=60000)
                    control.click(timeout=10000)
                    return True
            except Exception:
                continue
        return False

    def _click_row_cell_under_attach_header(self, row):
        header_box = self._attach_header_box(row)
        row_box = row.bounding_box()
        if not header_box or not row_box:
            return False
        x = header_box['x'] + header_box['width'] / 2
        y = row_box['y'] + row_box['height'] / 2
        self._wait_until_not_busy(max_wait_ms=60000)
        self.page.mouse.click(x, y)
        return True

    def _attach_header_box(self, row):
        row_box = row.bounding_box()
        for selector in ('[role="columnheader"]:has-text("Anexar")', 'th:has-text("Anexar")', '.sapUiTableCol:has-text("Anexar")', 'text=Anexar NFS-e', 'text=Anexar NF', 'text=Anexar N'):
            headers = self.page.locator(selector)
            try:
                count = min(headers.count(), 10)
            except Exception:
                continue
            for index in range(count):
                header = headers.nth(index)
                try:
                    if header.is_visible():
                        box = header.bounding_box()
                        if box and self._looks_like_attach_column(box, row_box):
                            return box
                except Exception:
                    continue
        return None

    def _looks_like_attach_column(self, header_box, row_box):
        if not row_box:
            return False
        return header_box['y'] < row_box['y'] and header_box['x'] > row_box['x'] + row_box['width'] * 0.45

    def _click_row_attach_fallback(self, row):
        controls = []
        locators = row.locator('button, [role="button"], a, .sapUiBtn, .sapMBtn, .sapMBtnBase')
        count = min(locators.count(), 50)
        for index in range(count):
            locator = locators.nth(index)
            try:
                if not locator.is_visible():
                    continue
                box = locator.bounding_box()
                if not box:
                    continue
                disabled = ' '.join(str(locator.get_attribute(name) or '') for name in ('disabled', 'aria-disabled', 'class')).lower()
                if 'true' in disabled or 'disabled' in disabled:
                    continue
                controls.append((box['x'], locator))
            except Exception:
                continue
        controls.sort(key=lambda item: item[0])
        if len(controls) >= 2:
            self._wait_until_not_busy(max_wait_ms=60000)
            controls[1][1].click(timeout=10000)
            return True
        if controls:
            self._wait_until_not_busy(max_wait_ms=60000)
            controls[0][1].click(timeout=10000)
            return True
        return False
