from __future__ import annotations

import json
import re
import time
from threading import Event

from PySide6.QtCore import QThread, Signal

from app.automation.browser.playwright_manager import PlaywrightManager


class MunicipalIssueWorker(QThread):
    login_required = Signal(str)
    progress = Signal(int, int, str)
    item_completed = Signal(dict)
    log = Signal(str, str)
    failed = Signal(str)
    completed = Signal()
    cancelled = Signal()

    DEFAULT_URL = "https://mg-joaomonlevade-pm-nfs.cloud.el.com.br/#/emissaoNfse"

    def __init__(self, requests, options, parent=None):
        super().__init__(parent)
        self.requests = list(requests)
        self.options = dict(options)
        self.cancel_event = Event()

    def cancel(self):
        self.cancel_event.set()

    def run(self):
        manager = PlaywrightManager()
        context = None
        try:
            manager.start(
                headless=False,
                channel=self.options.get("browser_channel", "msedge"),
            )
            browser = manager.get_browser()
            context = browser.new_context(viewport=None, accept_downloads=True)
            page = context.new_page()
            service = MunicipalPortalIssueService(
                page,
                url=self.options.get("municipal_issue_url", self.DEFAULT_URL),
                timeout=int(self.options.get("timeout", 40000)),
                cancel_event=self.cancel_event,
                on_log=self.log.emit,
            )
            service.wait_until_ready(
                callback=self.login_required.emit,
                timeout=int(self.options.get("login_timeout", 300000)),
            )

            total = len(self.requests)
            for index, request in enumerate(self.requests, start=1):
                if self.cancel_event.is_set():
                    break
                self.progress.emit(index, total, request.customer_invoice)
                started = time.monotonic()
                try:
                    result = service.issue(request)
                    result["elapsed"] = round(time.monotonic() - started, 2)
                except Exception as error:
                    result = {
                        "customer_invoice": request.customer_invoice,
                        "source_row": request.source_row,
                        "nfse_number": "",
                        "status": "Erro",
                        "details": str(error),
                        "elapsed": round(time.monotonic() - started, 2),
                    }
                self.item_completed.emit(result)

            if self.cancel_event.is_set():
                self.cancelled.emit()
            else:
                self.completed.emit()
        except Exception as error:
            if self.cancel_event.is_set():
                self.cancelled.emit()
            else:
                self.failed.emit(str(error))
        finally:
            if self.options.get("keep_browser_open", True):
                self.log.emit(
                    "INFO",
                    "Mantendo o navegador municipal aberto para conferência da emissão.",
                )
            else:
                if context is not None:
                    try:
                        context.close()
                    except Exception:
                        pass
                manager.stop()


