from pathlib import Path
from types import SimpleNamespace

from PySide6.QtCore import QObject, Signal

from app.automation.nfse.municipal_issue_worker import MunicipalIssueWorker
from app.automation.nfse.municipal_ws_worker import MunicipalWsIssueWorker
from app.automation.nfse.national_issue_worker import NationalIssueWorker
from app.services.download_validation import validate_download_start
from app.services.dps_builder import ProviderConfig, digits_only
from app.services.municipality_emission_rules import national_emitter_block_message
from app.services.rps_builder import DEFAULT_MUNICIPAL_WS_URL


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
        self.container.event_bus.publish("dashboard_refresh", None)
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
        self._connect_worker(self.worker)
        self.running_changed.emit(True)
        self.worker.start()

    def start_from_records(self, records, channel: str = "municipal_portal", **kwargs):
        """Start emission queue from management records."""
        from app.services.invoice_request_builder import records_to_issue_requests

        if self.is_running():
            raise RuntimeError("Já existe uma fila de emissão em execução.")

        requests = records_to_issue_requests(records)
        if not requests:
            raise ValueError(
                "Nenhuma nota elegível para emissão no filtro atual.\n\n"
                "São necessárias notas com status Emissão Pendente "
                "(valor SAP) e campos completos: tomador, serviços, "
                "valor e descrição."
            )

        self.requests = requests
        self.source_file = "Gestão de NFS-e"
        if channel == "national_webservice":
            self.start_national_webservice(
                certificate_path=kwargs.get("certificate_path", ""),
                certificate_password=kwargs.get("certificate_password", ""),
            )
            return len(requests)
        if channel == "municipal_webservice":
            self.start_municipal_webservice(
                certificate_path=kwargs.get("certificate_path", ""),
                certificate_password=kwargs.get("certificate_password", ""),
            )
            return len(requests)
        if channel != "municipal_portal":
            raise ValueError(f"Canal de emissão desconhecido: {channel}")
        self.start_municipal_portal()
        return len(requests)

    def start_national_webservice(self, certificate_path="", certificate_password=""):
        if self.is_running():
            raise RuntimeError("Já existe uma fila de emissão em execução.")
        if not self.requests:
            raise ValueError("Não há notas na fila de emissão.")

        config = self.container.config
        certificate_path = (
            certificate_path or config.get("certificate_path", "") or ""
        ).strip()
        validate_download_start(
            self.requests,
            certificate_path=certificate_path,
            certificate_password=certificate_password,
            download_xml=True,
            download_pdf=False,
            is_running=False,
        )

        provider = self._provider_config()
        blocked = national_emitter_block_message(provider.municipality_code)
        if blocked:
            raise ValueError(blocked)

        options = {
            "timeout": int(config.get("timeout", 120000)) // 1000 or 120,
            "api_interval": float(config.get("api_interval", 2.5)),
            "xml_folder": config.get("xml_folder", "downloads/xml"),
            "dps_last_number": int(config.get("dps_last_number", 0) or 0),
            "save_xml": True,
        }
        lookup = self._relationship_lookup

        self.worker = NationalIssueWorker(
            self.requests,
            certificate_path=certificate_path,
            certificate_password=certificate_password,
            provider=provider,
            options=options,
            recipient_lookup=lookup,
            parent=self,
        )
        self.worker.dps_number_advanced.connect(self._persist_dps_number)
        self._connect_worker(self.worker)
        if certificate_path:
            self.container.config.set("certificate_path", certificate_path)
        self.running_changed.emit(True)
        self.worker.start()

    def start_municipal_webservice(self, certificate_path="", certificate_password=""):
        if self.is_running():
            raise RuntimeError("Já existe uma fila de emissão em execução.")
        if not self.requests:
            raise ValueError("Não há notas na fila de emissão.")

        config = self.container.config
        certificate_path = (
            certificate_path or config.get("certificate_path", "") or ""
        ).strip()
        validate_download_start(
            self.requests,
            certificate_path=certificate_path,
            certificate_password=certificate_password,
            download_xml=True,
            download_pdf=False,
            is_running=False,
        )

        provider = self._provider_config()
        # Série/número do RPS municipal (independente da DPS nacional)
        provider.series = str(config.get("rps_series", provider.series) or provider.series)

        options = {
            "timeout": int(config.get("timeout", 120000)) // 1000 or 120,
            "api_interval": float(config.get("api_interval", 1.5)),
            "xml_folder": config.get("xml_folder", "downloads/xml"),
            "rps_last_number": int(config.get("rps_last_number", 0) or 0),
            "municipal_ws_url": config.get("municipal_ws_url", DEFAULT_MUNICIPAL_WS_URL)
            or DEFAULT_MUNICIPAL_WS_URL,
            "save_xml": True,
        }
        lookup = self._relationship_lookup

        self.worker = MunicipalWsIssueWorker(
            self.requests,
            certificate_path=certificate_path,
            certificate_password=certificate_password,
            provider=provider,
            options=options,
            recipient_lookup=lookup,
            parent=self,
        )
        self.worker.rps_number_advanced.connect(self._persist_rps_number)
        self._connect_worker(self.worker)
        if certificate_path:
            self.container.config.set("certificate_path", certificate_path)
        self.running_changed.emit(True)
        self.worker.start()

    def _provider_config(self) -> ProviderConfig:
        config = self.container.config
        return ProviderConfig(
            cnpj=digits_only(config.get("provider_cnpj", "")),
            municipal_registration=str(config.get("provider_im", "") or ""),
            name=str(config.get("provider_name", "") or ""),
            municipality_code=str(
                config.get("provider_municipality_code", "3136207") or "3136207"
            ),
            environment=str(config.get("nfse_environment", "producao") or "producao"),
            series=str(config.get("dps_series", "1") or "1"),
            regime_simples=str(config.get("provider_regime_simples", "3") or "3"),
            regime_apuracao_sn=str(config.get("provider_regime_apuracao_sn", "1") or "1"),
            regime_especial=str(config.get("provider_regime_especial", "0") or "0"),
            aliquota_iss=str(config.get("provider_aliquota_iss", "2.00") or "2.00"),
            tot_trib_sn=str(config.get("provider_tot_trib_sn", "6.00") or "6.00"),
        )

    def _relationship_lookup(self, document: str):
        digits = digits_only(document)
        if not digits:
            return None
        repository = self.container.erp_foundation_repository
        rows = repository.query(
            """
            SELECT *
            FROM erp_parties
            WHERE company_id = ?
              AND branch_id = ?
              AND document = ?
              AND active = 1
            ORDER BY is_customer DESC, is_payer DESC, id DESC
            LIMIT 1
            """,
            (*repository.scope_values(), digits),
        )
        if not rows:
            return None
        party = dict(rows[0])
        return SimpleNamespace(
            id=party.get("id"),
            code=party.get("code", ""),
            document=party.get("document", ""),
            municipal_registration=party.get("municipal_registration", ""),
            name=party.get("name", ""),
            address_street=party.get("address_street", ""),
            address_number=party.get("address_number", ""),
            address_complement="",
            address_district=party.get("address_district", ""),
            address_city=party.get("city", ""),
            address_state=party.get("state", ""),
            address_zip=party.get("address_zip", ""),
            municipality_code=party.get("municipality_code", ""),
        )

    def _persist_dps_number(self, number: int):
        try:
            self.container.config.set("dps_last_number", int(number))
        except Exception as error:
            self.logger.warning(f"Não foi possível gravar dps_last_number: {error}")

    def _persist_rps_number(self, number: int):
        try:
            self.container.config.set("rps_last_number", int(number))
        except Exception as error:
            self.logger.warning(f"Não foi possível gravar rps_last_number: {error}")

    def _connect_worker(self, worker):
        if hasattr(worker, "login_required"):
            worker.login_required.connect(self.login_required)
        worker.progress.connect(self.progress)
        worker.item_completed.connect(self._on_item_completed)
        worker.log.connect(self._on_log)
        worker.failed.connect(self._on_failed)
        worker.completed.connect(self._on_completed)
        worker.cancelled.connect(self.cancelled)
        worker.finished.connect(lambda: self.running_changed.emit(False))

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

    def _on_completed(self):
        self.container.event_bus.publish("dashboard_refresh", None)
        self.completed.emit()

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
