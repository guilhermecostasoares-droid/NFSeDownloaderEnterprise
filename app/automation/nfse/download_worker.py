from threading import Event

from PySide6.QtCore import QThread, Signal

from app.automation.browser.browser_service import BrowserService
from app.automation.browser.browser_session import BrowserSession
from app.automation.browser.playwright_manager import PlaywrightManager
from app.automation.nfse.download_service import (
    BrowserClosedError,
    NFSeDownloadService,
    is_browser_closed_error,
)
from app.automation.nfse.invoice_utils import build_date_intervals


class DownloadWorker(QThread):
    login_required = Signal(str)
    progress = Signal(int, int, str)
    item_completed = Signal(dict)
    log = Signal(str, str)
    failed = Signal(str)
    completed = Signal()
    cancelled = Signal()

    def __init__(self, invoices, options, parent=None):
        super().__init__(parent)
        self.invoices = list(invoices)
        self.options = dict(options)
        self.cancel_event = Event()

    def cancel(self):
        self.cancel_event.set()

    def run(self):
        manager = PlaywrightManager()
        session = None
        try:
            self.log.emit("INFO", "Abrindo o navegador do portal nacional.")
            manager.start(
                headless=False,
                channel=self.options.get("browser_channel", "msedge"),
            )
            self.log.emit(
                "INFO",
                f"Navegador iniciado: {manager.channel_used}.",
            )
            session = BrowserSession(
                manager.get_browser(),
                self.options["download_folder"],
            )
            session.create()
            automation = NFSeDownloadService(
                BrowserService(session),
                timeout=self.options.get("timeout", 30000),
            )
            automation.wait_for_login(
                self.cancel_event,
                callback=self.login_required.emit,
                timeout=self.options.get("login_timeout", 300000),
            )
            self.log.emit("SUCCESS", "Login confirmado. Iniciando a fila.")

            total = len(self.invoices)
            position = 0
            for start_date, end_date, interval_invoices in build_date_intervals(self.invoices):
                if self.cancel_event.is_set():
                    self.log.emit("WARNING", "Fila cancelada pelo usuário.")
                    break

                self.log.emit(
                    "INFO",
                    "Consultando período "
                    f"{start_date:%d/%m/%Y} a {end_date:%d/%m/%Y} "
                    f"({len(interval_invoices)} nota(s)).",
                )

                def report_result(result):
                    nonlocal position
                    position += 1
                    self.item_completed.emit(result)
                    level = {
                        "Concluído": "SUCCESS",
                        "Pendente": "WARNING",
                    }.get(result["status"], "ERROR")
                    message = (
                        f"NFS-e {result['number']}: {result['status']}"
                        + (f" — {result['details']}" if result["details"] else "")
                    )
                    self.log.emit(level, message)
                    self.progress.emit(position, total, result["number"])

                automation.download_interval(
                    invoices=interval_invoices,
                    start_date=start_date,
                    end_date=end_date,
                    xml_folder=self.options["xml_folder"],
                    pdf_folder=self.options["pdf_folder"],
                    download_xml=self.options.get("download_xml", True),
                    download_pdf=self.options.get("download_pdf", True),
                    overwrite=self.options.get("overwrite", False),
                    cancel_event=self.cancel_event,
                    on_result=report_result,
                )

            if self.cancel_event.is_set():
                self.cancelled.emit()
            else:
                self.completed.emit()
        except BrowserClosedError as error:
            self.log.emit("WARNING", str(error))
            self.cancelled.emit()
        except Exception as error:
            if self.cancel_event.is_set() or is_browser_closed_error(error):
                if is_browser_closed_error(error):
                    self.log.emit(
                        "WARNING",
                        "O navegador foi fechado. A fila de download foi interrompida.",
                    )
                self.cancelled.emit()
            else:
                self.failed.emit(str(error))
        finally:
            if session is not None:
                session.close()
            manager.stop()

