from pathlib import Path

from PySide6.QtCore import QObject, Signal

from app.automation.nfse.municipal_issue_worker import MunicipalIssueWorker


class IssueController(QObject):
    imported = Signal(list, str)
    login_required = Signal(str)
    progress = Signal(int, int, str)
    item_completed = Signal(dict)
    log = Signal(str, str)
    failed = Signal(str)
    completed = Signal()
    cancelled = Signal()
    running_changed = Signal(bool)

    def __init__(self, container):
        super().__init__()
        self.container = container
        self.worker = None
        self.requests = []
        self.source_file = ""

    @property
    def logger(self):
        return self.container.logger

    def import_spreadsheet(self, file_path):
        self.requests = self.container.service_invoice_import.load(file_path)
        self.source_file = str(Path(file_path).resolve())
        for request in self.requests:
            self.container.service_invoice_repository.upsert_from_request(
                request,
                self.source_file,
            )
        self.imported.emit(self.requests, self.source_file)
        return self.requests

    def start_municipal_portal(self):
        if self.is_running():
            raise RuntimeError("Já existe uma fila de emissão em execução.")
        if not self.requests:
            raise ValueError("Importe uma planilha de emissão antes de iniciar.")

        config = self.container.config
        options = {
            "timeout": int(config.get("timeout", 40000)),
            "login_timeout": int(config.get("login_timeout", 300000)),
            "browser_channel": config.get("browser_channel", "msedge"),
            "municipal_issue_url": config.get(
                "municipal_issue_url",
                MunicipalIssueWorker.DEFAULT_URL,
            ),
        }
        self.worker = MunicipalIssueWorker(self.requests, options, self)
        self.worker.login_required.connect(self.login_required)
        self.worker.progress.connect(self.progress)
        self.worker.item_completed.connect(self._on_item_completed)
        self.worker.log.connect(self._on_log)
        self.worker.failed.connect(self._on_failed)
        self.worker.completed.connect(self.completed)
        self.worker.cancelled.connect(self.cancelled)
        self.worker.finished.connect(lambda: self.running_changed.emit(False))
        self.running_changed.emit(True)
        self.worker.start()

    def start_national_webservice(self):
        raise NotImplementedError(
            "A emissão pelo WebService Nacional será habilitada na próxima fase, "
            "após validar certificado, leiaute DPS e autorização do prestador."
        )

    def cancel(self):
        if self.is_running():
            self.worker.cancel()

    def is_running(self):
        return self.worker is not None and self.worker.isRunning()

    def _on_log(self, level, message):
        method = getattr(self.logger, level.lower(), self.logger.info)
        method(message)
        self.log.emit(level, message)

    def _on_failed(self, message):
        self.logger.error(message)
        self.failed.emit(message)

    def _on_item_completed(self, result):
        customer_invoice = result.get("customer_invoice", "")
        request = next(
            (
                item
                for item in self.requests
                if item.customer_invoice == str(customer_invoice)
            ),
            None,
        )
        if request is not None:
            self.container.service_invoice_repository.update_issue_result(
                request,
                result,
            )
        status = result.get("status", "")
        details = result.get("details", "")
        nfse_number = result.get("nfse_number", "")
        if status == "Emitida":
            suffix = f" NFS-e {nfse_number}." if nfse_number else ""
            self.logger.info(f"NF cliente {customer_invoice}: Emitida.{suffix}")
        else:
            self.logger.error(f"NF cliente {customer_invoice}: {status} - {details}")
        self.item_completed.emit(result)
