"""Worker de emissão de NFS-e pelo WebService Nacional (SEFIN)."""

from __future__ import annotations

import time
from pathlib import Path
from threading import Event

from PySide6.QtCore import QThread, Signal

from app.automation.nfse.adn_api_service import AdnApiClient, AdnApiError, PfxCertificate
from app.automation.nfse.invoice_utils import xml_identity
from app.services.dps_builder import (
    ProviderConfig,
    build_dps_xml,
    digits_only,
    next_dps_number,
)
from app.services.dps_signer import DpsSignerError, sign_dps_xml
from app.services.invoice_status_resolver import ISSUE_EMITTED_VALUE
from app.services.municipality_emission_rules import (
    explain_sefin_municipality_error,
    national_emitter_block_message,
)


class NationalIssueWorker(QThread):
    progress = Signal(int, int, str)
    item_completed = Signal(dict)
    log = Signal(str, str)
    failed = Signal(str)
    completed = Signal()
    cancelled = Signal()
    dps_number_advanced = Signal(int)

    def __init__(
        self,
        requests,
        *,
        certificate_path,
        certificate_password,
        provider: ProviderConfig,
        options=None,
        recipient_lookup=None,
        parent=None,
    ):
        super().__init__(parent)
        self.requests = list(requests)
        self.certificate_path = certificate_path
        self.certificate_password = certificate_password
        self.provider = provider
        self.options = dict(options or {})
        self.recipient_lookup = recipient_lookup
        self.cancel_event = Event()
        self._last_dps_number = int(self.options.get("dps_last_number") or 0)

    def cancel(self):
        self.cancel_event.set()

    def run(self):
        client = None
        try:
            blocked = national_emitter_block_message(self.provider.municipality_code)
            if blocked:
                raise AdnApiError(blocked)

            with PfxCertificate(
                self.certificate_path, self.certificate_password
            ) as certificate:
                if not self.provider.cnpj:
                    self.provider.cnpj = certificate.cnpj
                if not digits_only(self.provider.cnpj):
                    raise AdnApiError(
                        "Não foi possível obter o CNPJ do prestador no certificado."
                    )

                client = AdnApiClient(
                    certificate.cert_files,
                    timeout=int(self.options.get("timeout", 120)),
                    cancel_event=self.cancel_event,
                    on_wait=lambda message: self.log.emit("WARNING", message),
                    minimum_interval=float(self.options.get("api_interval", 2.5)),
                    environment=self.provider.environment,
                )

                total = len(self.requests)
                for index, request in enumerate(self.requests, start=1):
                    if self.cancel_event.is_set():
                        break
                    self.progress.emit(index, total, request.customer_invoice)
                    started = time.monotonic()
                    try:
                        result = self._issue_one(client, certificate, request)
                        result["elapsed"] = round(time.monotonic() - started, 2)
                    except Exception as error:
                        details = explain_sefin_municipality_error(
                            str(error),
                            self.provider.municipality_code,
                        )
                        result = {
                            "customer_invoice": request.customer_invoice,
                            "source_row": request.source_row,
                            "nfse_number": "",
                            "nfse_access_key": "",
                            "status": "Erro",
                            "details": details,
                            "elapsed": round(time.monotonic() - started, 2),
                        }
                        self.log.emit(
                            "ERROR",
                            f"NF cliente {request.customer_invoice}: {details}",
                        )
                    self.item_completed.emit(result)

            if self.cancel_event.is_set():
                self.cancelled.emit()
            else:
                self.completed.emit()
        except Exception as error:
            if self.cancel_event.is_set():
                self.cancelled.emit()
            else:
                self.failed.emit(
                    explain_sefin_municipality_error(
                        str(error),
                        self.provider.municipality_code,
                    )
                )
        finally:
            if client is not None:
                client.close()

    def _issue_one(self, client: AdnApiClient, certificate: PfxCertificate, request):
        recipient = None
        if self.recipient_lookup is not None:
            try:
                recipient = self.recipient_lookup(request.customer_document)
            except Exception:
                recipient = None

        n_dps = next_dps_number(self._last_dps_number)
        built = build_dps_xml(
            request,
            self.provider,
            n_dps=n_dps,
            recipient=recipient,
        )
        signed_xml = sign_dps_xml(
            built.xml,
            certificate_pem=certificate.cert_files[0],
            private_key_pem=certificate.cert_files[1],
        )
        self.log.emit(
            "INFO",
            f"Transmitindo DPS {built.id_dps} (NF cliente {request.customer_invoice})…",
        )
        try:
            response = client.submit_dps(signed_xml)
        except AdnApiError as error:
            # Timeout / rede: tenta recuperar pela consulta do idDPS
            if "timeout" in str(error).lower() or "comunicação" in str(error).lower():
                recovered = self._try_recover_dps(client, built.id_dps)
                if recovered is not None:
                    response = recovered
                else:
                    raise
            else:
                raise

        self._last_dps_number = int(n_dps)
        self.dps_number_advanced.emit(self._last_dps_number)

        access_key = response.get("access_key", "")
        nfse_xml = response.get("nfse_xml") or b""
        if not nfse_xml and access_key:
            try:
                nfse_xml = client.get_nfse(access_key)
            except AdnApiError:
                nfse_xml = b""

        identity = xml_identity(nfse_xml) if nfse_xml else None
        identity = identity or {}
        nfse_number = str(identity.get("number") or "").strip()
        # nNFSe nacional costuma vir com prefixo de ano/série; usa os dígitos finais úteis
        if len(digits_only(nfse_number)) > 10:
            nfse_number = digits_only(nfse_number).lstrip("0") or nfse_number
        if not access_key:
            access_key = str(identity.get("access_key") or "").strip()

        xml_path = ""
        if nfse_xml and self.options.get("save_xml", True):
            xml_path = self._save_xml(nfse_xml, access_key or built.id_dps)

        return {
            "customer_invoice": request.customer_invoice,
            "source_row": request.source_row,
            "nfse_number": nfse_number,
            "nfse_access_key": access_key,
            "xml_path": xml_path,
            "id_dps": built.id_dps,
            "status": ISSUE_EMITTED_VALUE if (nfse_number or access_key) else "Erro",
            "details": (
                f"DPS {built.id_dps}"
                if (nfse_number or access_key)
                else "SEFIN não retornou NFS-e autorizada."
            ),
        }

    def _try_recover_dps(self, client: AdnApiClient, id_dps: str) -> dict | None:
        try:
            data = client.get_dps(id_dps)
        except AdnApiError:
            return None
        access_key = data.get("access_key", "")
        if not access_key:
            return None
        self.log.emit(
            "WARNING",
            f"Recuperada NFS-e pela consulta DPS {id_dps} após falha de transmissão.",
        )
        return {"access_key": access_key, "id_dps": id_dps, "nfse_xml": b"", "raw": data}

    def _save_xml(self, content: bytes, access_key: str) -> str:
        folder = Path(self.options.get("xml_folder") or "downloads/xml")
        folder.mkdir(parents=True, exist_ok=True)
        safe = digits_only(access_key) or access_key.replace("/", "_")
        path = folder / f"NFSe_{safe}.xml"
        path.write_bytes(content)
        return str(path.resolve())
