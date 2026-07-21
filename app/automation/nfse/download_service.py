import re
import time
from datetime import timedelta
from pathlib import Path
from urllib.parse import urljoin

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from app.automation.browser.browser_service import BrowserService


class PortalAutomationError(RuntimeError):
    pass


class BrowserClosedError(PortalAutomationError):
    pass


def is_browser_closed_error(error: Exception) -> bool:
    if isinstance(error, BrowserClosedError):
        return True
    return "has been closed" in str(error).lower()


class NFSeDownloadService:
    """Automação do Emissor Nacional após autenticação manual do usuário."""

    NOTES_URL = "https://www.nfse.gov.br/EmissorNacional/Notas/Emitidas"

    SEARCH_SELECTORS = (
        "input[type='search']",
        "input[placeholder*='pesquis' i]",
        "input[placeholder*='busc' i]",
        "input[placeholder*='número' i]",
        "input[placeholder*='numero' i]",
        "input[id*='pesquis' i]",
        "input[name*='pesquis' i]",
        "input[id*='numero' i]",
        "input[name*='numero' i]",
    )

    RESULT_CONTAINERS = (
        "table tbody tr",
        "[role='row']",
        ".card",
        ".list-group-item",
        "article",
    )

    DATE_START_SELECTORS = (
        "input[type='date'][name*='inicio' i]",
        "input[type='date'][id*='inicio' i]",
        "input[name*='dataInicial' i]",
        "input[id*='dataInicial' i]",
        "input[name*='dataInicio' i]",
        "input[id*='dataInicio' i]",
        "input[placeholder*='inicial' i]",
        "input[placeholder*='início' i]",
    )

    DATE_END_SELECTORS = (
        "input[type='date'][name*='fim' i]",
        "input[type='date'][id*='fim' i]",
        "input[name*='dataFinal' i]",
        "input[id*='dataFinal' i]",
        "input[name*='dataFim' i]",
        "input[id*='dataFim' i]",
        "input[placeholder*='final' i]",
        "input[placeholder*='fim' i]",
    )

    def __init__(self, browser: BrowserService, timeout=30000):
        self.browser = browser
        self.page = browser.session.page
        self.timeout = timeout

    def wait_for_login(self, cancel_event, callback=None, timeout=300000):
        self.page.goto(self.NOTES_URL, wait_until="domcontentloaded")
        if "/Login" not in self.page.url:
            return

        if callback:
            callback(self.page.url)

        deadline = time.monotonic() + timeout / 1000
        while time.monotonic() < deadline:
            if cancel_event.is_set():
                raise PortalAutomationError("Operação cancelada pelo usuário.")

            pages = self.page.context.pages
            if pages:
                self.page = pages[-1]
                self.browser.session.page = self.page

            if "/Login" not in self.page.url and "nfse.gov.br" in self.page.url:
                self.page.goto(self.NOTES_URL, wait_until="domcontentloaded")
                if "/Login" not in self.page.url:
                    return
            self.page.wait_for_timeout(1000)

        raise PortalAutomationError(
            "Tempo de login esgotado. Entre no portal e tente novamente."
        )

    def download_invoice(
        self,
        invoice,
        xml_folder,
        pdf_folder,
        download_xml=True,
        download_pdf=True,
        overwrite=False,
    ):
        started = time.monotonic()
        result = {
            "number": invoice.number,
            "access_key": invoice.access_key,
            "municipality": invoice.municipality,
            "xml": False,
            "pdf": False,
            "xml_path": "",
            "pdf_path": "",
            "status": "Concluído",
            "details": "",
            "elapsed": 0.0,
        }

        try:
            self._ensure_notes_page()
            container = self._find_invoice(invoice)

            if download_xml:
                path = Path(xml_folder) / f"NFSe_{self._safe(invoice.number)}.xml"
                result["xml_path"], result["xml"] = self._download_document(
                    container, "xml", path, overwrite
                )

            if download_pdf:
                path = Path(pdf_folder) / f"NFSe_{self._safe(invoice.number)}.pdf"
                result["pdf_path"], result["pdf"] = self._download_document(
                    container, "pdf", path, overwrite
                )

            requested = (not download_xml or result["xml"]) and (
                not download_pdf or result["pdf"]
            )
            if not requested:
                raise PortalAutomationError(
                    "O portal não disponibilizou todos os arquivos solicitados."
                )
        except Exception as error:
            if is_browser_closed_error(error):
                raise BrowserClosedError(
                    "O navegador foi fechado. A fila de download foi interrompida."
                ) from error
            result["status"] = "Erro"
            result["details"] = str(error)
        finally:
            result["elapsed"] = time.monotonic() - started

        return result

    def download_interval(
        self,
        invoices,
        start_date,
        end_date,
        xml_folder,
        pdf_folder,
        download_xml=True,
        download_pdf=True,
        overwrite=False,
        cancel_event=None,
        on_result=None,
    ):
        """Filtra um período e concilia as linhas visíveis com a planilha."""
        if end_date - start_date > timedelta(days=29):
            raise PortalAutomationError("O intervalo do portal não pode ultrapassar 30 dias.")

        self._ensure_notes_page()
        self._filter_by_date(start_date, end_date)
        pending = {invoice.number: invoice for invoice in invoices}
        results = {}

        for _page_number in range(100):
            if cancel_event is not None and cancel_event.is_set():
                break

            for container, access_key in self._portal_rows():
                matched = self._match_pending_invoice(pending, access_key)
                if matched is None:
                    continue
                number, invoice = matched
                result = self._download_from_container(
                    invoice,
                    container,
                    xml_folder,
                    pdf_folder,
                    download_xml,
                    download_pdf,
                    overwrite,
                )
                results[number] = result
                del pending[number]
                if on_result is not None:
                    on_result(result)

            if not pending:
                break
            next_button = self._next_page_control()
            if next_button is None:
                break
            next_button.click()
            self._settle()

        for number, invoice in pending.items():
            results[number] = {
                "number": invoice.number,
                "issue_date": invoice.issue_date,
                "access_key": invoice.access_key,
                "municipality": invoice.municipality,
                "xml": False,
                "pdf": False,
                "xml_path": "",
                "pdf_path": "",
                "status": "Pendente",
                "details": (
                    "Nota não localizada nos resultados do período "
                    f"{start_date:%d/%m/%Y} a {end_date:%d/%m/%Y}."
                ),
                "elapsed": 0.0,
            }
            if on_result is not None:
                on_result(results[number])

        return [results[invoice.number] for invoice in invoices]

    def _portal_rows(self):
        rows = self.page.locator("table.table tbody tr")
        result = []
        for index in range(rows.count()):
            row = rows.nth(index)
            link = row.locator("a[href*='/Notas/Download/NFSe/']")
            if link.count() != 1:
                continue
            href = link.get_attribute("href") or ""
            access_key = href.rstrip("/").split("/")[-1]
            if access_key.isdigit() and len(access_key) == 50:
                result.append((row, access_key))
        return result

    def collect_interval_keys(self, invoices, start_date, end_date, cancel_event=None):
        """Lista as chaves do portal sem acionar os links protegidos por hCaptcha."""
        if end_date - start_date > timedelta(days=29):
            raise PortalAutomationError("O intervalo do portal não pode ultrapassar 30 dias.")

        self._ensure_notes_page()
        self._filter_by_date(start_date, end_date)
        pending = {invoice.number: invoice for invoice in invoices}
        found = {}
        visited_pages = set()

        for _page_number in range(100):
            if cancel_event is not None and cancel_event.is_set():
                break
            access_keys = self._access_keys_from_html(self.page.content())
            page_signature = tuple(access_keys)
            if not page_signature or page_signature in visited_pages:
                break
            visited_pages.add(page_signature)

            for access_key in access_keys:
                matched = self._match_pending_invoice(pending, access_key)
                if matched is None:
                    continue
                number, _invoice = matched
                found[number] = access_key
                del pending[number]
            if not pending:
                break
            next_href = self._next_page_href()
            if not next_href:
                break
            target_url = urljoin(self.page.url, next_href)
            self.page.goto(
                target_url,
                wait_until="domcontentloaded",
                timeout=self.timeout,
            )
            try:
                self.page.locator("table.table tbody tr").first.wait_for(
                    state="attached", timeout=min(self.timeout, 10000)
                )
            except PlaywrightTimeoutError:
                break
            self.page.wait_for_timeout(250)
        return found

    @staticmethod
    def _access_keys_from_html(html):
        """Extrai as chaves sem abrir menus ou acionar endpoints de download."""
        return list(
            dict.fromkeys(
                re.findall(
                    r"/Notas/Download/NFSe/(\d{50})(?:[\"'/?#]|$)",
                    html,
                    flags=re.I,
                )
            )
        )

    def _next_page_href(self):
        links = self.page.locator(
            ".pagination li:not(.disabled) a:has(i.fa-angle-right)"
        )
        if links.count() != 1:
            return ""
        href = (links.first.get_attribute("href") or "").strip()
        if not href or href.lower().startswith("javascript"):
            return ""
        return href

    @classmethod
    def _match_pending_invoice(cls, pending, access_key):
        for number, invoice in pending.items():
            if invoice.access_key and invoice.access_key == access_key:
                return number, invoice
            if cls._key_matches_number(access_key, invoice.number):
                return number, invoice
        return None

    @staticmethod
    def _key_matches_number(access_key, number):
        """Compara o número informado ao campo nNFSe (13 posições) da chave."""
        if len(access_key) != 50 or not access_key.isdigit():
            return False
        key_number = access_key[23:36].lstrip("0")
        requested = re.sub(r"\D", "", str(number)).lstrip("0")
        if not requested:
            return False
        return key_number == requested or key_number.endswith(requested)

    def _download_from_container(
        self,
        invoice,
        container,
        xml_folder,
        pdf_folder,
        download_xml,
        download_pdf,
        overwrite,
    ):
        started = time.monotonic()
        result = {
            "number": invoice.number,
            "issue_date": invoice.issue_date,
            "access_key": invoice.access_key,
            "municipality": invoice.municipality,
            "xml": False,
            "pdf": False,
            "xml_path": "",
            "pdf_path": "",
            "status": "Concluído",
            "details": "",
            "elapsed": 0.0,
        }
        try:
            if download_xml:
                path = Path(xml_folder) / f"NFSe_{self._safe(invoice.number)}.xml"
                result["xml_path"], result["xml"] = self._download_document(
                    container, "xml", path, overwrite
                )
            if download_pdf:
                path = Path(pdf_folder) / f"NFSe_{self._safe(invoice.number)}.pdf"
                result["pdf_path"], result["pdf"] = self._download_document(
                    container, "pdf", path, overwrite
                )
        except Exception as error:
            if is_browser_closed_error(error):
                raise BrowserClosedError(
                    "O navegador foi fechado. A fila de download foi interrompida."
                ) from error
            result["status"] = "Erro"
            result["details"] = str(error)
        finally:
            result["elapsed"] = time.monotonic() - started
        return result

    def _filter_by_date(self, start_date, end_date):
        start = self._first_visible(self.DATE_START_SELECTORS)
        end = self._first_visible(self.DATE_END_SELECTORS)

        date_inputs = self.page.locator("input[type='date']")
        if start is None and date_inputs.count() >= 2:
            start = date_inputs.nth(0)
        if end is None and date_inputs.count() >= 2:
            end = date_inputs.nth(1)

        if start is None or end is None:
            self._open_search_panel()
            start = start or self._first_visible(self.DATE_START_SELECTORS)
            end = end or self._first_visible(self.DATE_END_SELECTORS)

        if start is None or end is None:
            self.browser.screenshot("filtro_datas_nao_encontrado.png")
            raise PortalAutomationError(
                "Não foi possível localizar os campos de data do portal. "
                "Uma captura foi salva em reports/filtro_datas_nao_encontrado.png."
            )

        self._fill_date(start, start_date)
        self._fill_date(end, end_date)

        form = start.locator("xpath=ancestor::form[1]")
        button = None
        if form.count() == 1:
            button = self._text_control_in(
                form,
                re.compile(r"^(pesquisar|buscar|consultar|filtrar)$", re.I),
            )
        if button is None:
            button = self._text_control(
                re.compile(r"^(pesquisar|buscar|consultar|filtrar)$", re.I)
            )
        if button is not None:
            button.click()
        else:
            end.press("Enter")
        self._settle()

    @staticmethod
    def _fill_date(locator, value):
        input_type = (locator.get_attribute("type") or "").lower()
        formatted = value.isoformat() if input_type == "date" else value.strftime("%d/%m/%Y")
        locator.fill(formatted)

    def _ensure_notes_page(self):
        if "/Notas/Emitidas" not in self.page.url:
            self.page.goto(self.NOTES_URL, wait_until="domcontentloaded")
        if "/Login" in self.page.url:
            raise PortalAutomationError("A sessão do portal expirou. Faça login novamente.")

    def _find_invoice(self, invoice):
        query = invoice.access_key or invoice.number
        search = self._first_visible(self.SEARCH_SELECTORS)
        if search is None:
            self._open_search_panel()
            search = self._first_visible(self.SEARCH_SELECTORS)
        if search is not None:
            search.fill(query)
            button = self._text_control(re.compile(r"^(pesquisar|buscar|consultar)$", re.I))
            if button is not None:
                button.click()
            else:
                search.press("Enter")
            self._settle()

        container = self._locate_result(invoice)
        if container is not None:
            return container

        for _page_number in range(100):
            next_button = self._next_page_control()
            if next_button is None:
                break
            next_button.click()
            self._settle()
            container = self._locate_result(invoice)
            if container is not None:
                return container

        raise PortalAutomationError(
            f"NFS-e {invoice.number} não encontrada entre as notas emitidas."
        )

    def _locate_result(self, invoice):
        needles = [value for value in (invoice.number, invoice.access_key) if value]
        for selector in self.RESULT_CONTAINERS:
            candidates = self.page.locator(selector)
            for index in range(candidates.count()):
                candidate = candidates.nth(index)
                try:
                    text = candidate.inner_text(timeout=1000)
                except Exception:
                    continue
                if any(self._contains_identifier(text, needle) for needle in needles):
                    return candidate
        return None

    def _download_document(self, container, kind, destination, overwrite):
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.exists() and not overwrite:
            return str(destination.resolve()), True

        control = self._document_control(container, kind, only_visible=True)
        if control is None:
            self._open_actions(container)
            control = self._document_control(container, kind, only_visible=True)

        if control is None:
            label = "XML" if kind == "xml" else "DANFSe/PDF"
            raise PortalAutomationError(f"Ação de download {label} não encontrada.")

        try:
            with self.page.expect_download(timeout=self.timeout) as download_info:
                control.click()
            download_info.value.save_as(str(destination))
        except PlaywrightTimeoutError as error:
            raise PortalAutomationError(
                f"O portal não iniciou o download de {kind.upper()}."
            ) from error

        return str(destination.resolve()), destination.exists()

    def _document_control(self, root, kind, only_visible=False):
        pattern = (
            re.compile(r"(download|baixar).*xml|xml.*(download|baixar)", re.I)
            if kind == "xml"
            else re.compile(r"(download|baixar).*(danfse|pdf)|(danfse|pdf).*(download|baixar)", re.I)
        )
        controls = root.locator("a, button, input, [role='button'], [role='menuitem']")
        for index in range(controls.count()):
            control = controls.nth(index)
            if only_visible and not control.is_visible():
                continue
            label = " ".join(
                filter(
                    None,
                    (
                        control.inner_text(timeout=500).strip(),
                        control.get_attribute("title") or "",
                        control.get_attribute("aria-label") or "",
                        control.get_attribute("data-bs-original-title") or "",
                        control.get_attribute("data-original-title") or "",
                        control.get_attribute("href") or "",
                    ),
                )
            )
            if pattern.search(label):
                return control
        return None

    def _open_actions(self, container):
        exact_trigger = container.locator("a.icone-trigger")
        if exact_trigger.count() == 1 and exact_trigger.is_visible():
            exact_trigger.click()
            self.page.wait_for_timeout(200)
            return

        controls = container.locator("button, a, [role='button']")
        for index in range(controls.count()):
            control = controls.nth(index)
            label = " ".join(
                (
                    control.inner_text(timeout=500).strip(),
                    control.get_attribute("title") or "",
                    control.get_attribute("aria-label") or "",
                    control.get_attribute("data-bs-original-title") or "",
                    control.get_attribute("class") or "",
                )
            )
            if re.search(r"aç(ão|ões)|acoes|actions|menu|dropdown-toggle", label, re.I):
                control.click()
                self.page.wait_for_timeout(300)
                return
        raise PortalAutomationError("Menu de ações da NFS-e não encontrado.")

    def _open_search_panel(self):
        control = self._text_control(re.compile(r"pesquisa|pesquisar|filtros?", re.I))
        if control is not None:
            try:
                control.click()
                self.page.wait_for_timeout(300)
            except Exception:
                pass

    def _next_page_control(self):
        pagination_links = self.page.locator(
            ".pagination li:not(.disabled) a"
        )
        for index in range(pagination_links.count()):
            control = pagination_links.nth(index)
            if control.locator("i.fa-angle-right").count() == 1:
                return control

        controls = self.page.locator("a, button, [role='button']")
        for index in range(controls.count()):
            control = controls.nth(index)
            if not control.is_visible() or not control.is_enabled():
                continue
            label = " ".join(
                (
                    control.inner_text(timeout=500).strip(),
                    control.get_attribute("aria-label") or "",
                    control.get_attribute("title") or "",
                    control.get_attribute("data-original-title") or "",
                    control.get_attribute("rel") or "",
                )
            )
            if re.search(r"^(próxim[oa]|proxim[oa]|next|seguinte|»|›)$", label.strip(), re.I):
                if control.get_attribute("aria-disabled") != "true":
                    return control
        return None

    def _first_visible(self, selectors):
        for selector in selectors:
            locator = self.page.locator(selector)
            for index in range(locator.count()):
                candidate = locator.nth(index)
                if candidate.is_visible():
                    return candidate
        return None

    def _text_control(self, pattern):
        return self._text_control_in(self.page, pattern)

    @staticmethod
    def _text_control_in(root, pattern):
        controls = root.locator("button, input[type='submit'], a")
        for index in range(controls.count()):
            control = controls.nth(index)
            label = (
                control.inner_text(timeout=500).strip()
                or control.get_attribute("value")
                or ""
            )
            if control.is_visible() and pattern.search(label):
                return control
        return None

    def _settle(self):
        try:
            self.page.wait_for_load_state("networkidle", timeout=5000)
        except PlaywrightTimeoutError:
            self.page.wait_for_timeout(700)

    @staticmethod
    def _contains_identifier(text, identifier):
        text = re.sub(r"\s+", "", text)
        identifier = re.sub(r"\s+", "", identifier)
        if identifier.isdigit():
            return re.search(rf"(?<!\d){re.escape(identifier)}(?!\d)", text) is not None
        return identifier.lower() in text.lower()

    @staticmethod
    def _safe(value):
        return re.sub(r"[^A-Za-z0-9_.-]+", "_", value).strip("_")
