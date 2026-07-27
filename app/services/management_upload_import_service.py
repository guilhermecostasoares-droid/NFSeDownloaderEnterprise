"""Importação da planilha SAP para atualizar status de upload e campos da gestão."""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path

import pandas as pd

SAP_MUNICIPAL_SERVICE = "16.02"
SAP_NATIONAL_SERVICE = "160201"

SAP_TRANSPORT_DESCRIPTION_TEMPLATE = (
    "NOTA FISCAL REFERENTE A PRESTACAO DE SERVICO DE TRANSPORTE MUNICIPAL, "
    "REALIZADO NO TRAJETO; USINA ARCELOR MITTAL DE JML X ENTREPOSTO TRANSPORTE "
    "SAO GERALDO DE JML. ACOBERTADO PELA NOTA FISCAL; {nota_fiscal}, DATADA DE; "
    "{data_nf}. CODIGO DE TRANSPORTE NUMERO; {transporte} LOCAL DA PRESTACAO: "
    "JOAO MONLEVADE-MG. CODIGO DO TOMADOR: {centro}"
)


def build_sap_transport_description(
    *,
    nota_fiscal: str,
    data_nf: date | None,
    transporte: str,
    centro: str,
) -> str:
    data_label = format_sap_date(data_nf) if data_nf else ""
    return SAP_TRANSPORT_DESCRIPTION_TEMPLATE.format(
        nota_fiscal=nota_fiscal,
        data_nf=data_label,
        transporte=transporte,
        centro=centro,
    )


def format_sap_date(value: date | None) -> str:
    if value is None:
        return ""
    return value.strftime("%d.%m.%Y")


@dataclass(frozen=True, slots=True)
class SapUploadImportRow:
    """Linha relevante da exportação SAP."""

    customer_invoice: str
    transport_code: str
    nfse_number: str
    upload_completed: bool
    customer_invoice_issue_date: date | None = None
    center: str = ""
    service_value: float = 0.0
    municipal_service: str = SAP_MUNICIPAL_SERVICE
    national_service: str = SAP_NATIONAL_SERVICE
    description: str = ""


