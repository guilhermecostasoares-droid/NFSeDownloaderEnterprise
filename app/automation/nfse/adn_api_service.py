import base64
import gzip
import io
import json
import os
import re
import tempfile
import time
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from xml.etree import ElementTree

import requests
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.serialization import pkcs12


class AdnApiError(RuntimeError):
    pass


@dataclass(slots=True)
class DfeDocument:
    nsu: int
    content: bytes


@dataclass(slots=True)
class DfeBatch:
    documents: list[DfeDocument]
    last_nsu: int
    max_nsu: int


class PfxCertificate:
    """Expõe o A1 ao requests somente durante a execução."""

    def __init__(self, path, password):
        self.path = Path(path)
        self.password = password
        self._temporary = None
        self.cert_files = None
        self.cnpj = ""

    def __enter__(self):
        if not self.path.exists():
            raise AdnApiError("Arquivo de certificado não encontrado.")
        try:
            private_key, certificate, chain = pkcs12.load_key_and_certificates(
                self.path.read_bytes(),
                self.password.encode("utf-8") if self.password else None,
            )
        except Exception as error:
            raise AdnApiError(
                "Não foi possível abrir o certificado. Confira o arquivo e a senha."
            ) from error

        if private_key is None or certificate is None:
            raise AdnApiError("O certificado não contém uma chave privada utilizável.")

        now = datetime.now(UTC)
        if certificate.not_valid_after_utc < now:
            raise AdnApiError("O certificado selecionado está vencido.")
        if certificate.not_valid_before_utc > now:
            raise AdnApiError("O certificado selecionado ainda não é válido.")

        self.cnpj = self._extract_cnpj(certificate.subject.rfc4514_string())
        self._temporary = tempfile.TemporaryDirectory(prefix="nfse_cert_")
        certificate_path = Path(self._temporary.name) / "certificate.pem"
        private_key_path = Path(self._temporary.name) / "private_key.pem"

        certificate_bytes = certificate.public_bytes(serialization.Encoding.PEM)
        for item in chain or ():
            certificate_bytes += item.public_bytes(serialization.Encoding.PEM)
        certificate_path.write_bytes(certificate_bytes)
        private_key_path.write_bytes(
            private_key.private_bytes(
                serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8,
                serialization.NoEncryption(),
            )
        )
        os.chmod(certificate_path, 0o600)
        os.chmod(private_key_path, 0o600)
        self.cert_files = (str(certificate_path), str(private_key_path))
        return self

    def __exit__(self, *_args):
        self.cert_files = None
        self.password = ""
        if self._temporary is not None:
            self._temporary.cleanup()
            self._temporary = None

    @staticmethod
    def _extract_cnpj(subject):
        matches = re.findall(r"(?<!\d)\d{14}(?!\d)", subject)
        return matches[-1] if matches else ""


