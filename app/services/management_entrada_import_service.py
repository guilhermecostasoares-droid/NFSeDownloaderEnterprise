"""Importação de entradas de NF cliente vinculadas a descargas."""



from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING

import pandas as pd
from app.services.invoice_status_resolver import ISSUE_NO_SAP_COST_VALUE

if TYPE_CHECKING:

    from app.repositories.service_invoice_repository import ServiceInvoiceRepository



DEFAULT_TRANSPORTADOR_CNPJ = "25284506000443"

PENDING_ISSUE_STATUS = ISSUE_NO_SAP_COST_VALUE

ENTRADA_SOURCE_KIND = "Descarga/Entrada"



ENTRADAS_EXPORT_URL = ""
DESCARGAS_EXPORT_URL = ""





@dataclass(slots=True)

class EntradaImportStats:

    descargas_total: int = 0

    descargas_filtered: int = 0

    descarga_ids: int = 0

    entradas_total: int = 0

    entradas_matched: int = 0

    entradas_unmatched_descarga: int = 0

    descargas_without_entrada: int = 0

    skipped_without_nf: int = 0

    imported: int = 0

    updated: int = 0

    skipped_duplicates: int = 0

    excluded_faturamento_ag: int = 0

    deleted_excluded: int = 0

    cleaned_existing: int = 0



    def as_dict(self) -> dict:

        return {

            "descargas_total": self.descargas_total,

            "descargas_filtered": self.descargas_filtered,

            "descarga_ids": self.descarga_ids,

            "entradas_total": self.entradas_total,

            "entradas_matched": self.entradas_matched,

            "entradas_unmatched_descarga": self.entradas_unmatched_descarga,

            "descargas_without_entrada": self.descargas_without_entrada,

            "skipped_without_nf": self.skipped_without_nf,

            "imported": self.imported,

            "updated": self.updated,

            "skipped_duplicates": self.skipped_duplicates,

            "excluded_faturamento_ag": self.excluded_faturamento_ag,

            "deleted_excluded": self.deleted_excluded,

            "cleaned_existing": self.cleaned_existing,

        }





