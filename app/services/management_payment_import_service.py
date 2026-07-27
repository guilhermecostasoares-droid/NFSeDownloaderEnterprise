"""Importação da planilha de NFS-e com pagamento pendente."""

from __future__ import annotations

import unicodedata
from pathlib import Path

import pandas as pd


class ManagementPaymentImportService:
    """Lê a planilha de pendentes e extrai os números de NFS-e."""

    DOCUMENT_COLUMN_ALIASES = (
        "numero doc",
        "numero documento",
        "numero nfs-e",
        "numero nfse",
        "nfs-e",
        "nfse",
        "numero",
    )

    def load_pending_numbers(self, file_path: str) -> list[str]:
        path = Path(file_path)
        if not path.is_file():
            raise FileNotFoundError("Planilha de pagamentos não encontrada.")

        if path.suffix.lower() in {".csv", ".tsv"}:
            sep = "\t" if path.suffix.lower() == ".tsv" else None
            dataframe = pd.read_csv(path, sep=sep, dtype=str, engine="python")
        else:
            dataframe = pd.read_excel(path, dtype=str)

        dataframe = dataframe.fillna("")
        if dataframe.empty:
            raise ValueError("A planilha de pagamentos está vazia.")

        document_column = self._resolve_document_column(dataframe.columns)
        if not document_column:
            raise ValueError(
                "A planilha precisa ter a coluna 'NÚMERO DOC.' ou equivalente."
            )

        pending_numbers = []
        seen = set()
        for value in dataframe[document_column]:
            number = self._normalize_number(value)
            if not number or number in seen:
                continue
            seen.add(number)
            pending_numbers.append(number)

        if not pending_numbers:
            raise ValueError("Nenhum número de NFS-e válido foi encontrado na planilha.")

        return pending_numbers

    def _resolve_document_column(self, columns):
        normalized = {self._normalize(column): column for column in columns}
        for alias in self.DOCUMENT_COLUMN_ALIASES:
            match = normalized.get(alias)
            if match:
                return match
        for normalized_name, original_name in normalized.items():
            if "numero" in normalized_name and "doc" in normalized_name:
                return original_name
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
