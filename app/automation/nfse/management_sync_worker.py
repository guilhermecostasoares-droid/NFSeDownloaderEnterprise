import re
from pathlib import Path
from threading import Event
from xml.etree import ElementTree

from PySide6.QtCore import QThread, Signal

from app.automation.nfse.adn_api_service import AdnApiClient, PfxCertificate
from app.services.nfse_xml_management_service import NfseXmlManagementService


class ManagementSyncWorker(QThread):
    xml_found = Signal(dict)
    progress = Signal(int, int, str)
    log = Signal(str, str)
    completed = Signal(dict)
    failed = Signal(str)
    cancelled = Signal()
    checkpoint = Signal(int)

    def __init__(self, options, certificate_path, certificate_password, parent=None):
        super().__init__(parent)
        self.options = dict(options)
        self.certificate_path = certificate_path
        self.certificate_password = certificate_password
        self.cancel_event = Event()
        self.parser = NfseXmlManagementService()

    def cancel(self):
        self.cancel_event.set()

    def run(self):
        client = None
        stats = {"processed": 0, "imported": 0, "errors": 0, "last_nsu": 0}
        try:
            self.log.emit("INFO", "Abrindo certificado para varrer XMLs no ADN.")
            with PfxCertificate(self.certificate_path, self.certificate_password) as certificate:
                self.certificate_password = ""
                client = AdnApiClient(
                    certificate.cert_files,
                    timeout=max(30, int(self.options.get("timeout", 60000)) // 1000),
                    cancel_event=self.cancel_event,
                    on_wait=lambda message: self.log.emit("WARNING", message),
                    minimum_interval=float(self.options.get("api_interval", 1.0)),
                )
                last_nsu = int(self.options.get("last_nsu", 0))
                max_batches = int(self.options.get("max_batches", 500))
                xml_folder = Path(self.options["xml_folder"])
                xml_folder.mkdir(parents=True, exist_ok=True)

                for batch_index in range(max_batches):
                    if self.cancel_event.is_set():
                        break
                    batch = client.get_batch(last_nsu)
                    stats["last_nsu"] = batch.last_nsu
                    self.checkpoint.emit(batch.last_nsu)
                    total_hint = max(batch.max_nsu, batch.last_nsu, last_nsu + 1)
                    self.progress.emit(batch.last_nsu, total_hint, f"NSU {batch.last_nsu}")

                    for document in batch.documents:
                        if self.cancel_event.is_set():
                            break
                        stats["processed"] += 1
                        try:
                            path = self._save_xml(xml_folder, document.content)
                            parsed = self.parser.parse_content(
                                document.content,
                                xml_path=str(path.resolve()),
                            )
                            self.xml_found.emit(parsed.as_record())
                            stats["imported"] += 1
                        except (ElementTree.ParseError, ValueError):
                            continue
                        except Exception as error:
                            stats["errors"] += 1
                            self.log.emit("ERROR", f"Falha ao importar XML do NSU {document.nsu}: {error}")

                    if batch.last_nsu <= last_nsu or batch.last_nsu >= batch.max_nsu:
                        break
                    last_nsu = batch.last_nsu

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
            self.certificate_password = ""
            if client is not None:
                client.close()

    @staticmethod
    def _save_xml(folder, content):
        access_key = ""
        number = ""
        try:
            root = ElementTree.fromstring(content)
            info = next(
                (
                    node
                    for node in root.iter()
                    if node.tag.rsplit("}", 1)[-1].lower() == "infnfse"
                ),
                None,
            )
            if info is not None:
                access_key = re.sub(r"\D", "", info.attrib.get("Id", ""))
                for node in info.iter():
                    if node.tag.rsplit("}", 1)[-1].lower() == "nnfse" and (node.text or "").strip():
                        number = re.sub(r"\D", "", node.text)
                        break
        except ElementTree.ParseError:
            pass

        filename = number[-6:].lstrip("0") or access_key or "nfse"
        path = folder / f"NFSe_{filename}.xml"
        if path.exists() and access_key:
            path = folder / f"NFSe_{access_key}.xml"
        path.write_bytes(content)
        return path
