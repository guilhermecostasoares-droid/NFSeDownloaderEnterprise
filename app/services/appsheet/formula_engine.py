"""Motor de autofill / fórmulas AppSheet replicadas em Python.

Regras declarativas: ao mudar uma coluna Ref, copia campos da tabela
referenciada (comportamento típico de Initial Value / App formula com LOOKUP).
"""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any, Callable


@dataclass(slots=True, frozen=True)
class AutofillRule:
    """Quando `trigger_column` muda, busca na tabela alvo e copia campos."""

    table: str
    trigger_column: str
    lookup_table: str
    lookup_key: str
    copy_fields: dict[str, str]  # destino_local -> coluna_na_lookup


# Regras prioritárias (Entradas, Entrada de lotes, Agendamentos, Descarga).
# Ampliar conforme documentação AppSheet / PDF de colunas.
AUTOFILL_RULES: tuple[AutofillRule, ...] = (
    AutofillRule(
        table="Entrada de lotes",
        trigger_column="NFEVigente",
        lookup_table="Entradas",
        lookup_key="Row Id",
        copy_fields={
            "NF": "NF",
            "Cliente": "Cliente",
            "Nome Cliente": "Nome Cliente",
            "Código": "Código",
            "Data Recepção": "Data Recepção",
            "Transporte": "Transporte",
        },
    ),
    AutofillRule(
        table="Entrada de lotes",
        trigger_column="NFE",
        lookup_table="Entradas",
        lookup_key="Row Id",
        copy_fields={
            "NF": "NF",
            "Cliente": "Cliente",
            "Nome Cliente": "Nome Cliente",
        },
    ),
    AutofillRule(
        table="Coleta Saída",
        trigger_column="Entrada de Lote",
        lookup_table="Entrada de lotes",
        lookup_key="Chave",
        copy_fields={
            "Lotes": "Lotes",
            "Peso Lote": "PesoLote",
            "Transporte": "Transporte",
        },
    ),
    AutofillRule(
        table="Coleta Saída",
        trigger_column="Transporte",
        lookup_table="Agendamentos",
        lookup_key="Transporte",
        copy_fields={
            "Nome Motorista": "Nome Motorista",
            "Transportadora": "Transportadora",
        },
    ),
    AutofillRule(
        table="Imagens",
        trigger_column="Lote",
        lookup_table="Entrada de lotes",
        lookup_key="Lotes",
        copy_fields={
            "Status": "Status",
        },
    ),
    AutofillRule(
        table="Avarias",
        trigger_column="Lotes",
        lookup_table="Entrada de lotes",
        lookup_key="Lotes",
        copy_fields={
            "Status": "Status",
        },
    ),
    # Agendamentos — App formulas SELECT/LOOKUP do AppDef
    AutofillRule(
        table="Agendamentos",
        trigger_column="Motorista",
        lookup_table="Motoristas",
        lookup_key="CPF",
        copy_fields={
            "CNH": "CNH",
            "Cavalo": "Cavalo Atual",
            "Carreta 1": "Carreta Atual",
        },
    ),
    AutofillRule(
        table="Agendamentos",
        trigger_column="Carreta 1",
        lookup_table="Carretas",
        lookup_key="Carreta",
        copy_fields={
            "Carreta 2": "Carreta 2",
            "Classe Veículo": "Classe Veículo",
        },
    ),
    # Descarga — App formulas / Initial Value do AppDef
    AutofillRule(
        table="Descarga",
        trigger_column="Motorista",
        lookup_table="Motoristas",
        lookup_key="CPF",
        copy_fields={
            "CNH Motorista": "CNH",
            "Cavalo": "Cavalo Atual",
            "Carreta 1": "Carreta Atual",
        },
    ),
    AutofillRule(
        table="Descarga",
        trigger_column="Carreta 1",
        lookup_table="Carretas",
        lookup_key="Carreta",
        copy_fields={
            "Carreta 2": "Carreta 2",
            "Tipo da carreta": "Modelo",
        },
    ),
)


RowProvider = Callable[[str], list[dict[str, Any]]]


