"""Motor de autofill e formulas do Terminal replicadas em Python.

Regras declarativas: ao mudar uma coluna Ref, copia campos da tabela
referenciada.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

@dataclass(slots=True, frozen=True)
class AutofillRule:
    """Quando `trigger_column` muda, busca na tabela alvo e copia campos."""

    table: str
    trigger_column: str
    lookup_table: str
    lookup_key: str
    copy_fields: dict[str, str]  # destino_local -> coluna_na_lookup


# Regras prioritarias para tabelas ativas no Neon.
AUTOFILL_RULES: tuple[AutofillRule, ...] = (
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
        if table_name == "Prioridades Materiais" and "Material" not in columns:
            columns.append("Material")
        barcode_column = self._barcode_column(table_name)
        if barcode_column and barcode_column not in columns:
            columns.append(barcode_column)
        return columns

    def _provider_rows(
        self,
        table_name: str,
        *,
        search_text: str = "",
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        try:
            return self.row_provider(table_name, search_text=search_text, limit=limit) or []
        except TypeError:
            return self.row_provider(table_name) or []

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
            or result.get("Lotes") in (None, "")
        ):
            lot, weight = self._parse_barcode(result.get(barcode_column))
            if lot:
                result["Lotes"] = lot
            if weight:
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
        if table_name == "Prioridades Materiais" and (
            changed_column in (None, "Material")
            or result.get("Info1") in (None, "")
            or result.get("Quantidade em estoque") in (None, "")
        ):
            self._apply_material_lookup(result, changed_column=changed_column)
        return result

    @staticmethod
    def _barcode_column(table_name: str) -> str | None:
        return None

    def _apply_material_lookup(
        self,
        values: dict[str, Any],
        *,
        changed_column: str | None = None,
    ) -> None:
        material = self._normalize(values.get("Material"))
        if not material:
            return
        product = self._find_material_product(material)
        description = self._first(
            product,
            "Descrição",
            "Descricao",
            "Descricao Material",
            "Descrição Material",
        )
        if description and (changed_column == "Material" or values.get("Info1") in (None, "")):
            values["Info1"] = description
        values["Quantidade em estoque"] = self._format_number(
            self._stock_for_material(material, values)
        )

    def _find_material_product(self, material: str) -> dict[str, Any]:
        try:
            rows = self._provider_rows("Produtos", search_text=material, limit=50)
        except Exception:
            return {}
        for row in rows:
            if material in {
                self._normalize(row.get("Material")),
                self._normalize(row.get("Mat")),
                self._normalize(row.get("Código")),
                self._normalize(row.get("Codigo")),
            }:
                return row
        return {}

    def _stock_for_material(self, material: str, values: dict[str, Any]) -> float:
        try:
            rows = self._provider_rows("Estoque Atual", search_text=material, limit=500)
        except Exception:
            return 0.0
        clients = self._programacao_clientes(values)
        total = 0.0
        for row in rows:
            if material not in {
                self._normalize(row.get("Material")),
                self._normalize(row.get("Produto")),
            }:
                continue
            if clients:
                row_clients = {
                    self._normalize(row.get("Cliente")),
                    self._normalize(row.get("Nome Cliente")),
                    self._normalize(row.get("NomeCliente")),
                    self._normalize(row.get("Destinatario")),
                }
                row_clients.discard("")
                if not clients.intersection(row_clients):
                    continue
            status = self._normalize(row.get("Status Operacional") or row.get("Status"))
            if "exped" in status or "alocado" in status:
                continue
            total += self._to_float(
                row.get("Peso Atual")
                or row.get("PesoAtual")
                or row.get("Peso Recebido")
                or row.get("Peso")
                or row.get("Quantidade")
            )
        return total

    def _programacao_cliente(self, values: dict[str, Any]) -> str:
        clients = sorted(self._programacao_clientes(values))
        return clients[0] if clients else ""

    def _programacao_clientes(self, values: dict[str, Any]) -> set[str]:
        key = self._normalize(values.get("Programação") or values.get("Programacao"))
        if not key:
            return set()
        try:
            rows = self._provider_rows("Programações", search_text=key, limit=20)
        except Exception:
            return set()
        for row in rows:
            if key in {
                self._normalize(row.get("Chave")),
                self._normalize(row.get("_Id")),
                self._normalize(row.get("Row Id")),
            }:
                raw = str(row.get("Cliente") or row.get("Nome Cliente") or "")
                parts = [
                    self._normalize(part)
                    for part in raw.replace(";", ",").split(",")
                    if self._normalize(part)
                ]
                return set(parts)
        return set()

    @staticmethod
    def _first(row: dict[str, Any], *keys: str) -> Any:
        for key in keys:
            value = row.get(key)
            if value not in (None, ""):
                return value
        return ""

    @staticmethod
    def _to_float(value: Any) -> float:
        text = str(value or "").strip().replace(".", "").replace(",", ".")
        if not text:
            return 0.0
        try:
            return float(text)
        except ValueError:
            return 0.0

    @staticmethod
    def _format_number(value: float) -> str:
        return f"{float(value):.3f}".rstrip("0").rstrip(".")

    def _parse_barcode(self, value: Any) -> tuple[str, str]:
        barcode = re.sub(r"\s+", "", str(value or "").strip().upper())
        if not barcode:
            return "", ""

        # Prefer regex extraction to avoid loading Base de Lotes.
        lot = ""
        short = re.match(r"([A-Z]\d{9})", barcode)
        if short:
            lot = short.group(1)
        else:
            sequence_match = re.match(r"\d*?(\d{4})00[A-Z]", barcode)
            base_match = re.search(r"\d{2}/\d{2}/\d{2}([A-Z]\d{6})", barcode)
            if sequence_match and base_match:
                lot = f"{base_match.group(1)}{int(sequence_match.group(1)):03d}"

        if not lot:
            candidates = []
            try:
                candidates = list(
                    self._provider_rows(
                        "Base de Lotes",
                        search_text=barcode[:20],
                        limit=50,
                    )
                )
            except Exception:
                candidates = []
            known_lots = []
            for row in candidates:
                candidate_lot = str(row.get("Lote") or row.get("Lotes") or "").strip().upper()
                if candidate_lot and candidate_lot not in known_lots:
                    known_lots.append(candidate_lot)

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
            rows = self._provider_rows(
                rule.lookup_table,
                search_text=str(trigger_value or ""),
                limit=100,
            )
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
