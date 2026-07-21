import csv
from pathlib import Path

import pandas as pd
from app.services.service_recipient_service import ServiceRecipientService

SHEET_NAME = "Tomadores"

COLUMN_ALIASES = {
    "code": ("código", "codigo", "code"),
    "document": ("cnpj", "document"),
    "municipal_registration": (
        "inscrição municipal",
        "inscricao municipal",
        "municipal_registration",
    ),
    "name": ("razão social", "razao social", "name"),
    "address_street": ("endereço", "endereco", "address_street"),
    "address_number": ("número", "numero", "address_number"),
    "address_complement": ("complemento", "address_complement"),
    "address_district": ("bairro", "address_district"),
    "address_city": ("município", "municipio", "municípoi", "address_city"),
    "address_state": ("uf", "address_state"),
    "address_zip": ("cep", "address_zip"),
    "municipality_code": (
        "código do município do tomador",
        "codigo do municipio do tomador",
        "municipality_code",
    ),
}


class ServiceRecipientImportService:
    """Importa tomadores a partir da planilha de cadastro."""

    def load_rows(self, source: str | Path | None = None) -> list[dict]:
        if source is None:
            raise ValueError("Informe um arquivo local de tomadores (.xlsx ou .csv).")
        path = Path(source)
        if not path.exists():
            raise FileNotFoundError(f"Arquivo não encontrado: {path}")
        if path.suffix.lower() in {".xlsx", ".xls"}:
            return self._load_from_excel(path)
        return self._load_from_csv(path)

    def parse_rows(self, raw_rows: list[dict], *, validate: bool = True) -> list[dict]:
        mapped_rows = [self._map_row(row) for row in raw_rows]
        mapped_rows = [
            row
            for row in mapped_rows
            if row.get("code") or row.get("document")
        ]

        names_by_document = {}
        for row in mapped_rows:
            document = ServiceRecipientService.normalize_document(row.get("document", ""))
            name = ServiceRecipientService._clean_text(row.get("name", ""))
            if document and name:
                names_by_document[document] = name

        parsed = []
        for index, row in enumerate(mapped_rows, start=1):
            document = ServiceRecipientService.normalize_document(row.get("document", ""))
            if not row.get("name") and document in names_by_document:
                row["name"] = names_by_document[document]

            normalized = ServiceRecipientService.normalize_values(row)
            if validate:
                errors = ServiceRecipientService.validate_values(normalized)
                if errors:
                    raise ValueError(
                        f"Linha {index} inválida ({normalized.get('code') or 'sem código'}): "
                        + "; ".join(errors)
                    )
            parsed.append(normalized)
        return parsed

    def _load_from_excel(self, path: Path) -> list[dict]:
        dataframe = pd.read_excel(path, sheet_name=SHEET_NAME)
        dataframe = dataframe.where(pd.notna(dataframe), "")
        return [dict(row) for row in dataframe.to_dict(orient="records")]

    def _load_from_csv(self, path: Path) -> list[dict]:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            return [dict(row) for row in reader]

    def _map_row(self, row: dict) -> dict:
        normalized_row = {
            self._normalize_key(key): ("" if value is None else str(value).strip())
            for key, value in row.items()
        }
        mapped = {}
        for field, aliases in COLUMN_ALIASES.items():
            mapped[field] = self._pick_value(normalized_row, aliases)
        return mapped

    @staticmethod
    def _normalize_key(value: str) -> str:
        text = str(value or "").strip().lower()
        replacements = {
            "á": "a",
            "à": "a",
            "â": "a",
            "ã": "a",
            "é": "e",
            "ê": "e",
            "í": "i",
            "ó": "o",
            "ô": "o",
            "õ": "o",
            "ú": "u",
            "ç": "c",
        }
        for source, target in replacements.items():
            text = text.replace(source, target)
        return text

    def _pick_value(self, row: dict, aliases: tuple[str, ...]) -> str:
        for alias in aliases:
            normalized_alias = self._normalize_key(alias)
            if normalized_alias in row:
                return row[normalized_alias]
        return ""
