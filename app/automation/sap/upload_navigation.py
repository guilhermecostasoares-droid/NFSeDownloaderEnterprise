import re
import time
from datetime import date
from pathlib import Path

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from app.automation.sap.upload_helpers import format_sap_date
from app.automation.sap.upload_models import SapUploadError, SapUploadItem
from app.automation.sap.upload_shared import SapUploadSharedMixin


class SapUploadNavigationMixin:
    """Parte da automação SAP — ver SapUploadService."""

    def _portal_ready(self):
        try:
            text = self.page.locator('body').inner_text(timeout=2000)
        except PlaywrightTimeoutError:
            return False
        normalized = re.sub('\\s+', ' ', text)
        normalized_lower = normalized.lower()
        has_portal = any(marker in normalized_lower for marker in ('portal cte e nfse', 'portal ct e nfse', 'gerenciamento de ordens de frete'))
        has_logged_user = 'usuario:' in normalized_lower or 'luciano marcos' in normalized_lower
        return has_portal and (has_logged_user or 'filtro cte e nfse' in normalized_lower)

    def _ensure_files(self, item: SapUploadItem):
        missing = [path for path in (item.xml_path, item.pdf_path) if not path or not Path(path).is_file()]
        if missing:
            raise SapUploadError('Arquivo(s) para upload não encontrado(s): ' + ', '.join(str(path) for path in missing))

    def _ensure_filter_date(self, issue_date: date):
        start_date = self._filter_start_date or issue_date
        end_date = self._filter_end_date or issue_date
        if start_date > end_date:
            start_date, end_date = (end_date, start_date)
        selected_range = (start_date, end_date)
        if self._last_filter_range == selected_range:
            return
        formatted_start = self.format_sap_date(start_date)
        formatted_end = self.format_sap_date(end_date)
        if start_date == end_date:
            self.on_log('INFO', f'Filtrando Portal Logística pela data {formatted_start}.')
        else:
            self.on_log('INFO', f'Filtrando Portal Logística pelo período {formatted_start} até {formatted_end}.')
        self._ensure_nfse_attach_tab()
        if not self._open_filter_dialog():
            raise SapUploadError('Não consegui abrir o filtro de data do Portal Logística.')
        self._fill_filter_dialog(formatted_start, formatted_end)
        self._last_filter_range = selected_range

    def _ensure_nfse_attach_tab(self):
        while True:
            self._raise_if_cancelled()
            if self._nfse_attach_tab_active():
                self._manual_screen_wait_logged = False
                return
            if not self._manual_screen_wait_logged:
                self.on_log('INFO', "Aguardando o usuario deixar o Portal Logistica na tela 'Portal CTe e NFSe' com a aba 'Anexar NFS-e' ativa.")
                self._manual_screen_wait_logged = True
            self.page.wait_for_timeout(1500)

    def _open_portal_cte_nfse_area(self):
        self._click_top_navigation('GERENCIAMENTO DE ORDENS DE FRETE')
        self.page.wait_for_timeout(300)
        self._click_top_navigation('Portal CTe e NFSe')

    def _click_top_navigation(self, text: str):
        selectors = (f'text="{text}"', f'button:has-text("{text}")', f'a:has-text("{text}")', f'[role="button"]:has-text("{text}")', f'[role="tab"]:has-text("{text}")')
        for selector in selectors:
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
                    if not box or box['y'] > 220:
                        continue
                    locator.click(timeout=1500)
                    return True
                except Exception:
                    continue
        return False

    def _nfse_attach_tab_active(self):
        try:
            text = self.page.locator('body').inner_text(timeout=1500)
        except PlaywrightTimeoutError:
            return False
        normalized = re.sub('\\s+', ' ', text).lower()
        if 'filtro cte e nfse' not in normalized:
            return False
        if 'anexar guia de icms' not in normalized:
            return False
        return self._active_nfse_tab_by_style()

    def _active_nfse_tab_by_style(self):
        try:
            return bool(self.page.evaluate('\n                    () => {\n                        const normalize = (value) => (value || "")\n                            .normalize("NFD")\n                            .replace(/[\\u0300-\\u036f]/g, "")\n                            .toLowerCase()\n                            .replace(/\\s+/g, " ")\n                            .trim();\n                        const wanted = "anexar nfs-e";\n                        const isVisible = (element) => {\n                            const rect = element.getBoundingClientRect();\n                            const style = window.getComputedStyle(element);\n                            return rect.width > 0 && rect.height > 0 && style.visibility !== "hidden" && style.display !== "none";\n                        };\n                        const buttonText = (element) => normalize([\n                            element.innerText,\n                            element.textContent,\n                            element.value,\n                            element.title,\n                            element.getAttribute("aria-label")\n                        ].filter(Boolean).join(" "));\n                        const parseRgb = (value) => {\n                            const match = /rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)/.exec(value || "");\n                            return match ? match.slice(1, 4).map(Number) : null;\n                        };\n                        const isActiveColor = (style) => {\n                            const bg = parseRgb(style.backgroundColor);\n                            const color = parseRgb(style.color);\n                            const redBackground = bg && bg[0] > 180 && bg[1] < 120 && bg[2] < 120;\n                            const lightText = color && color[0] > 180 && color[1] > 180 && color[2] > 180;\n                            return redBackground && lightText;\n                        };\n                        const candidates = Array.from(document.querySelectorAll("button, [role=\'button\'], input, a, span, div"))\n                            .filter((element) => isVisible(element) && buttonText(element).includes(wanted));\n                        for (const element of candidates) {\n                            let node = element;\n                            for (let depth = 0; node && depth < 6; depth += 1, node = node.parentElement) {\n                                const style = window.getComputedStyle(node);\n                                const cls = normalize(node.className && node.className.toString ? node.className.toString() : "");\n                                const aria = normalize(node.getAttribute && node.getAttribute("aria-selected"));\n                                if (aria === "true" || cls.includes("selected") || cls.includes("active") || isActiveColor(style)) {\n                                    return true;\n                                }\n                            }\n                        }\n                        return false;\n                    }\n                    '))
        except Exception:
            return False

    def _click_nfse_attach_tab(self):
        for selector in ('button:has-text("Anexar NFS-e")', '[role="button"]:has-text("Anexar NFS-e")', 'text="Anexar NFS-e"'):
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
                    if not box or box['y'] > 260:
                        continue
                    locator.click(timeout=2000)
                    return True
                except Exception:
                    continue
        return False

    def _active_nfse_tab_by_position(self):
        nfse_box = self._top_button_box('Anexar NFS-e')
        icms_box = self._top_button_box('Anexar Guia de ICMS')
        if not nfse_box:
            return False
        if not icms_box:
            return True
        return nfse_box['x'] > icms_box['x'] and abs(nfse_box['y'] - icms_box['y']) < 30

    def _top_button_box(self, text: str):
        selectors = (f'button:has-text("{text}")', f'[role="button"]:has-text("{text}")', f'text="{text}"')
        for selector in selectors:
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
                    if box and box['y'] <= 260:
                        return box
                except Exception:
                    continue
        return None
