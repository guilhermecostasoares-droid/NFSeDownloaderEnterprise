from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from app.automation.nfse.api_download_worker import ApiDownloadWorker
from app.models import Download
from app.services.download_validation import validate_download_start


class DownloadController(QObject):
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
        self.invoices = []
        self.source_file = ""

    @property
    def logger(self):
        return self.container.logger

    @property
    def event_bus(self):
        return self.container.event_bus

    def import_spreadsheet(self, file_path):
        self.invoices = self.container.spreadsheet_import.load(file_path)
        self.source_file = str(Path(file_path).resolve())
        self.imported.emit(self.invoices, self.source_file)
        return self.invoices

    def load_invoices(self, invoices, source_file=""):
        self.invoices = list(invoices)
        self.source_file = source_file
        return self.invoices

    def start(
        self,
        certificate_path,
        certificate_password,
        download_xml=True,
        download_pdf=True,
        upload_to_portal=False,
        overwrite=False,
        reset_nsu=False,
    ):
        validate_download_start(
            self.invoices,
            certificate_path=certificate_path,
            certificate_password=certificate_password,
            download_xml=download_xml,
            download_pdf=download_pdf,
            upload_to_portal=upload_to_portal,
            is_running=self.is_running(),
        )

        config = self.container.config
        root = Path(config.get("download_folder", "downloads")).resolve()
        options = {
            "download_folder": str(root),
            "xml_folder": str(Path(config.get("xml_folder", root / "xml")).resolve()),
            "pdf_folder": str(Path(config.get("pdf_folder", root / "pdf")).resolve()),
            "cache_folder": str((root / ".adn_xml_cache").resolve()),
            "download_xml": download_xml,
            "download_pdf": download_pdf,
            "upload_to_portal": upload_to_portal,
            "overwrite": overwrite,
            "timeout": int(config.get("timeout", 30000)),
            "login_timeout": int(config.get("login_timeout", 300000)),
            "browser_channel": config.get("browser_channel", "msedge"),
            "sap_portal_url": config.get(
                "sap_portal_url",
                "https://portallogistica.arcelormittal.com.br/sap/bc/ui5_ui5/"
                "SAP/ZBMTM_COLL_PORT/index.html?sap-client=310&sap-language=PT",
            ),
            "last_nsu": 0 if reset_nsu else int(config.get("adn_last_nsu", 0)),
            "api_interval": float(config.get("api_interval", 1.0)),
        }

        config.set("certificate_path", str(Path(certificate_path).resolve()))
        self.worker = ApiDownloadWorker(
            self.invoices,
            options,
            certificate_path,
            certificate_password,
            self,
        )
        self.worker.login_required.connect(self.login_required)
        self.worker.progress.connect(self.progress)
        self.worker.item_completed.connect(self._save_result)
        self.worker.log.connect(self._on_log)
        self.worker.failed.connect(self._on_failed)
        self.worker.completed.connect(self._on_completed)
        self.worker.cancelled.connect(self.cancelled)
        self.worker.checkpoint.connect(self._save_checkpoint)
        self.worker.finished.connect(lambda: self.running_changed.emit(False))
        self.running_changed.emit(True)
        self.worker.start()

    def cancel(self):
        if self.is_running():
            self.worker.cancel()

    def is_running(self):
        return self.worker is not None and self.worker.isRunning()

    def history(self, filters=None, limit=500):
        filters = dict(filters or {})
        if not any(str(value or "").strip() for value in filters.values()):
            return []
        return self.container.download_repository.filter_records(filters, limit=limit)

    def _save_result(self, result):
        record = Download(
            municipio=result.get("municipality", ""),
            xml=result.get("xml", False),
            pdf=result.get("pdf", False),
            upload=result.get("upload", False),
            status=result.get("status", "Erro"),
            tempo=result.get("elapsed", 0.0),
            data_execucao=datetime.now(),
            numero_nfse=result.get("number", ""),
            chave_acesso=result.get("access_key", ""),
            nota_cliente=result.get("customer_invoice", ""),
            data_nf_cliente=result.get("customer_invoice_issue_date"),
            arquivo_origem=self.source_file,
            xml_path=result.get("xml_path", ""),
            pdf_path=result.get("pdf_path", ""),
            detalhes=result.get("details", ""),
            upload_status=result.get("upload_status", ""),
            data_emissao=result.get("issue_date"),
        )
        self.container.download_repository.insert(record)
        self.container.service_invoice_repository.update_download_result(result)
        self.item_completed.emit(result)

    def _on_log(self, level, message):
        method = getattr(self.logger, level.lower(), self.logger.info)
        method(message)
        self.log.emit(level, message)

    def _on_failed(self, message):
        self.logger.error(message)
        self.failed.emit(message)

    def _on_completed(self):
        self.event_bus.publish("dashboard_refresh", None)
        self.completed.emit()

    def _save_checkpoint(self, nsu):
        self.container.config.set("adn_last_nsu", int(nsu))