class ManagementEntradaImportService:

    """Cruza planilhas de descargas e entradas para importar NF cliente."""



    DESCARGA_ID_ALIASES = ("_id", "id")

    DESCARGA_TRANSPORTADOR_ALIASES = (

        "transportador",

        "cnpj transportador",

        "transportadora",

        "cnpj transportadora",

    )

    DESCARGA_DATE_ALIASES = (

        "data descarga",

        "data de descarga",

        "data da descarga",

    )

    DESCARGA_TRANSPORT_ALIASES = ("transporte", "codigo transporte", "tr")



    ENTRADA_LINK_ALIASES = (

        "transporte de entrada",

        "transporte entrada",

        "id descarga",

        "descarga",

    )

    ENTRADA_NF_ALIASES = (

        "nfe",

        "nf cliente",

        "nf",

        "nota fiscal",

        "nota fiscal cliente",

        "numero nf cliente",

    )

    ENTRADA_FATURAMENTO_AG_ALIASES = (
        "faturamentos ag",
        "faturamento ag",
        "faturamentosag",
        "faturamentoag",
    )



    def import_spreadsheets(

        self,

        repository: ServiceInvoiceRepository,

        *,

        entradas_source: str,

        descargas_source: str,

        transportador_cnpj: str = DEFAULT_TRANSPORTADOR_CNPJ,

        discharge_date_start: date | None = None,

        discharge_date_end: date | None = None,

    ) -> EntradaImportStats:

        if discharge_date_start is None or discharge_date_end is None:

            raise ValueError(

                "Informe o intervalo de data de descarga (início e fim)."

            )

        if discharge_date_start > discharge_date_end:

            raise ValueError(

                "A data de início não pode ser posterior à data de fim."

            )



        descargas = self._load_dataframe(descargas_source)

        entradas = self._load_dataframe(entradas_source)



        stats = EntradaImportStats(

            descargas_total=len(descargas),

            entradas_total=len(entradas),

        )



        descarga_ids, transport_by_id = self._filter_descargas(

            descargas,

            transportador_cnpj=transportador_cnpj,

            discharge_date_start=discharge_date_start,

            discharge_date_end=discharge_date_end,

            stats=stats,

        )

        excluded_invoices = self._collect_faturamento_ag_excluded_invoices(entradas)

        stats.deleted_excluded = repository.delete_records_by_customer_invoices(
            excluded_invoices
        )

        records, parse_stats = self._build_records(

            entradas,

            descarga_ids,

            transport_by_id=transport_by_id,

            source_file=str(Path(entradas_source).resolve())

            if not self._is_url(entradas_source)

            else entradas_source,

        )

        stats.entradas_matched = parse_stats["matched"]

        stats.entradas_unmatched_descarga = parse_stats["unmatched_descarga"]

        stats.descargas_without_entrada = len(

            descarga_ids - parse_stats["linked_descarga_ids"]

        )

        stats.skipped_without_nf = parse_stats["skipped_without_nf"]

        stats.skipped_duplicates = parse_stats["skipped_duplicates"]

        stats.excluded_faturamento_ag = parse_stats["excluded_faturamento_ag"]



        if not records:

            if stats.deleted_excluded or stats.excluded_faturamento_ag:

                return stats

            raise ValueError(

                "Nenhuma entrada encontrada para os filtros informados. "

                "Verifique transportador, intervalo de data de descarga e arquivos."

            )



        stats.cleaned_existing = repository.cleanup_entrada_imported_records()

        existing_keys = self._existing_keys(repository, records)

        repository.upsert_entrada_import_records(records)

        for record in records:

            key = (record["customer_invoice"], record["transport_code"])

            if key in existing_keys:

                stats.updated += 1

            else:

                stats.imported += 1



        return stats



    def _filter_descargas(

        self,

        dataframe: pd.DataFrame,

        *,

        transportador_cnpj: str,

        discharge_date_start: date,

        discharge_date_end: date,

        stats: EntradaImportStats,

    ) -> tuple[set[str], dict[str, str]]:

        if dataframe.empty:

            raise ValueError("A planilha de descargas está vazia.")



        id_column = self._resolve_column(dataframe.columns, self.DESCARGA_ID_ALIASES)

        transportador_column = self._resolve_column(

            dataframe.columns,

            self.DESCARGA_TRANSPORTADOR_ALIASES,

        )

        date_column = self._resolve_column(dataframe.columns, self.DESCARGA_DATE_ALIASES)

        transport_column = self._resolve_column(

            dataframe.columns,

            self.DESCARGA_TRANSPORT_ALIASES,

        )



        if not id_column:

            raise ValueError("A planilha de descargas precisa ter a coluna '_Id'.")

        if not transportador_column:

            raise ValueError(

                "A planilha de descargas precisa ter a coluna 'Transportadora'."

            )

        if not date_column:

            raise ValueError(

                "A planilha de descargas precisa ter a coluna 'Data da descarga'."

            )



        target_cnpj = self._normalize_cnpj(transportador_cnpj)

        if not target_cnpj:

            raise ValueError("Informe o CNPJ do transportador.")



        matched_ids: set[str] = set()

        transport_by_id: dict[str, str] = {}

        filtered_rows = 0

        for _, row in dataframe.iterrows():

            row_cnpj = self._normalize_cnpj(row.get(transportador_column, ""))

            if not self._cnpj_matches(row_cnpj, target_cnpj):

                continue



            discharge_date = self._parse_date(row.get(date_column, ""))

            if discharge_date is None:

                continue

            if discharge_date < discharge_date_start or discharge_date > discharge_date_end:

                continue



            descarga_id = self._normalize_id(row.get(id_column, ""))

            if not descarga_id:

                continue



            filtered_rows += 1

            matched_ids.add(descarga_id)

            if transport_column:

                transport_by_id[descarga_id] = self._normalize_number(

                    row.get(transport_column, "")

                )



        stats.descargas_filtered = filtered_rows

        stats.descarga_ids = len(matched_ids)

        if not matched_ids:

            raise ValueError(

                "Nenhuma descarga encontrada para o transportador e intervalo informados."

            )

        return matched_ids, transport_by_id



    def _build_records(

        self,

        dataframe: pd.DataFrame,

        descarga_ids: set[str],

        *,

        transport_by_id: dict[str, str],

        source_file: str,

    ) -> tuple[list[dict], dict]:

        if dataframe.empty:

            raise ValueError("A planilha de entradas está vazia.")



        link_column = self._resolve_column(dataframe.columns, self.ENTRADA_LINK_ALIASES)

        nf_column = self._resolve_column(dataframe.columns, self.ENTRADA_NF_ALIASES)

        faturamento_ag_column = self._resolve_column(

            dataframe.columns,

            self.ENTRADA_FATURAMENTO_AG_ALIASES,

        )

        if not link_column:

            raise ValueError(

                "A planilha de entradas precisa ter a coluna 'Transporte de Entrada'."

            )

        if not nf_column:

            raise ValueError(

                "A planilha de entradas precisa ter a coluna 'NF' ou equivalente."

            )



        records: list[dict] = []

        seen: set[tuple[str, str]] = set()

        linked_descarga_ids: set[str] = set()

        stats = {

            "matched": 0,

            "unmatched_descarga": 0,

            "skipped_without_nf": 0,

            "skipped_duplicates": 0,

            "excluded_faturamento_ag": 0,

            "linked_descarga_ids": linked_descarga_ids,

        }



        for index, row in dataframe.iterrows():

            link_id = self._normalize_id(row.get(link_column, ""))

            if not link_id:

                continue

            if link_id not in descarga_ids:

                stats["unmatched_descarga"] += 1

                continue



            if faturamento_ag_column and self._has_faturamento_ag(

                row.get(faturamento_ag_column, "")

            ):

                stats["excluded_faturamento_ag"] += 1

                continue



            customer_invoice = self._normalize_number(row.get(nf_column, ""))

            if not customer_invoice:

                stats["skipped_without_nf"] += 1

                continue



            transport_code = transport_by_id.get(link_id, "")



            key = (customer_invoice, transport_code)

            if key in seen:

                stats["skipped_duplicates"] += 1

                continue

            seen.add(key)

            linked_descarga_ids.add(link_id)

            stats["matched"] += 1



            records.append(

                {

                    "customer_invoice": customer_invoice,

                    "transport_code": transport_code,

                    "source_row": int(index) + 2,

                    "source_file": source_file,

                    "issue_status": PENDING_ISSUE_STATUS,

                    "source_kind": ENTRADA_SOURCE_KIND,

                }

            )



        return records, stats



    def _build_full_transport_map(self, dataframe: pd.DataFrame) -> dict[str, str]:

        if dataframe.empty:

            return {}



        id_column = self._resolve_column(dataframe.columns, self.DESCARGA_ID_ALIASES)

        transport_column = self._resolve_column(

            dataframe.columns,

            self.DESCARGA_TRANSPORT_ALIASES,

        )

        if not id_column or not transport_column:

            return {}



        transport_by_id: dict[str, str] = {}

        for _, row in dataframe.iterrows():

            descarga_id = self._normalize_id(row.get(id_column, ""))

            if not descarga_id:

                continue

            transport_by_id[descarga_id] = self._normalize_number(

                row.get(transport_column, "")

            )

        return transport_by_id



    def _collect_faturamento_ag_excluded_invoices(
        self,
        dataframe: pd.DataFrame,
    ) -> list[str]:
        """Return NF cliente numbers with Faturamento(s) AG filled."""
        if dataframe.empty:
            return []

        nf_column = self._resolve_column(dataframe.columns, self.ENTRADA_NF_ALIASES)
        faturamento_ag_column = self._resolve_column(
            dataframe.columns,
            self.ENTRADA_FATURAMENTO_AG_ALIASES,
        )
        if not faturamento_ag_column or not nf_column:
            return []

        excluded: set[str] = set()
        for _, row in dataframe.iterrows():
            if not self._has_faturamento_ag(row.get(faturamento_ag_column, "")):
                continue
            customer_invoice = self._normalize_number(row.get(nf_column, ""))
            if customer_invoice:
                excluded.add(customer_invoice)
        return sorted(excluded)



    @classmethod

    def _has_faturamento_ag(cls, value) -> bool:

        return bool(cls._clean(value))



    def _load_dataframe(self, source: str) -> pd.DataFrame:
        source = str(source or "").strip()
        if not source:
            raise ValueError("Informe o arquivo local da planilha.")
        if self._is_url(source):
            raise ValueError(
                "Importacao por URL desativada. Exporte a aba para CSV/XLSX "
                "e selecione o arquivo local."
            )

        path = Path(source)
        if not path.is_file():
            raise FileNotFoundError(f"Planilha nao encontrada: {path}")
        if path.suffix.lower() in {".csv", ".tsv"}:
            sep = "\t" if path.suffix.lower() == ".tsv" else None
            dataframe = pd.read_csv(path, sep=sep, dtype=str, engine="python")
        else:
            dataframe = pd.read_excel(path, dtype=str)
        return dataframe.fillna("")

    @staticmethod

    def _existing_keys(repository: ServiceInvoiceRepository, records: list[dict]) -> set[tuple[str, str]]:

        existing: set[tuple[str, str]] = set()

        for record in records:

            key = (record["customer_invoice"], record["transport_code"])

            rows = repository.query(

                """

                SELECT 1 FROM service_invoices

                WHERE customer_invoice = ? AND transport_code = ?

                LIMIT 1

                """,

                key,

            )

            if rows:

                existing.add(key)

        return existing



    def _resolve_column(self, columns, aliases: tuple[str, ...]) -> str | None:

        normalized = {self._normalize(column): column for column in columns}

        for alias in aliases:

            match = normalized.get(self._normalize(alias))

            if match:

                return match

        return None



    @staticmethod

    def _is_url(value: str) -> bool:

        lowered = value.lower()

        return lowered.startswith("http://") or lowered.startswith("https://")



    @staticmethod

    def _normalize(value) -> str:

        text = str(value or "").strip().lower()

        without_accents = "".join(
            char
            for char in unicodedata.normalize("NFKD", text)
            if not unicodedata.combining(char)
        )

        return " ".join(without_accents.split())



    @staticmethod

    def _clean(value) -> str:

        text = str(value or "").strip()

        if text.endswith(".0") and text[:-2].isdigit():

            return text[:-2]

        return "" if text.lower() == "nan" else text



    @classmethod

    def _normalize_number(cls, value) -> str:

        text = cls._clean(value)

        if not text:

            return ""

        digits = "".join(char for char in text if char.isdigit())

        if not digits:

            return ""

        return str(int(digits))



    @classmethod

    def _normalize_cnpj(cls, value) -> str:

        return cls._normalize_number(value)



    @classmethod

    def _cnpj_matches(cls, candidate: str, target: str) -> bool:

        if not candidate or not target:

            return False

        if candidate == target:

            return True

        prefix_len = min(len(candidate), len(target), 12)

        if prefix_len >= 8 and candidate[:prefix_len] == target[:prefix_len]:

            return True

        shorter, longer = sorted((candidate, target), key=len)

        return longer.endswith(shorter)



    @classmethod

    def _normalize_id(cls, value) -> str:

        text = cls._clean(value)

        if not text:

            return ""

        if text.endswith(".0") and text[:-2].isdigit():

            text = text[:-2]

        if text.isdigit():

            return str(int(text))

        return text.strip()



    @classmethod

    def _parse_date(cls, value) -> date | None:

        text = cls._clean(value)

        if not text:

            return None

        try:

            parsed = pd.to_datetime(text, dayfirst=True, errors="coerce")

        except Exception:

            return None

        if pd.isna(parsed):

            return None

        return parsed.date()

