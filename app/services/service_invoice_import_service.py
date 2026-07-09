from __future__ import annotations

import math
import re
from pathlib import Path

import pandas as pd
from app.models import ServiceInvoiceIssueRequest


class ServiceInvoiceImportService:
    """Importa a planilha usada para emissão de NFS-e."""

    COLUMN_ALIASES = {
        "customer_invoice": ("nf", "nota fiscal", "nota cliente", "nf cliente"),
        "customer_document": ("cnpj tomador", "cpf/cnpj tomador", "tomador", "documento tomador"),
        "municipal_service": ("serviço", "servico", "serviço municipal", "servico municipal"),
        "service_value": ("vlr custo corrigido", "valor", "valor serviço", "valor servico"),
        "transport_code": ("transporte", "codigo transporte", "código transporte"),
        "description": ("obs", "descrição", "descricao", "desc servico", "desc serviço"),
        "status": ("status",),
        "national_service": ("serviço nacional", "servico nacional", "código nacional", "codigo nacional"),
        "related_nfse": ("related nfsenephos", "nfse relacionada", "nfs-e relacionada"),
        "nf_key": ("leitura nf-e", "chave nf-e", "chave nfe", "chave acesso nfe"),
    }

    REQUIRED_FIELDS = {
        "customer_invoice": "NF",
        "customer_document": "CNPJ Tomador",
        "municipal_service": "Serviço",
        "service_value": "Vlr Custo Corrigido",
        "description": "Obs",
        "national_service": "Serviço Nacional",
    }

    def load(self, file_path: str) -> list[ServiceInvoiceIssueRequest]:
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError("Planilha de emissão não encontrada.")

        if path.suffix.lower() in {".csv", ".tsv"}:
            sep = "\t" if path.suffix.lower() == ".tsv" else None
            dataframe = pd.read_csv(path, sep=sep, dtype=str, engine="python")
        else:
            dataframe = pd.read_excel(path, dtype=str)

        if dataframe.empty:
            raise ValueError("A planilha de emissão está vazia.")

        columns = self._map_columns(dataframe.columns)
        missing = [
            label
            for field, label in self.REQUIRED_FIELDS.items()
            if field not in columns
        ]
        if missing:
            raise ValueError(
                "A planilha de emissão não possui as colunas obrigatórias: "
                + ", ".join(missing)
                + "."
            )

        requests = []
        for index, row in dataframe.iterrows():
            source_row = int(index) + 2
            customer_document = self._text(row.get(columns["customer_document"], ""))
            if not customer_document:
                continue

            request = ServiceInvoiceIssueRequest(
                source_row=source_row,
                customer_invoice=self._identifier(row.get(columns["customer_invoice"], "")),
                customer_document=customer_document,
                municipal_service=self._text(row.get(columns["municipal_service"], "")),
                national_service=self._identifier(row.get(columns["national_service"], "")),
                service_value=self._money(row.get(columns["service_value"], "")),
                transport_code=self._identifier(row.get(columns.get("transport_code", ""), "")),
                description=self._text(row.get(columns["description"], "")),
                status=self._text(row.get(columns.get("status", ""), "")),
                related_nfse=self._identifier(row.get(columns.get("related_nfse", ""), "")),
                nf_key=self._identifier(row.get(columns.get("nf_key", ""), "")),
            )
            self._validate_row(request)
            requests.append(request)

        if not requests:
            raise ValueError("Nenhuma linha válida para emissão foi encontrada.")
        return requests

    def _map_columns(self, headers) -> dict[str, str]:
        normalized_headers = {self._normalize(header): header for header in headers}
        mapped = {}
        for field, aliases in self.COLUMN_ALIASES.items():
            for alias in aliases:
                match = normalized_headers.get(self._normalize(alias))
                if match is not None:
                    mapped[field] = match
                    break
        return mapped

    def _validate_row(self, request: ServiceInvoiceIssueRequest):
        missing = []
        if not request.customer_invoice:
            missing.append("NF")
        if not request.municipal_service:
            missing.append("Serviço")
        if not request.national_service:
            missing.append("Serviço Nacional")
        if request.service_value <= 0:
            missing.append("Vlr Custo Corrigido")
        if not request.description:
            missing.append("Obs")
        if missing:
            raise ValueError(
                f"Linha {request.source_row}: informe {', '.join(missing)}."
            )

    @staticmethod
    def _normalize(value) -> str:
        text = str(value or "").strip().lower()
        text = (
            text.replace("ã", "a")
            .replace("á", "a")
            .replace("à", "a")
            .replace("â", "a")
            .replace("é", "e")
            .replace("ê", "e")
            .replace("í", "i")
            .replace("ó", "o")
            .replace("ô", "o")
            .replace("õ", "o")
            .replace("ú", "u")
            .replace("ç", "c")
        )
        return re.sub(r"\s+", " ", text)

    @staticmethod
    def _text(value) -> str:
        if value is None:
            return ""
        if isinstance(value, float) and math.isnan(value):
            return ""
        text = str(value).strip()
        return "" if text.lower() == "nan" else text

    @classmethod
    def _identifier(cls, value) -> str:
        text = cls._text(value)
        if re.fullmatch(r"\d+\.0", text):
            return text[:-2]
        return text

    @classmethod
    def _money(cls, value) -> float:
        text = cls._text(value)
        if not text:
            return 0.0
        text = text.replace("R$", "").replace(" ", "")
        if "," in text and "." in text:
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", ".")
        return round(float(text), 2)
