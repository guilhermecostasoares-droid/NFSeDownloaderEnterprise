"""Worker de emissão de NFS-e pelo WebService municipal ABRASF (EL/JM)."""

from __future__ import annotations

import re
import time
from pathlib import Path
from threading import Event

from PySide6.QtCore import QThread, Signal

from app.automation.nfse.abrasf_api_service import AbrasfApiClient, AbrasfApiError
from app.automation.nfse.adn_api_service import AdnApiError, PfxCertificate
from app.services.dps_builder import ProviderConfig, digits_only
from app.services.invoice_status_resolver import ISSUE_EMITTED_VALUE
from app.services.rps_builder import (
    DEFAULT_MUNICIPAL_WS_URL,
    build_gerar_nfse_xml,
    next_rps_number,
)
from app.services.rps_signer import RpsSignerError, sign_rps_xml


class MunicipalWsIssueWorker(QThread):
    progress = Signal(int, int, str)
    item_completed = Signal(dict)
    log = Signal(str, str)
    failed = Signal(str)
    completed = Signal()
    cancelled = Signal()
    rps_number_advanced = Signal(int)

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
        self._last_rps_number = int(self.options.get("rps_last_number") or 0)

    def cancel(self):
        self.cancel_event.set()

    def run(self):
        client = None
        try:
            with PfxCertificate(
                self.certificate_path, self.certificate_password
            ) as certificate:
                cert_cnpj = digits_only(certificate.cnpj)
                config_cnpj = digits_only(self.provider.cnpj)
                # Prestador do RPS deve ser o CNPJ do certificado (mTLS).
                if cert_cnpj:
                    if config_cnpj and config_cnpj != cert_cnpj:
                        self.log.emit(
                            "WARNING",
                            "CNPJ em Configurações "
                            f"({config_cnpj}) difere do certificado "
                            f"({cert_cnpj}). Usando o CNPJ do certificado.",
                        )
                    self.provider.cnpj = cert_cnpj
                if not digits_only(self.provider.cnpj):
                    raise AbrasfApiError(
                        "Não foi possível obter o CNPJ do prestador no certificado."
                    )
                if not digits_only(self.provider.municipal_registration):
                    raise AbrasfApiError(
                        "Informe a inscrição municipal do prestador em Configurações."
                    )
                self.log.emit(
                    "INFO",
                    f"Prestador CNPJ {self.provider.cnpj} / IM "
                    f"{digits_only(self.provider.municipal_registration)}.",
                )

                client = AbrasfApiClient(
                    certificate.cert_files,
                    endpoint=str(
                        self.options.get("municipal_ws_url") or DEFAULT_MUNICIPAL_WS_URL
                    ),
                    timeout=int(self.options.get("timeout", 120)),
                    cancel_event=self.cancel_event,
                    on_wait=lambda message: self.log.emit("WARNING", message),
                    minimum_interval=float(self.options.get("api_interval", 1.5)),
                    debug_folder=Path(self.options.get("xml_folder") or "downloads/xml")
                    / "abrasf_debug",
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
                        details = str(error)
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
        except (AbrasfApiError, AdnApiError, RpsSignerError, ValueError) as error:
            if self.cancel_event.is_set():
                self.cancelled.emit()
            else:
                self.failed.emit(str(error))
        except Exception as error:
            if self.cancel_event.is_set():
                self.cancelled.emit()
            else:
                self.failed.emit(str(error))
        finally:
            if client is not None:
                client.close()

    def _issue_one(self, client: AbrasfApiClient, certificate: PfxCertificate, request):
        recipient = None
        if self.recipient_lookup is not None:
            try:
                recipient = self.recipient_lookup(request.customer_document)
            except Exception:
                recipient = None

        n_rps = next_rps_number(self._last_rps_number)
        built = build_gerar_nfse_xml(
            request,
            self.provider,
            n_rps=n_rps,
            recipient=recipient,
        )
        signed_xml = sign_rps_xml(
            built.xml,
            certificate_pem=certificate.cert_files[0],
            private_key_pem=certificate.cert_files[1],
        )
        self.log.emit(
            "INFO",
            f"Transmitindo RPS {built.number}/{built.series} "
            f"(NF cliente {request.customer_invoice})…",
        )
        try:
            response = client.gerar_nfse(signed_xml)
        except AbrasfApiError as error:
            debug_dir = (
                Path(self.options.get("xml_folder") or "downloads/xml") / "abrasf_debug"
            )
            response_file = debug_dir / "response.xml"
            if response_file.is_file():
                snippet = re.sub(r"\s+", " ", response_file.read_text(encoding="utf-8"))[
                    :500
                ]
                self.log.emit("WARNING", f"Resposta SOAP bruta: {snippet}")
            if "timeout" in str(error).lower() or "comunicação" in str(error).lower():
                recovered = self._try_recover(client, built)
                if recovered is not None:
                    response = recovered
                else:
                    raise
            else:
                raise

        self._last_rps_number = int(built.number)
        self.rps_number_advanced.emit(self._last_rps_number)

        nfse_number = str(response.nfse_number or "").strip()
        access_key = str(response.access_key or response.verification_code or "").strip()
        xml_path = ""
        if response.xml and self.options.get("save_xml", True):
            xml_path = self._save_xml(
                response.xml,
                access_key or f"RPS_{built.number}",
            )

        ok = bool(nfse_number)
        return {
            "customer_invoice": request.customer_invoice,
            "source_row": request.source_row,
            "nfse_number": nfse_number,
            "nfse_access_key": access_key,
            "xml_path": xml_path,
            "rps_number": built.number,
            "rps_series": built.series,
            "status": ISSUE_EMITTED_VALUE if ok else "Erro",
            "details": (
                f"RPS {built.number}/{built.series}"
                + (f" — cód. verificação {access_key}" if access_key else "")
                if ok
                else (
                    "; ".join(response.messages or [])
                    or "Webservice municipal não retornou NFS-e autorizada."
                )
            ),
        }

    def _try_recover(self, client: AbrasfApiClient, built):
        try:
            data = client.consultar_nfse_por_rps(
                number=built.number,
                series=built.series,
                cnpj=digits_only(self.provider.cnpj),
                municipal_registration=digits_only(self.provider.municipal_registration),
            )
        except AbrasfApiError:
            return None
        if not data.nfse_number:
            return None
        self.log.emit(
            "WARNING",
            f"Recuperada NFS-e pela consulta do RPS {built.number} "
            "após falha de transmissão.",
        )
        return data

    def _save_xml(self, content: bytes, access_key: str) -> str:
        folder = Path(self.options.get("xml_folder") or "downloads/xml")
        folder.mkdir(parents=True, exist_ok=True)
        safe = digits_only(access_key) or str(access_key).replace("/", "_")
        path = folder / f"NFSe_RPS_{safe}.xml"
        path.write_bytes(content)
        return str(path.resolve())