class AdnApiClient:
    DISTRIBUTION_URL = "https://adn.nfse.gov.br/contribuintes"
    DANFSE_URL = "https://adn.nfse.gov.br/danfse"
    SEFIN_URL = "https://sefin.nfse.gov.br/SefinNacional"

    def __init__(
        self,
        cert_files,
        timeout=60,
        cancel_event=None,
        on_wait=None,
        minimum_interval=1.0,
    ):
        self.session = requests.Session()
        self.session.cert = cert_files
        self.session.headers.update(
            {
                "Accept": "application/json, application/xml, text/xml, application/octet-stream",
                "User-Agent": "ExpedireEnterprise/1.0",
            }
        )
        self.timeout = timeout
        self.cancel_event = cancel_event
        self.on_wait = on_wait
        self.minimum_interval = float(minimum_interval)
        self._last_request_at = 0.0

    def close(self):
        self.session.close()

    def get_batch(self, last_nsu):
        response = self._get(f"{self.DISTRIBUTION_URL}/DFe/{int(last_nsu)}")
        batch = self._parse_batch(
            response.content,
            response.headers.get("Content-Type", ""),
            last_nsu,
        )
        # Algumas versoes da API informam os marcadores somente nos cabecalhos.
        batch.last_nsu = self._header_number(
            response.headers, ("ultNSU", "lastNSU", "X-Ult-NSU"), batch.last_nsu
        )
        batch.max_nsu = self._header_number(
            response.headers, ("maxNSU", "X-Max-NSU"), batch.max_nsu
        )
        return batch

    def get_pdf(self, access_key):
        response = self._get(f"{self.DANFSE_URL}/{access_key}")
        if not response.content.startswith(b"%PDF"):
            raise AdnApiError("A API não retornou um PDF válido para a NFS-e.")
        return response.content

    def get_nfse(self, access_key):
        response = self._get(f"{self.SEFIN_URL}/nfse/{access_key}")
        batch = self._parse_batch(
            response.content,
            response.headers.get("Content-Type", ""),
            0,
        )
        for document in batch.documents:
            try:
                root = ElementTree.fromstring(document.content)
            except ElementTree.ParseError:
                continue
            if self._is_nfse_xml(root):
                return document.content
        raise AdnApiError("A API da Sefin não retornou um XML de NFS-e válido.")

    def _get(self, url):
        response = None
        for attempt in range(5):
            elapsed = time.monotonic() - self._last_request_at
            if elapsed < self.minimum_interval:
                self._wait(self.minimum_interval - elapsed)
            try:
                response = self.session.get(url, timeout=self.timeout)
                self._last_request_at = time.monotonic()
            except requests.RequestException as error:
                if attempt == 4:
                    raise AdnApiError(
                        f"Falha de comunicação com a API do ADN: {error}"
                    ) from error
                self._wait_retry(attempt, "Falha temporária de comunicação")
                continue

            if response.status_code not in {429, 502, 503, 504}:
                break
            if attempt == 4:
                break
            # Mantem um ritmo mais conservador depois do primeiro sinal de
            # saturacao, evitando novos ciclos longos de backoff.
            self.minimum_interval = max(
                self.minimum_interval,
                5.0 if response.status_code == 429 else 3.0,
            )
            retry_after = response.headers.get("Retry-After", "")
            try:
                seconds = max(1.0, float(retry_after))
            except (TypeError, ValueError):
                seconds = (5, 15, 30, 60)[min(attempt, 3)]
            reason = (
                "Limite temporário da API atingido"
                if response.status_code == 429
                else f"API temporariamente indisponível (HTTP {response.status_code})"
            )
            self._notify_wait(f"{reason}. Nova tentativa em {seconds:.0f}s.")
            self._wait(seconds)

        if response is None:
            raise AdnApiError("A API do ADN não retornou uma resposta.")

        if response.status_code in {401, 403}:
            raise AdnApiError(
                "A API recusou o certificado ou o CNPJ não possui acesso ao documento."
            )
        if response.status_code == 404:
            raise AdnApiError("Documento ou NSU não encontrado na API do ADN.")
        if not response.ok:
            message = self._error_message(response)
            raise AdnApiError(f"API ADN retornou HTTP {response.status_code}: {message}")
        return response

    def _wait_retry(self, attempt, reason):
        seconds = (2, 5, 10, 20)[min(attempt, 3)]
        self._notify_wait(f"{reason}. Nova tentativa em {seconds}s.")
        self._wait(seconds)

    def _wait(self, seconds):
        if seconds <= 0:
            return
        if self.cancel_event is not None:
            if self.cancel_event.wait(seconds):
                raise AdnApiError("Operação cancelada pelo usuário.")
        else:
            time.sleep(seconds)

    def _notify_wait(self, message):
        if self.on_wait is not None:
            self.on_wait(message)

    @classmethod
    def _parse_batch(cls, content, content_type, requested_nsu):
        if not content:
            return DfeBatch([], int(requested_nsu), int(requested_nsu))

        stripped = content.lstrip()
        if "json" in content_type.lower() or stripped.startswith((b"{", b"[")):
            return cls._parse_json_batch(json.loads(content.decode("utf-8-sig")), requested_nsu)
        if zipfile.is_zipfile(io.BytesIO(content)):
            documents = []
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                for index, name in enumerate(archive.namelist(), start=1):
                    if not name.endswith("/"):
                        documents.append(DfeDocument(index, archive.read(name)))
            last = int(requested_nsu) + len(documents)
            return DfeBatch(documents, last, last)
        if stripped.startswith(b"<"):
            return cls._parse_xml_batch(content, requested_nsu)
        decoded = cls._decode_document(content)
        return DfeBatch([DfeDocument(int(requested_nsu), decoded)], int(requested_nsu), int(requested_nsu))

    @classmethod
    def _parse_json_batch(cls, data, requested_nsu):
        last_nsu = cls._find_numeric(data, {"ultnsu", "ultimonsu", "lastnsu"}, requested_nsu)
        max_nsu = cls._find_numeric(data, {"maxnsu", "maiornsu"}, last_nsu)
        documents = []
        for item in cls._json_document_items(data):
            if isinstance(item, str):
                documents.append(DfeDocument(0, cls._decode_document(item.encode())))
                continue
            normalized = {str(key).lower(): value for key, value in item.items()}
            nsu = int(normalized.get("nsu") or normalized.get("numeronsu") or 0)
            raw = None
            for key in (
                "xml",
                "xmldfe",
                "xmlnfse",
                "nfsexmlgzipb64",
                "documento",
                "conteudo",
                "arquivo",
                "dfe",
                "doczip",
            ):
                if key in normalized and normalized[key]:
                    raw = normalized[key]
                    break
            if raw is not None:
                raw_bytes = raw.encode() if isinstance(raw, str) else bytes(raw)
                documents.append(DfeDocument(nsu, cls._decode_document(raw_bytes)))
        if documents and not last_nsu:
            last_nsu = max(item.nsu for item in documents)
        return DfeBatch(documents, int(last_nsu), int(max_nsu))

    @classmethod
    def _parse_xml_batch(cls, content, requested_nsu):
        root = ElementTree.fromstring(content)
        last_nsu = cls._xml_number(root, {"ultnsu", "ultimonsu"}, requested_nsu)
        max_nsu = cls._xml_number(root, {"maxnsu", "maiornsu"}, last_nsu)
        documents = []
        for element in root.iter():
            local = cls._local_name(element.tag).lower()
            if local not in {
                "doczip",
                "dfe",
                "xmldfe",
                "xmlnfse",
                "documento",
                "arquivo",
            }:
                continue
            if not (element.text or "").strip():
                continue
            nsu = int(element.attrib.get("NSU") or element.attrib.get("nsu") or 0)
            documents.append(
                DfeDocument(nsu, cls._decode_document(element.text.strip().encode()))
            )
        if not documents and cls._is_nfse_xml(root):
            documents.append(DfeDocument(int(requested_nsu), content))
        return DfeBatch(documents, int(last_nsu), int(max_nsu))

    @classmethod
    def _decode_document(cls, raw):
        candidate = raw.strip()
        if candidate.startswith(b"<"):
            return candidate
        try:
            candidate = base64.b64decode(candidate, validate=True)
        except Exception:
            pass
        if candidate.startswith(b"\x1f\x8b"):
            candidate = gzip.decompress(candidate)
        if zipfile.is_zipfile(io.BytesIO(candidate)):
            with zipfile.ZipFile(io.BytesIO(candidate)) as archive:
                names = [name for name in archive.namelist() if not name.endswith("/")]
                if names:
                    candidate = archive.read(names[0])
        return candidate

    @classmethod
    def _json_document_items(cls, data):
        if isinstance(data, list):
            return data
        if not isinstance(data, dict):
            return []
        lowered_keys = {str(key).lower() for key in data}
        if lowered_keys.intersection(
            {
                "xml",
                "xmldfe",
                "xmlnfse",
                "nfsexmlgzipb64",
                "documento",
                "conteudo",
                "doczip",
            }
        ):
            return [data]
        for key, value in data.items():
            if str(key).lower() in {
                "documentos",
                "documentosfiscais",
                "dfe",
                "dfes",
                "lote",
                "lotedfe",
                "itens",
            } and isinstance(value, list):
                return value
        for value in data.values():
            found = cls._json_document_items(value)
            if found:
                return found
        return []

    @classmethod
    def _find_numeric(cls, data, keys, default=0):
        if isinstance(data, dict):
            for key, value in data.items():
                if str(key).lower() in keys:
                    try:
                        return int(value)
                    except (TypeError, ValueError):
                        pass
            for value in data.values():
                found = cls._find_numeric(value, keys, None)
                if found is not None:
                    return found
        return default

    @classmethod
    def _xml_number(cls, root, names, default):
        for element in root.iter():
            if cls._local_name(element.tag).lower() in names:
                try:
                    return int(element.text)
                except (TypeError, ValueError):
                    pass
        return default

    @staticmethod
    def _local_name(tag):
        return tag.rsplit("}", 1)[-1]

    @classmethod
    def _is_nfse_xml(cls, root):
        return any(cls._local_name(item.tag).lower() == "infnfse" for item in root.iter())

    @staticmethod
    def _error_message(response):
        try:
            data = response.json()
            if isinstance(data, dict):
                return str(data.get("mensagem") or data.get("message") or data)
        except Exception:
            pass
        return response.text[:500] or "sem detalhes"

    @staticmethod
    def _header_number(headers, names, default):
        lowered = {str(key).lower(): value for key, value in headers.items()}
        for name in names:
            try:
                return int(lowered[name.lower()])
            except (KeyError, TypeError, ValueError):
                continue
        return int(default)
