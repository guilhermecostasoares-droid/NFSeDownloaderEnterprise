import time

from app.automation.sap.upload_models import SapUploadError
from app.automation.sap.upload_shared import SapUploadSharedMixin


class SapUploadGridMixin:
    """Parte da automação SAP — ver SapUploadService."""

    def _search_customer_invoice(self, customer_invoice: str):
        self.on_log('INFO', f'Pesquisando NF cliente {customer_invoice} no SAP.')
        search = self._search_input()
        if search is None:
            raise SapUploadError('Não encontrei o campo de pesquisa do Portal Logística.')
        search.fill('')
        search.type(str(customer_invoice), delay=10)
        self.page.keyboard.press('Enter')
        self._wait_grid_after_search()

    def _search_input(self):
        anchors = []
        for selector in ('text="Pesquisa:"', 'text="Pesquisa"', 'input[placeholder*="Pesquisa" i]', 'input[title*="Pesquisa" i]', 'input[aria-label*="Pesquisa" i]'):
            locator = self.page.locator(selector)
            count = min(locator.count(), 10)
            for index in range(count):
                candidate = locator.nth(index)
                try:
                    if candidate.is_visible():
                        box = candidate.bounding_box()
                        if box:
                            anchors.append(box)
                except Exception:
                    continue
        inputs = self._visible_text_inputs()
        for anchor in anchors:
            anchor_center_y = anchor['y'] + anchor['height'] / 2
            matches = []
            for locator in inputs:
                try:
                    box = locator.bounding_box()
                    if not box:
                        continue
                    input_center_y = box['y'] + box['height'] / 2
                    if abs(input_center_y - anchor_center_y) < 22 and abs(box['x'] - anchor['x']) < 260:
                        matches.append((box['x'], locator))
                except Exception:
                    continue
            if matches:
                matches.sort(key=lambda item: item[0], reverse=True)
                return matches[0][1]
        return inputs[-1] if inputs else None

    def _select_customer_invoice_row(self, customer_invoice: str):
        row = self._wait_customer_invoice_row(customer_invoice)
        if row is None:
            raise SapUploadError(f'NF cliente {customer_invoice} não encontrada no período filtrado.')
        checkbox = row.locator('input[type="checkbox"], [role="checkbox"]').first
        if checkbox.count():
            checkbox.click()
            return row
        box = row.bounding_box()
        if not box:
            raise SapUploadError(f'Não consegui selecionar a linha da NF cliente {customer_invoice}.')
        self.page.mouse.click(box['x'] + 12, box['y'] + box['height'] / 2)
        return row

    def _row_attachment_status(self, row):
        try:
            status = row.evaluate('\n                (row) => {\n                    const normalize = (value) => String(value || "")\n                        .normalize("NFD")\n                        .replace(/[\\u0300-\\u036f]/g, "")\n                        .toLowerCase()\n                        .replace(/\\s+/g, " ")\n                        .trim();\n                    const visible = (element) => {\n                        const rect = element.getBoundingClientRect();\n                        const style = window.getComputedStyle(element);\n                        return rect.width > 0 && rect.height > 0\n                            && style.display !== "none"\n                            && style.visibility !== "hidden";\n                    };\n                    const parseColor = (value) => {\n                        const match = /rgba?\\((\\d+),\\s*(\\d+),\\s*(\\d+)/.exec(value || "");\n                        return match ? match.slice(1, 4).map(Number) : null;\n                    };\n                    const colorStatus = (rgb) => {\n                        if (!rgb) return null;\n                        const [red, green, blue] = rgb;\n                        if (green >= 110 && green > red * 1.35 && green > blue * 1.25) {\n                            return "uploaded";\n                        }\n                        if (red >= 140 && red > green * 1.35 && red > blue * 1.25) {\n                            return "pending";\n                        }\n                        return null;\n                    };\n                    const rowRect = row.getBoundingClientRect();\n                    const headerCandidates = Array.from(document.querySelectorAll(\n                        "[role=\'columnheader\'], th, .sapUiTableCol, .sapMListTblHeaderCell"\n                    )).filter(visible);\n                    const header = headerCandidates.find((element) => {\n                        const text = normalize([\n                            element.innerText,\n                            element.textContent,\n                            element.title,\n                            element.getAttribute("aria-label")\n                        ].filter(Boolean).join(" "));\n                        return text.includes("anexo");\n                    });\n                    if (!header) return null;\n                    const headerRect = header.getBoundingClientRect();\n                    const headerCenterX = headerRect.left + headerRect.width / 2;\n                    const sameColumn = ({ rect }) => (\n                        headerCenterX >= rect.left - 3 && headerCenterX <= rect.right + 3\n                    );\n                    const cells = Array.from(row.querySelectorAll("[role=\'gridcell\'], td, .sapUiTableCell"))\n                        .filter(visible)\n                        .map((element) => ({ element, rect: element.getBoundingClientRect() }))\n                        .filter(sameColumn);\n                    const childCells = Array.from(row.children)\n                        .filter(visible)\n                        .map((element) => ({ element, rect: element.getBoundingClientRect() }))\n                        .filter(sameColumn);\n                    const cell = cells[0] || childCells[0];\n                    if (!cell) return null;\n                    const cellCenterY = cell.rect.top + cell.rect.height / 2;\n                    const rowCenterY = rowRect.top + rowRect.height / 2;\n                    if (Math.abs(cellCenterY - rowCenterY) > rowRect.height) {\n                        return null;\n                    }\n                    const nodes = [cell.element, ...Array.from(cell.element.querySelectorAll("*")).filter(visible)];\n                    for (const element of nodes) {\n                        const style = window.getComputedStyle(element);\n                        for (const value of [style.color, style.backgroundColor, style.borderColor, style.fill, style.stroke]) {\n                            const status = colorStatus(parseColor(value));\n                            if (status) return status;\n                        }\n                    }\n                    return null;\n                }\n                ')
            if status in {'uploaded', 'pending'}:
                return status
        except Exception:
            pass
        return None

    def _row_for_customer_invoice(self, customer_invoice: str):
        wanted = self._digits(customer_invoice)
        rows = self.page.locator("tr, [role='row']")
        count = min(rows.count(), 500)
        for index in range(count):
            row = rows.nth(index)
            try:
                if not row.is_visible():
                    continue
                text = row.inner_text(timeout=500)
            except Exception:
                continue
            if self._digits(text).find(wanted) >= 0:
                return row
        return None

    def _wait_customer_invoice_row(self, customer_invoice: str, timeout_ms: int=45000):
        deadline = time.monotonic() + timeout_ms / 1000
        logged = False
        while time.monotonic() < deadline:
            self._raise_if_cancelled()
            row = self._row_for_customer_invoice(customer_invoice)
            if row is not None:
                return row
            if not logged:
                self.on_log('INFO', f'Aguardando o SAP concluir a pesquisa da NF cliente {customer_invoice}.')
                logged = True
            self._wait_until_not_busy(max_wait_ms=5000)
            self.page.wait_for_timeout(800)
        return None

    def _wait_grid_after_filter(self):
        self.on_log('INFO', 'Aguardando o Portal Logistica concluir a aplicacao do filtro.')
        self._wait_until_not_busy(max_wait_ms=180000)
        stable_count = 0
        previous_signature = None
        deadline = time.monotonic() + 180
        while time.monotonic() < deadline:
            self._raise_if_cancelled()
            if self._sap_busy_visible() or self._filter_dialog_visible():
                stable_count = 0
                previous_signature = None
                self.page.wait_for_timeout(1000)
                continue
            signature = self._grid_signature()
            if signature and signature == previous_signature:
                stable_count += 1
            else:
                stable_count = 0
                previous_signature = signature
            if signature and stable_count >= 2:
                return
            self.page.wait_for_timeout(1000)
        raise SapUploadError('O Portal Logistica nao concluiu a aplicacao do filtro no tempo esperado.')

    def _wait_grid_after_search(self):
        self._wait_until_not_busy(max_wait_ms=60000)
        previous_signature = None
        stable_count = 0
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            self._raise_if_cancelled()
            if self._sap_busy_visible():
                previous_signature = None
                stable_count = 0
                self.page.wait_for_timeout(700)
                continue
            signature = self._grid_signature()
            if signature and signature == previous_signature:
                stable_count += 1
            else:
                stable_count = 0
                previous_signature = signature
            if signature and stable_count >= 1:
                return
            self.page.wait_for_timeout(700)

    def _wait_until_not_busy(self, max_wait_ms: int=60000):
        deadline = time.monotonic() + max_wait_ms / 1000
        seen_busy = False
        while time.monotonic() < deadline:
            self._raise_if_cancelled()
            if not self._sap_busy_visible():
                if seen_busy:
                    self.page.wait_for_timeout(800)
                return True
            seen_busy = True
            self.page.wait_for_timeout(700)
        return False

    def _sap_busy_visible(self):
        selectors = ('[aria-busy="true"]', '.sapUiLocalBusyIndicator', '.sapUiBusy', '.sapMBusyIndicator', '.sapUiBlockLayer', '.sapUiLocalBusyIndicatorAnimation', '.sapUiTableLoading')
        for selector in selectors:
            locators = self.page.locator(selector)
            try:
                count = min(locators.count(), 20)
            except Exception:
                continue
            for index in range(count):
                try:
                    if locators.nth(index).is_visible():
                        return True
                except Exception:
                    continue
        try:
            text = self.page.locator('body').inner_text(timeout=800).lower()
        except Exception:
            return False
        return any(word in text for word in ('carregando', 'processando', 'aguarde', 'loading'))

    def _grid_signature(self):
        try:
            body_text = self.page.locator('body').inner_text(timeout=1000)
        except Exception:
            return None
        if not any(marker in body_text for marker in ('Pesquisa', 'Emissor', 'NFe', 'Número de NFSes', 'Numero de NFSes')):
            return None
        row_texts = []
        rows = self.page.locator("tr, [role='row']")
        try:
            count = min(rows.count(), 120)
        except Exception:
            count = 0
        for index in range(count):
            row = rows.nth(index)
            try:
                if not row.is_visible():
                    continue
                text = ' '.join(row.inner_text(timeout=300).split())
                if text:
                    row_texts.append(text[:180])
            except Exception:
                continue
        if not row_texts and 'Sem dados' not in body_text:
            return None
        return '|'.join(row_texts[:40]) or 'Sem dados'
