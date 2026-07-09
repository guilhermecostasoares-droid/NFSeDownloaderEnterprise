import re
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from xml.etree import ElementTree


@dataclass(slots=True)
class ParsedManagementNfse:
    customer_invoice: str
    customer_invoice_issue_date: date | None
    transport_code: str
    center: str
    vehicle_plate: str
    model: str
    management_group: str
    management_tag: str
    description: str
    nfse_number: str
    nfse_access_key: str
    verification_code: str
    issue_date: date | None
    competence: str
    provider_document: str
    provider_name: str
    customer_document: str
    customer_name: str
    municipal_service: str
    national_service: str
    service_value: float
    net_value: float
    iss_value: float
    xml_path: str

    def as_record(self):
        return {
            "customer_invoice": self.customer_invoice or self.nfse_number,
            "customer_invoice_issue_date": self.customer_invoice_issue_date,
            "customer_document": self.customer_document,
            "municipal_service": self.municipal_service,
            "national_service": self.national_service,
            "service_value": self.service_value,
            "transport_code": self.transport_code,
            "description": self.description,
            "nfse_number": self.nfse_number,
            "nfse_access_key": self.nfse_access_key,
            "verification_code": self.verification_code,
            "issue_date": self.issue_date,
            "competence": self.competence,
            "provider_document": self.provider_document,
            "provider_name": self.provider_name,
            "customer_name": self.customer_name,
            "issue_status": "Importada do XML",
            "issue_details": "",
            "net_value": self.net_value,
            "iss_value": self.iss_value,
            "center": self.center,
            "vehicle_plate": self.vehicle_plate,
            "model": self.model,
            "management_group": self.management_group,
            "management_tag": self.management_tag,
            "source_kind": "XML Portal Nacional",
            "xml_path": self.xml_path,
        }