class ManagementUploadImportService:
    """Lê a planilha exportada do SAP e extrai dados para atualização da gestão."""

    NFE_COLUMN_ALIASES = (
        "nfe",
        "nf cliente",
        "nf",
        "nota fiscal",
        "referencia",
    )
    NFSE_COLUMN_ALIASES = (
        "nfse",
        "nfs-e",
        "numero nfse",
        "numero nfs-e",
    )
    TRANSPORT_COLUMN_ALIASES = (
        "transporte",
        "tr",
        "codigo transporte",
    )
    ISSUE_DATE_COLUMN_ALIASES = (
        "emissao nfe",
        "emissão nfe",
        "emissao nf",
        "emissão nf",
        "data emissao nfe",
        "data emissão nfe",
        "data emissao nf",
        "data nf",
    )
    CENTER_COLUMN_ALIASES = (
        "recebedor",
        "centro",
        "codigo do tomador",
    )
    SERVICE_VALUE_COLUMN_ALIASES = (
        "vlr custo",
        "vlr.custo",
        "valor custo",
        "valor",
    )

    def load_upload_rows(self, file_path: str) -> list[SapUploadImportRow]:
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError("Planilha SAP não encontrada.")

        if path.suffix.lower() in {".csv", ".tsv"}:
            sep = "\t" if path.suffix.lower() == ".tsv" else None
            dataframe = pd.read_csv(path, sep=sep, dtype=str, engine="python")
        else:
            dataframe = pd.read_excel(path, dtype=str)

        dataframe = dataframe.fillna("")
        if dataframe.empty:
            raise ValueError("A planilha SAP está vazia.")

        nfe_column = self._resolve_column(dataframe.columns, self.NFE_COLUMN_ALIASES)
        if not nfe_column:
            raise ValueError("A planilha precisa ter a coluna 'NFe' ou equivalente.")

        nfse_column = self._resolve_column(dataframe.columns, self.NFSE_COLUMN_ALIASES)
        transport_column = self._resolve_column(
            dataframe.columns,
            self.TRANSPORT_COLUMN_ALIASES,
        )
        issue_date_column = self._resolve_column(
            dataframe.columns,
            self.ISSUE_DATE_COLUMN_ALIASES,
        )
        center_column = self._resolve_column(dataframe.columns, self.CENTER_COLUMN_ALIASES)
        service_value_column = self._resolve_column(
            dataframe.columns,
            self.SERVICE_VALUE_COLUMN_ALIASES,
        )

        rows: list[SapUploadImportRow] = []
        seen: set[tuple[str, str]] = set()
        skipped_invalid = 0
        upload_completed_rows = 0

        for _, row in dataframe.iterrows():
            customer_invoice = self._normalize_number(row.get(nfe_column, ""))
            if not customer_invoice:
                skipped_invalid += 1
                continue

            transport_code = ""
            if transport_column:
                transport_code = self._normalize_number(row.get(transport_column, ""))

            nfse_number = ""
            if nfse_column:
                nfse_number = self._normalize_number(row.get(nfse_column, ""))

            upload_completed = bool(nfse_number)
            if upload_completed:
                upload_completed_rows += 1

            issue_date = None
            if issue_date_column:
                issue_date = self._parse_date(row.get(issue_date_column, ""))

            center = ""
            if center_column:
                center = self._normalize_number(row.get(center_column, ""))

            service_value = 0.0
            if service_value_column:
                service_value = self._parse_money(row.get(service_value_column, ""))

            description = build_sap_transport_description(
                nota_fiscal=customer_invoice,
                data_nf=issue_date,
                transporte=transport_code,
                centro=center,
            )

            key = (customer_invoice, transport_code)
            if key in seen:
                continue
            seen.add(key)

            rows.append(
                SapUploadImportRow(
                    customer_invoice=customer_invoice,
                    transport_code=transport_code,
                    nfse_number=nfse_number,
                    upload_completed=upload_completed,
                    customer_invoice_issue_date=issue_date,
                    center=center,
                    service_value=service_value,
                    description=description,
                )
            )

        if not rows:
            raise ValueError(
                "Nenhuma linha válida com NF cliente foi encontrada na planilha SAP."
            )

        self._last_parse_stats = {
            "rows_in_spreadsheet": len(dataframe),
            "skipped_invalid": skipped_invalid,
            "skipped_without_nfse": len(rows) - upload_completed_rows,
            "upload_completed_rows": upload_completed_rows,
            "parsed_rows": len(rows),
        }
        return rows

    @property
    def last_parse_stats(self) -> dict:
        return dict(getattr(self, "_last_parse_stats", {}))

    def _resolve_column(self, columns, aliases):
        normalized = {self._normalize(column): column for column in columns}
        for alias in aliases:
            match = normalized.get(alias)
            if match:
                return match
        return None

    @staticmethod
    def _normalize(value) -> str:
        text = str(value or "").strip().lower()
        normalized = unicodedata.normalize("NFKD", text)
        without_marks = "".join(char for char in normalized if not unicodedata.combining(char))
        return " ".join(without_marks.split())

    @staticmethod
    def _normalize_number(value) -> str:
        text = str(value or "").strip()
        if not text or text.lower() == "nan":
            return ""
        if text.endswith(".0") and text[:-2].isdigit():
            text = text[:-2]
        digits = "".join(char for char in text if char.isdigit())
        if not digits:
            return ""
        return str(int(digits))

    @classmethod
    def _parse_money(cls, value) -> float:
        text = str(value or "").strip()
        if not text or text.lower() == "nan":
            return 0.0
        text = text.replace("R$", "").replace(" ", "")
        if "," in text and "." in text:
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", ".")
        try:
            return round(float(text), 2)
        except ValueError:
            return 0.0

    @classmethod
    def _parse_date(cls, value) -> date | None:
        text = str(value or "").strip()
        if not text or text.lower() == "nan" or text == "00.00.0000":
            return None
        for fmt in ("%d.%m.%Y", "%Y-%m-%d", "%d/%m/%Y"):
            try:
                return datetime.strptime(text[:10], fmt).date()
            except ValueError:
                continue
        try:
            return pd.to_datetime(text, dayfirst=True).date()
        except Exception:
            return None
