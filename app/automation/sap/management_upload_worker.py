from pathlib import Path
from threading import Event

from PySide6.QtCore import QThread, Signal

from app.automation.browser.browser_session import BrowserSession
from app.automation.browser.playwright_manager import PlaywrightManager
from app.automation.sap.upload_service import SapUploadItem, SapUploadService


class ManagementUploadWorker(QThread):
    login_required = Signal(str)
    progress = Signal(int, int, str)
    item_completed = Signal(dict)
    log = Signal(str, str)
    completed = Signal(dict)
    failed = Signal(str)
    cancelled = Signal()

    def __init__(self, records, options, action, parent=None):
        super().__init__(parent)
        self.records = list(records)
        self.options = dict(options)
        self.action = action
        self.cancel_event = Event()

    def cancel(self):
        self.cancel_event.set()

    def run(self):
        manager = PlaywrightManager()
        session = None
        stats = {
            "action": self.action,
            "processed": 0,
            "updated": 0,
            "uploaded": 0,
            "errors": 0,
            "skipped": 0,
        }
        try:
            manager.start(
                headless=False,
                channel=self.options.get("browser_channel", "msedge"),
            )
            session = BrowserSession(manager.get_browser(), self.options["download_folder"])
            session.create()
            sap = SapUploadService(
                session.page,
                url=self.options.get("sap_portal_url"),
                timeout=self.options.get("timeout", 30000),
                cancel_event=self.cancel_event,
                on_log=self.log.emit,
                filter_start_date=self.options.get("filter_start_date"),
                filter_end_date=self.options.get("filter_end_date"),
            )
            self.log.emit("INFO", "Abrindo Portal Logistica para gestao de uploads.")
            sap.wait_for_login(
                callback=self.login_required.emit,
                timeout=self.options.get("login_timeout", 300000),
            )
            self.log.emit(
                "INFO",
                "Aguardando a tela Portal CTe e NFSe com a aba Anexar NFS-e ativa.",
            )
            sap.wait_for_nfse_attach_screen()

            total = len(self.records)
            for index, record in enumerate(self.records, start=1):
                if self.cancel_event.is_set():
                    break
                result = self._process_record(sap, record)
                stats["processed"] += 1
                if result["status"] == "Erro":
                    stats["errors"] += 1
                elif result["status"] == "Ignorado":
                    stats["skipped"] += 1
                else:
                    stats["updated"] += 1
                    if result["upload_status"] == "Sim":
                        stats["uploaded"] += 1
                self.item_completed.emit(result)
                self.progress.emit(index, total, record.customer_invoice or record.nfse_number)

            if self.cancel_event.is_set():
                self.cancelled.emit()
            else:
                self.completed.emit(stats)
        except Exception as error:
            if self.cancel_event.is_set():
                self.cancelled.emit()
            else:
                self.failed.emit(str(error))
        finally:
            if session is not None:
                session.close()
            manager.stop()

    def _process_record(self, sap, record):
        base = {
            "id": record.id,
            "customer_invoice": record.customer_invoice,
            "nfse_number": record.nfse_number,
            "upload_status": record.upload_status,
            "status": "",
            "details": "",
        }
        try:
            self._validate_lookup(record)
            if self.action == "upload":
                skip_reason = self._upload_skip_reason(record)
                if skip_reason:
                    base["status"] = (
                        "Ignorado"
                        if str(record.upload_status or "").strip().lower() == "sim"
                        else "Erro"
                    )
                    if base["status"] == "Erro":
                        base["upload_status"] = "Erro"
                    base["details"] = skip_reason
                    return base
                sap.upload(
                    SapUploadItem(
                        number=record.nfse_number,
                        customer_invoice=record.customer_invoice,
                        customer_invoice_issue_date=record.customer_invoice_issue_date,
                        xml_path=record.xml_path,
                        pdf_path=record.pdf_path,
                    )
                )
                base["upload_status"] = "Sim"
                base["status"] = "Concluido"
                base["details"] = "Upload confirmado no Portal Logistica."
                return base

            status = sap.check_upload_status(
                record.customer_invoice,
                record.customer_invoice_issue_date,
            )
            base["upload_status"] = self._sap_status_label(status)
            base["status"] = "Concluido"
            base["details"] = f"Status consultado no Portal Logistica: {base['upload_status']}."
            return base
        except Exception as error:
            base["status"] = "Erro"
            base["upload_status"] = "Erro"
            base["details"] = str(error)
            return base

    @staticmethod
    def _validate_lookup(record):
        if not record.customer_invoice:
            raise ValueError("NF cliente ausente.")
        if record.customer_invoice_issue_date is None:
            raise ValueError("Data de emissao da NF cliente ausente.")

    @staticmethod
    def _upload_skip_reason(record):
        if str(record.upload_status or "").strip().lower() == "sim":
            return "Upload ja marcado como realizado na gestao."
        missing = [
            path
            for path in (record.xml_path, record.pdf_path)
            if not path or not Path(path).is_file()
        ]
        if missing:
            return "Arquivo XML/PDF ausente para upload: " + ", ".join(map(str, missing))
        return ""

    @staticmethod
    def _sap_status_label(status):
        return {
            "uploaded": "Sim",
            "pending": "Pendente",
            "unknown": "Indefinido",
        }.get(status, "Indefinido")