class NfseXmlManagementService:
    """Extrai dados de gestao a partir do XML nacional da NFS-e."""

    SERVICE_WAREHOUSE = {"11.04", "1104", "110401"}

    def parse_file(self, path):
        content = Path(path).read_bytes()
        parsed = self.parse_content(content, xml_path=str(Path(path).resolve()))
        return parsed

    def parse_content(self, content, xml_path=""):
        root = ElementTree.fromstring(content)
        info = self._first_node(root, "infNFSe")
        if info is None:
            raise ValueError("XML nao contem infNFSe.")

        description = self._first_text(info, "xDescServ")
        national_service = self._first_text(info, "cTribNac")
        municipal_service = self._first_text(info, "cTribMun", "cIntContrib")
        model = self._extract_model(description)
        group, tag = self._classify(national_service, municipal_service, description, model)

        return ParsedManagementNfse(
            customer_invoice=self._extract_customer_invoice(description),
            customer_invoice_issue_date=self._extract_customer_invoice_date(description),
            transport_code=self._extract_transport_code(description),
            center=self._extract_center(description),
            vehicle_plate=self._extract_plate(description),
            model=model,
            management_group=group,
            management_tag=tag,
            description=description,
            nfse_number=self._display_number(self._first_text(info, "nNFSe", "nDFSe"), xml_path),
            nfse_access_key=self._access_key(info),
            verification_code=self._first_text(info, "cVerif", "CodigoVerificacao"),
            issue_date=self._parse_date(self._first_text(info, "dhProc", "dhEmi", "dCompet")),
            competence=self._first_text(info, "dCompet"),
            provider_document=self._first_text(self._first_node(info, "emit", "prest"), "CNPJ", "CPF"),
            provider_name=self._first_text(self._first_node(info, "emit"), "xNome"),
            customer_document=self._first_text(self._first_node(info, "toma"), "CNPJ", "CPF"),
            customer_name=self._first_text(self._first_node(info, "toma"), "xNome"),
            municipal_service=municipal_service,
            national_service=national_service,
            service_value=self._money(self._first_text(info, "vServ", "vServPrest", "vBC")),
            net_value=self._money(self._first_text(info, "vLiq", "ValorLiquidoNfse")),
            iss_value=self._money(self._first_text(info, "vISSQN", "ValorIss")),
            xml_path=xml_path,
        )

    def customer_invoice_date_from_description(self, description):
        return self._extract_customer_invoice_date(description)

    @classmethod
    def _classify(cls, national_service, municipal_service, description, model):
        service = cls._digits(national_service or municipal_service)
        if service in cls.SERVICE_WAREHOUSE:
            return "Armazem", "Armazem"
        normalized = cls._normalize(" ".join([description, model]))
        if "devolucao" in normalized:
            return "Transportes", "Devolucao"
        if "foguetinho" in normalized or "foguetinhos" in normalized:
            return "Transportes", "Foguetinhos"
        return "Transportes", model or ""

    @classmethod
    def _extract_customer_invoice(cls, text):
        patterns = (
            r"(?:nota fiscal(?: do cliente)?|nf(?: cliente)?)\D{0,30}(\d{4,12})",
            r"acobertad[oa]\D{0,40}(\d{4,12})",
        )
        return cls._first_match(text, patterns)

    @classmethod
    def _extract_customer_invoice_date(cls, text):
        date_text = cls._first_match(
            text,
            (
                r"(?:datad[ao]|data(?: de emissao)?(?: da nota fiscal(?: do cliente)?)?)\D{0,25}(\d{1,2}[./-]\d{1,2}[./-]\d{2,4})",
            ),
        )
        return cls._parse_date(date_text)

    @classmethod
    def _extract_transport_code(cls, text):
        return cls._first_match(
            text,
            (
                r"(?:codigo\s+de\s+transporte|transporte|tr)\D{0,25}(\d{6,15})",
            ),
        )

    @classmethod
    def _extract_center(cls, text):
        return cls._first_match(
            text,
            (
                r"(?:centro|centro\s+de\s+custo|codigo\s+do\s+tomador)\D{0,25}([A-Z0-9.-]{3,20})",
            ),
        )

    @classmethod
    def _extract_plate(cls, text):
        return cls._first_match(
            text,
            (
                r"(?:placa(?:\s+do\s+veiculo)?)\D{0,15}([A-Z]{3}[0-9][A-Z0-9][0-9]{2})",
            ),
        ).upper()

    @classmethod
    def _extract_model(cls, text):
        normalized = cls._normalize(text)
        if "devolucao" in normalized:
            return "Devolucao"
        if "foguetinho" in normalized or "foguetinhos" in normalized:
            return "Foguetinhos"
        return ""

    @classmethod
    def _first_match(cls, text, patterns):
        normalized = cls._normalize(text)
        for pattern in patterns:
            match = re.search(pattern, normalized, flags=re.I)
            if match:
                return match.group(1).strip(" .;:-")
        return ""

    @staticmethod
    def _access_key(info):
        return re.sub(r"\D", "", info.attrib.get("Id", ""))

    @classmethod
    def _display_number(cls, number, xml_path):
        stem = Path(xml_path).stem if xml_path else ""
        match = re.search(r"(\d{3,})$", stem)
        if match:
            return match.group(1)
        digits = cls._digits(number)
        if len(digits) > 7 and digits.startswith("26"):
            return digits[-5:].lstrip("0") or digits[-5:]
        return digits.lstrip("0") or digits

    @classmethod
    def _first_node(cls, root, *names):
        if root is None:
            return None
        wanted = {name.lower() for name in names}
        for node in root.iter():
            if cls._local(node.tag).lower() in wanted:
                return node
        return None

    @classmethod
    def _first_text(cls, root, *names):
        if root is None:
            return ""
        wanted = {name.lower() for name in names}
        for node in root.iter():
            if cls._local(node.tag).lower() in wanted and (node.text or "").strip():
                return node.text.strip()
        return ""

    @staticmethod
    def _local(tag):
        return tag.rsplit("}", 1)[-1]

    @classmethod
    def _parse_date(cls, value):
        text = str(value or "").strip()
        if not text:
            return None
        for fmt in ("%d.%m.%Y", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%y", "%d/%m/%y"):
            try:
                return datetime.strptime(text[:10], fmt).date()
            except ValueError:
                pass
        try:
            return datetime.fromisoformat(text.replace("Z", "+00:00")).date()
        except ValueError:
            try:
                return date.fromisoformat(text[:10])
            except ValueError:
                return None

    @staticmethod
    def _money(value):
        text = str(value or "").strip().replace("R$", "").replace(" ", "")
        if not text:
            return 0.0
        if "," in text and "." in text:
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", ".")
        try:
            return round(float(text), 2)
        except ValueError:
            return 0.0

    @staticmethod
    def _digits(value):
        return re.sub(r"\D", "", str(value or ""))

    @staticmethod
    def _normalize(value):
        text = unicodedata.normalize("NFKD", str(value or ""))
        text = "".join(char for char in text if not unicodedata.combining(char))
        return " ".join(text.upper().split()).lower()