class MunicipalPortalIssueService:
    def __init__(self, page, *, url, timeout, cancel_event, on_log):
        self.page = page
        self.url = url
        self.timeout = timeout
        self.cancel_event = cancel_event
        self.on_log = on_log

    def wait_until_ready(self, callback=None, timeout=300000):
        self.page.goto(self.url, wait_until="domcontentloaded", timeout=timeout)
        if callback:
            callback(self.url)
        deadline = time.monotonic() + timeout / 1000
        while time.monotonic() < deadline:
            self._raise_if_cancelled()
            if self._field("#tomador"):
                self.on_log("SUCCESS", "Portal municipal pronto para emissão.")
                return
            self.page.wait_for_timeout(1000)
        raise RuntimeError("O portal municipal não ficou pronto para emissão no tempo esperado.")

    def issue(self, request):
        self.on_log(
            "INFO",
            f"Emitindo NFS-e da NF cliente {request.customer_invoice} no portal municipal.",
        )
        self._select_autocomplete("tomador", request.customer_document)
        self._select_autocomplete("servico", request.municipal_service)
        self._select_autocomplete("servicoNacional", request.national_service)
        self._fill("#valorServico", f"{request.service_value:.2f}", fast=True)
        self._fill("#descServico", request.description, fast=True)
        responses = self._click_emit_button_collecting_responses()
        nfse_number = (
            self._extract_nfse_number_from_payloads(responses, request)
            or self._capture_nfse_number(request)
        )
        self.page.reload(wait_until="domcontentloaded", timeout=self.timeout)
        self._wait_form()
        return {
            "customer_invoice": request.customer_invoice,
            "source_row": request.source_row,
            "nfse_number": nfse_number,
            "status": "Emitida",
            "details": (
                f"NFS-e {nfse_number} emitida."
                if nfse_number
                else "Portal confirmou o envio da emissão, mas o número não foi capturado."
            ),
        }

    def _wait_form(self):
        self.page.wait_for_selector("#tomador", timeout=self.timeout)

    def _field(self, selector):
        locator = self.page.locator(selector)
        try:
            return locator.count() > 0 and locator.first.is_visible()
        except Exception:
            return False

    def _select_autocomplete(self, field_id: str, value: str):
        self._raise_if_cancelled()
        field = self.page.locator(f"#{field_id}").first
        field.wait_for(state="visible", timeout=self.timeout)
        try:
            button = field.locator(
                "xpath=./ancestor::span[contains(@class,'p-autocomplete')]//button"
            ).first
            if button.count():
                button.click(timeout=5000)
        except Exception:
            pass
        field.fill("")
        field.type(str(value), delay=20)
        panel = self.page.locator("div.p-autocomplete-panel.p-component").last
        try:
            panel.wait_for(state="visible", timeout=10000)
        except Exception:
            pass
        option = self.page.locator(
            f"//li//div[contains(normalize-space(), '{self._xpath_text(value)}')]"
        ).first
        try:
            option.click(timeout=15000)
            return
        except Exception:
            self.page.keyboard.press("Enter")
            self.page.wait_for_timeout(500)

    def _fill(self, selector: str, value: str, *, fast: bool = False):
        self._raise_if_cancelled()
        locator = self.page.locator(selector).first
        locator.wait_for(state="visible", timeout=self.timeout)
        locator.fill("")
        if fast:
            locator.fill(str(value))
            try:
                locator.evaluate(
                    """
                    (element) => {
                        element.dispatchEvent(new Event("input", { bubbles: true }));
                        element.dispatchEvent(new Event("change", { bubbles: true }));
                        element.dispatchEvent(new Event("blur", { bubbles: true }));
                    }
                    """
                )
            except Exception:
                pass
        else:
            locator.type(str(value), delay=10)

    def _click_emit_button_collecting_responses(self):
        payloads = []

        def capture_response(response):
            try:
                content_type = str(response.headers.get("content-type", "")).lower()
                if "json" in content_type:
                    payloads.append(response.json())
                    return
                if any(token in response.url.lower() for token in ("nfse", "nota", "emissao")):
                    text = response.text()
                    if text:
                        payloads.append(text[:20000])
            except Exception:
                return

        self.page.on("response", capture_response)
        try:
            self._click_emit_button()
            deadline = time.monotonic() + 25
            while time.monotonic() < deadline:
                self._raise_if_cancelled()
                if self._page_has_issue_feedback() and payloads:
                    self.page.wait_for_timeout(2000)
                    break
                self.page.wait_for_timeout(1000)
            return payloads
        finally:
            try:
                self.page.remove_listener("response", capture_response)
            except Exception:
                pass

    def _click_emit_button(self):
        self._raise_if_cancelled()
        selectors = (
            'button:has-text("Emitir")',
            'button:has-text("Salvar")',
            'button:has-text("Finalizar")',
            "#app > main > div > div > div > div > div.card-body > div.botoes-avancar-voltar > button:nth-child(3)",
        )
        for selector in selectors:
            locator = self.page.locator(selector).first
            try:
                if locator.count() and locator.is_visible():
                    locator.click(timeout=10000)
                    self.page.wait_for_timeout(1500)
                    return
            except Exception:
                continue
        self.page.evaluate(
            """
            () => {
                const buttons = [...document.querySelectorAll("button")];
                const button = buttons.find((item) => /emitir|salvar|finalizar/i.test(item.innerText || ""));
                if (!button) throw new Error("Botão de emissão não encontrado");
                button.click();
            }
            """
        )
        self.page.wait_for_timeout(1500)

    def _capture_nfse_number(self, request=None):
        deadline = time.monotonic() + 45
        saw_success = False
        patterns = (
            r"NFS-?e\s*(?:n[ºo.]*)?\s*[:\-]?\s*(\d{3,15})",
            r"numero\s+da\s+NFS-?e\s*[:\-]?\s*(\d{3,15})",
            r"número\s+da\s+NFS-?e\s*[:\-]?\s*(\d{3,15})",
            r"nota\s+fiscal\s+de\s+servi[cç]o\s*(?:n[ºo.]*)?\s*[:\-]?\s*(\d{3,15})",
        )
        while time.monotonic() < deadline:
            self._raise_if_cancelled()
            try:
                text = self.page.locator("body").inner_text(timeout=1000)
            except Exception:
                text = ""
            normalized = " ".join(text.split())
            for pattern in patterns:
                match = re.search(pattern, normalized, re.I)
                if match and not self._is_known_source_number(match.group(1), request):
                    return match.group(1)
            if any(word in normalized.lower() for word in ("sucesso", "emitida", "emitido")):
                saw_success = True
            self.page.wait_for_timeout(1000)
        return ""

    def _page_has_issue_feedback(self):
        try:
            text = self.page.locator("body").inner_text(timeout=700).lower()
        except Exception:
            return False
        return any(
            marker in text
            for marker in (
                "sucesso",
                "emitida",
                "emitido",
                "nota fiscal",
                "nfs-e",
                "erro",
                "inválido",
                "invalido",
            )
        )

    def _extract_nfse_number_from_payloads(self, payloads, request):
        for payload in payloads:
            for key, value in self._walk_payload(payload):
                key_text = str(key or "").lower()
                value_text = str(value or "").strip()
                if not value_text:
                    continue
                if self._is_known_source_number(value_text, request):
                    continue
                if not re.fullmatch(r"\d{3,15}", value_text):
                    continue
                if any(
                    token in key_text
                    for token in (
                        "numeronfse",
                        "numero_nfse",
                        "numero_nfs",
                        "nronfse",
                        "nro_nfse",
                        "num_nfse",
                        "numero",
                        "nota",
                    )
                ):
                    return value_text

            text = json.dumps(payload, ensure_ascii=False) if not isinstance(payload, str) else payload
            normalized = " ".join(text.split())
            for pattern in (
                r"numeroNfse[\"']?\s*[:=]\s*[\"']?(\d{3,15})",
                r"numero_nfse[\"']?\s*[:=]\s*[\"']?(\d{3,15})",
                r"NFS-?e\s*(?:n[ºo.]*)?\s*[:\-]?\s*(\d{3,15})",
            ):
                match = re.search(pattern, normalized, re.I)
                if match and not self._is_known_source_number(match.group(1), request):
                    return match.group(1)
        return ""

    def _walk_payload(self, payload, parent_key=""):
        if isinstance(payload, dict):
            for key, value in payload.items():
                full_key = f"{parent_key}.{key}" if parent_key else str(key)
                if isinstance(value, (dict, list)):
                    yield from self._walk_payload(value, full_key)
                else:
                    yield full_key, value
        elif isinstance(payload, list):
            for index, value in enumerate(payload):
                yield from self._walk_payload(value, f"{parent_key}.{index}")

    def _is_known_source_number(self, value, request):
        if request is None:
            return False
        digits = re.sub(r"\D+", "", str(value or ""))
        known = {
            re.sub(r"\D+", "", str(request.customer_invoice or "")),
            re.sub(r"\D+", "", str(request.transport_code or "")),
            re.sub(r"\D+", "", str(request.nf_key or "")),
        }
        return bool(digits and digits in known)

    @staticmethod
    def _xpath_text(value: str) -> str:
        return str(value).replace("'", "")

    def _raise_if_cancelled(self):
        if self.cancel_event.is_set():
            raise RuntimeError("Operação cancelada pelo usuário.")
