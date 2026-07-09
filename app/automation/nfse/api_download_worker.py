import logging
import time
from pathlib import Path
from threading import Event

from PySide6.QtCore import QThread, Signal

from app.automation.browser.browser_service import BrowserService
from app.automation.browser.browser_session import BrowserSession
from app.automation.browser.playwright_manager import PlaywrightManager
from app.automation.nfse.adn_api_service import AdnApiClient, AdnApiError, PfxCertificate
from app.automation.nfse.download_service import NFSeDownloadService
from app.automation.nfse.invoice_utils import (
    build_date_intervals,
    find_invoice,
    safe_filename,
    xml_identity,
)
from app.automation.sap.upload_service import SapUploadItem, SapUploadService

_logger = logging.getLogger(__name__)


class ApiDownloadWorker(QThread):
    login_required = Signal(str)
    progress = Signal(int, int, str)
    item_completed = Signal(dict)
    log = Signal(str, str)
    failed = Signal(str)
    completed = Signal()
    cancelled = Signal()
    checkpoint = Signal(int)

    def __init__(self, invoices, options, certificate_path, certificate_password, parent=None):
        super().__init__(parent)
        self.invoices = list(invoices)
        self.options = dict(options)
        self.certificate_path = certificate_path
        self.certificate_password = certificate_password
        self.cancel_event = Event()
        self._sap_page = None
        self._sap_service = None
        self._sap_filter_range = self._customer_invoice_date_range()

    def cancel(self):
        self.cancel_event.set()

    def _customer_invoice_date_range(self):
        dates = [
            invoice.customer_invoice_issue_date
            for invoice in self.invoices
            if invoice.customer_invoice_issue_date is not None
        ]
        if not dates:
            return None
        return min(dates), max(dates)

    def run(self):
        client = None
        manager = PlaywrightManager()
        session = None
        try:
            self.log.emit("INFO", "Abrindo o certificado digital A1.")
            with PfxCertificate(
                self.certificate_path, self.certificate_password
            ) as certificate:
                self.certificate_password = ""
                client = AdnApiClient(
                    certificate.cert_files,
                    timeout=max(30, int(self.options.get("timeout", 60000)) // 1000),
                    cancel_event=self.cancel_event,
                    on_wait=lambda message: self.log.emit("WARNING", message),
                    minimum_interval=float(self.options.get("api_interval", 1.0)),
                )
                self.log.emit(
                    "SUCCESS", "Certificado validado. Abrindo a listagem do portal."
                )
                manager.start(
                    headless=False,
                    channel=self.options.get("browser_channel", "msedge"),
                )
                session = BrowserSession(manager.get_browser(), self.options["download_folder"])
                session.create()
                portal = NFSeDownloadService(
                    BrowserService(session),
                    timeout=self.options.get("timeout", 30000),
                )
                portal.wait_for_login(
                    self.cancel_event,
                    callback=self.login_required.emit,
                    timeout=self.options.get("login_timeout", 300000),
                )
                self.log.emit(
                    "SUCCESS", "Login confirmado. Coletando as chaves sem iniciar downloads."
                )
                self._synchronize(client, portal, session)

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
            self.certificate_password = ""
            if client is not None:
                client.close()
            keep_browser_open = bool(self.options.get("upload_to_portal", False))
            if keep_browser_open:
                self.log.emit(
                    "INFO",
                    "Mantendo o Edge aberto para preservar a sessao do Portal Logistica.",
                )
            else:
                if self._sap_page is not None:
                    try:
                        self._sap_page.close()
                    except Exception as error:
                        _logger.debug("Falha ao fechar pagina SAP: %s", error)
                if session is not None:
                    session.close()
                manager.stop()

    def _synchronize(self, client, portal, session):
        pending = list(self.invoices)
        total = len(pending)
        completed_count = 0
        results = []

        cache_folder = Path(self.options["cache_folder"])
        cache_folder.mkdir(parents=True, exist_ok=True)

        for invoice in list(pending):
            if self.cancel_event.is_set():
                break
            result = self._existing_files_result(invoice)
            if result is None:
                continue
            self._upload_result_if_ready(session, result)
            results.append(result)
            pending.remove(invoice)
            completed_count += 1
            self._report(result, completed_count, total)

        for cached_path in cache_folder.glob("*.xml"):
            if self.cancel_event.is_set() or not pending:
                break
            try:
                cached_xml = cached_path.read_bytes()
                identity = xml_identity(cached_xml)
            except OSError:
                continue
            if identity is None:
                continue
            invoice = find_invoice(pending, identity)
            if invoice is None:
                continue
            result = self._save_invoice(client, invoice, identity, cached_xml)
            self._upload_result_if_ready(session, result)
            results.append(result)
            pending.remove(invoice)
            completed_count += 1
            self._report(result, completed_count, total)

        for start_date, end_date, interval in build_date_intervals(pending):
            if self.cancel_event.is_set():
                break
            self.log.emit(
                "INFO",
                f"Listando {start_date:%d/%m/%Y} a {end_date:%d/%m/%Y} no portal.",
            )
            keys = portal.collect_interval_keys(
                interval, start_date, end_date, self.cancel_event
            )
            for invoice in list(interval):
                if self.cancel_event.is_set():
                    break
                access_key = keys.get(invoice.number)
                if not access_key:
                    continue
                try:
                    xml_content = client.get_nfse(access_key)
                    identity = xml_identity(xml_content) or {
                        "number": invoice.number,
                        "access_key": access_key,
                        "issue_date": invoice.issue_date,
                    }
                    identity["access_key"] = access_key
                    cache_path = cache_folder / f"{access_key}.xml"
                    if not cache_path.exists() or self.options.get("overwrite", False):
                        cache_path.write_bytes(xml_content)
                    result = self._save_invoice(client, invoice, identity, xml_content)
                except Exception as error:
                    result = self._base_result(invoice)
                    result["access_key"] = access_key
                    result["status"] = "Erro"
                    result["details"] = str(error)
                self._upload_result_if_ready(session, result)
                results.append(result)
                pending.remove(invoice)
                completed_count += 1
                self._report(result, completed_count, total)

        if self.cancel_event.is_set():
            return results

        for invoice in pending:
            completed_count += 1
            result = self._pending_result(invoice)
            results.append(result)
            self._report(result, completed_count, total)
        return results

    def _upload_result_if_ready(self, session, result):
        if not self.options.get("upload_to_portal", False):
            return
        if self.cancel_event.is_set():
            return
        if not (
            result.get("xml")
            and result.get("pdf")
            and result.get("customer_invoice")
            and result.get("customer_invoice_issue_date")
            and result.get("xml_path")
            and result.get("pdf_path")
        ):
            return

        started = time.monotonic()
        try:
            sap = self._ensure_sap_service(session)
            sap.upload(
                SapUploadItem(
                    number=result["number"],
                    customer_invoice=result["customer_invoice"],
                    customer_invoice_issue_date=result["customer_invoice_issue_date"],
                    xml_path=result["xml_path"],
                    pdf_path=result["pdf_path"],
                )
            )
            result["upload"] = True
            result["upload_status"] = "Sim"
            result["status"] = "Concluído"
            result["details"] = (
                "XML e PDF baixados pela API oficial e anexados no Portal Logística."
            )
        except Exception as error:
            result["upload"] = False
            result["upload_status"] = "Erro"
            result["status"] = "Erro"
            result["details"] = f"Download concluído; falha no upload SAP: {error}"
        result["elapsed"] = result.get("elapsed", 0.0) + time.monotonic() - started

    def _ensure_sap_service(self, session):
        if self._sap_service is not None:
            return self._sap_service

        self._sap_page = session.context.new_page()
        self._sap_service = SapUploadService(
            self._sap_page,
            url=self.options.get("sap_portal_url"),
            timeout=self.options.get("timeout", 30000),
            cancel_event=self.cancel_event,
            on_log=self.log.emit,
            filter_start_date=self._sap_filter_range[0] if self._sap_filter_range else None,
            filter_end_date=self._sap_filter_range[1] if self._sap_filter_range else None,
        )
        self.log.emit(
            "INFO",
            "Abrindo Portal Logística para anexar a NFS-e baixada.",
        )
        self._sap_service.wait_for_login(
            callback=self.login_required.emit,
            timeout=self.options.get("login_timeout", 300000),
        )
        return self._sap_service

    def _upload_to_sap(self, session, results):
        uploadable = [
            result
            for result in results
            if result.get("xml")
            and result.get("pdf")
            and result.get("customer_invoice")
            and result.get("customer_invoice_issue_date")
            and result.get("xml_path")
            and result.get("pdf_path")
        ]
        if not uploadable:
            self.log.emit("WARNING", "Nenhuma NFS-e pronta para upload no Portal Logística.")
            return

        sap_page = session.context.new_page()
        try:
            sap = SapUploadService(
                sap_page,
                url=self.options.get("sap_portal_url"),
                timeout=self.options.get("timeout", 30000),
                cancel_event=self.cancel_event,
                on_log=self.log.emit,
                filter_start_date=self._sap_filter_range[0] if self._sap_filter_range else None,
                filter_end_date=self._sap_filter_range[1] if self._sap_filter_range else None,
            )
            self.log.emit("INFO", "Abrindo Portal Logística para anexar XML e PDF.")
            sap.wait_for_login(
                callback=self.login_required.emit,
                timeout=self.options.get("login_timeout", 300000),
            )

            for index, result in enumerate(uploadable, start=1):
                if self.cancel_event.is_set():
                    break
                started = time.monotonic()
                try:
                    sap.upload(
                        SapUploadItem(
                            number=result["number"],
                            customer_invoice=result["customer_invoice"],
                            customer_invoice_issue_date=result["customer_invoice_issue_date"],
                            xml_path=result["xml_path"],
                            pdf_path=result["pdf_path"],
                        )
                    )
                    result["upload"] = True
                    result["upload_status"] = "Sim"
                    result["status"] = "Concluído"
                    result["details"] = (
                        "XML e PDF baixados pela API oficial e anexados no Portal Logística."
                    )
                except Exception as error:
                    result["upload"] = False
                    result["upload_status"] = "Erro"
                    result["status"] = "Erro"
                    result["details"] = f"Download concluído; falha no upload SAP: {error}"
                result["elapsed"] = result.get("elapsed", 0.0) + time.monotonic() - started
                self._report(result, index, len(uploadable))
        finally:
            sap_page.close()

    def _save_invoice(self, client, invoice, identity, xml_content):
        started = time.monotonic()
        xml_folder = Path(self.options["xml_folder"])
        pdf_folder = Path(self.options["pdf_folder"])
        xml_folder.mkdir(parents=True, exist_ok=True)
        pdf_folder.mkdir(parents=True, exist_ok=True)
        filename = safe_filename(invoice.number)
        xml_path = xml_folder / f"NFSe_{filename}.xml"
        pdf_path = pdf_folder / f"DANFSe_{filename}.pdf"
        overwrite = bool(self.options.get("overwrite", False))
        result = self._base_result(invoice)
        result["access_key"] = identity["access_key"]

        try:
            if self.options.get("download_xml", True):
                if overwrite or not xml_path.exists():
                    xml_path.write_bytes(xml_content)
                result["xml"] = xml_path.exists() and xml_path.stat().st_size > 0
                result["xml_path"] = str(xml_path) if result["xml"] else ""

            if self.options.get("download_pdf", True):
                if not identity["access_key"]:
                    raise AdnApiError("O XML nao contem a chave de acesso da NFS-e.")
                if overwrite or not pdf_path.exists():
                    pdf_path.write_bytes(client.get_pdf(identity["access_key"]))
                result["pdf"] = pdf_path.exists() and pdf_path.stat().st_size > 0
                result["pdf_path"] = str(pdf_path) if result["pdf"] else ""

            requested_ok = (
                not self.options.get("download_xml", True) or result["xml"]
            ) and (not self.options.get("download_pdf", True) or result["pdf"])
            if requested_ok and self.options.get("upload_to_portal", False):
                result["status"] = "Upload pendente"
                result["upload_status"] = "Pendente"
                result["details"] = (
                    "Arquivos obtidos pela API oficial do ADN. "
                    "Aguardando anexo no Portal Logística."
                )
            else:
                result["status"] = "Concluído" if requested_ok else "Erro"
                result["upload_status"] = "—"
                result["details"] = "Arquivos obtidos pela API oficial do ADN."
        except Exception as error:
            result["status"] = "Erro"
            result["upload_status"] = "—"
            result["details"] = str(error)
        result["elapsed"] = time.monotonic() - started
        return result

    def _existing_files_result(self, invoice):
        if self.options.get("overwrite", False):
            return None
        xml_path, pdf_path = self._expected_output_paths(invoice)
        has_xml = xml_path.exists() and xml_path.stat().st_size > 0
        has_pdf = pdf_path.exists() and pdf_path.stat().st_size > 0
        if not (has_xml and has_pdf):
            return None

        result = self._base_result(invoice)
        result["xml"] = True
        result["pdf"] = True
        result["xml_path"] = str(xml_path)
        result["pdf_path"] = str(pdf_path)
        if self.options.get("upload_to_portal", False):
            result["status"] = "Upload pendente"
            result["upload_status"] = "Pendente"
            result["details"] = (
                "XML e PDF ja existiam nas pastas configuradas. "
                "Pulando download e seguindo para upload no Portal Logistica."
            )
        else:
            result["status"] = "Concluído"
            result["upload_status"] = "—"
            result["details"] = "XML e PDF ja existiam nas pastas configuradas."
        result["elapsed"] = 0.0
        return result

    def _expected_output_paths(self, invoice):
        xml_folder = Path(self.options["xml_folder"])
        pdf_folder = Path(self.options["pdf_folder"])
        filename = safe_filename(invoice.number)
        return xml_folder / f"NFSe_{filename}.xml", pdf_folder / f"DANFSe_{filename}.pdf"

    def _report(self, result, current, total):
        self.item_completed.emit(result)
        level = {"Concluído": "SUCCESS", "Pendente": "WARNING", "Upload pendente": "WARNING"}.get(
            result["status"], "ERROR"
        )
        self.log.emit(
            level,
            f"NFS-e {result['number']}: {result['status']} - {result['details']}",
        )
        self.progress.emit(current, total, result["number"])

    @staticmethod
    def _base_result(invoice):
        return {
            "number": invoice.number,
            "issue_date": invoice.issue_date,
            "municipality": invoice.municipality,
            "access_key": invoice.access_key,
            "customer_invoice": invoice.customer_invoice,
            "customer_invoice_issue_date": invoice.customer_invoice_issue_date,
            "xml": False,
            "pdf": False,
            "upload": False,
            "xml_path": "",
            "pdf_path": "",
            "upload_status": "—",
            "status": "Pendente",
            "details": "",
            "elapsed": 0.0,
        }

    @classmethod
    def _pending_result(cls, invoice):
        result = cls._base_result(invoice)
        result["details"] = (
            "NFS-e nao localizada nos documentos disponibilizados para este certificado."
        )
        return result