class FormulaEngine:
    """Aplica autofill a partir do cache/local row provider."""

    def __init__(
        self,
        row_provider: RowProvider,
        rules: tuple[AutofillRule, ...] | None = None,
    ):
        self.row_provider = row_provider
        self.rules = rules or AUTOFILL_RULES

    def rules_for(self, table_name: str) -> list[AutofillRule]:
        return [rule for rule in self.rules if rule.table == table_name]

    def trigger_columns(self, table_name: str) -> list[str]:
        columns = [rule.trigger_column for rule in self.rules_for(table_name)]
        barcode_column = self._barcode_column(table_name)
        if barcode_column and barcode_column not in columns:
            columns.append(barcode_column)
        return columns

    def apply(
        self,
        table_name: str,
        values: dict[str, Any],
        *,
        changed_column: str | None = None,
    ) -> dict[str, Any]:
        """Retorna cópia de `values` com campos preenchidos pelas regras."""
        result = dict(values)
        barcode_column = self._barcode_column(table_name)
        if barcode_column and (
            changed_column in (None, barcode_column)
            or result.get("Lote" if table_name == "Coletas" else "Lotes") in (None, "")
        ):
            lot, weight = self._parse_barcode(result.get(barcode_column))
            if lot:
                result["Lote" if table_name == "Coletas" else "Lotes"] = lot
            if weight:
                if table_name == "Entrada de lotes":
                    result["PesoLote"] = weight
                elif table_name == "Coletas":
                    result["Peso"] = weight
                else:
                    result["Peso Lote"] = weight
        rules = self.rules_for(table_name)
        if changed_column:
            rules = [rule for rule in rules if rule.trigger_column == changed_column]
        for rule in rules:
            trigger_value = result.get(rule.trigger_column)
            if trigger_value in (None, ""):
                continue
            match = self._lookup(rule, trigger_value)
            if match is None:
                continue
            for dest, source in rule.copy_fields.items():
                incoming = match.get(source)
                if incoming in (None, ""):
                    continue
                # Só sobrescreve se destino vazio ou se o trigger acabou de mudar.
                if changed_column or result.get(dest) in (None, ""):
                    result[dest] = incoming
        # Agendamentos: App formula Data/Hora = [Data prevista]
        if table_name == "Agendamentos":
            prevista = result.get("Data prevista")
            if prevista not in (None, "") and (
                changed_column in (None, "Data prevista") or result.get("Data/Hora") in (None, "")
            ):
                if changed_column == "Data prevista" or result.get("Data/Hora") in (None, ""):
                    result["Data/Hora"] = prevista
        # Descarga: recompute virtuais (StatusCor, Nome Motorista, Data/Hora, …)
        if table_name == "Descarga":
            from app.services.appsheet.virtual_columns import enrich_descarga_row

            result = enrich_descarga_row(result, row_provider=self.row_provider)
        return result

    @staticmethod
    def _barcode_column(table_name: str) -> str | None:
        if table_name == "Entrada de lotes":
            return "LeituraBobina"
        if table_name == "Coletas":
            return "LeituraEtiqueta"
        if table_name == "Coleta Saída":
            return "Código de barras"
        return None

    def _parse_barcode(self, value: Any) -> tuple[str, str]:
        barcode = re.sub(r"\s+", "", str(value or "").strip().upper())
        if not barcode:
            return "", ""

        candidates = []
        try:
            candidates = list(self.row_provider("Base de Lotes") or [])
        except Exception:
            candidates = []
        known_lots = []
        for row in candidates:
            lot = str(row.get("Lote") or row.get("Lotes") or "").strip().upper()
            if lot and lot not in known_lots:
                known_lots.append(lot)

        lot = ""
        for candidate in known_lots:
            if barcode.startswith(candidate) or candidate in barcode:
                lot = candidate
                break
            if len(candidate) >= 10 and candidate[:-3] in barcode:
                try:
                    encoded_sequence = f"{int(candidate[-3:]):04d}00"
                except ValueError:
                    encoded_sequence = ""
                if encoded_sequence and encoded_sequence in barcode[:32]:
                    lot = candidate
                    break

        if not lot:
            short = re.match(r"([A-Z]\d{9})", barcode)
            if short:
                lot = short.group(1)
            else:
                sequence_match = re.match(r"\d*?(\d{4})00[A-Z]", barcode)
                base_match = re.search(r"\d{2}/\d{2}/\d{2}([A-Z]\d{6})", barcode)
                if sequence_match and base_match:
                    lot = f"{base_match.group(1)}{int(sequence_match.group(1)):03d}"

        weight = ""
        if lot and barcode.startswith(lot):
            after_lot = barcode[len(lot):]
            direct_weight = re.match(r"(\d{4})", after_lot)
            if direct_weight:
                weight = direct_weight.group(1)
        if not weight:
            dated_weight = re.search(r"(\d{4})(?=\d{2}/\d{2}/\d{2})", barcode)
            if dated_weight:
                weight = dated_weight.group(1)
        return lot, weight

    def _lookup(self, rule: AutofillRule, trigger_value: Any) -> dict[str, Any] | None:
        needle = self._normalize(trigger_value)
        if not needle:
            return None
        needle_digits = "".join(ch for ch in needle if ch.isdigit())
        try:
            rows = self.row_provider(rule.lookup_table) or []
        except Exception:
            return None
        for row in rows:
            raw = row.get(rule.lookup_key)
            normalized = self._normalize(raw)
            if normalized == needle:
                return row
            if needle_digits and "".join(ch for ch in normalized if ch.isdigit()) == needle_digits:
                return row
            # Refs AppSheet às vezes guardam lista "a, b".
            parts = [
                self._normalize(part)
                for part in str(raw or "").replace(";", ",").split(",")
            ]
            if needle in parts:
                return row
        return None

    @staticmethod
    def _normalize(value: Any) -> str:
        return str(value or "").strip().strip('"').lower()
