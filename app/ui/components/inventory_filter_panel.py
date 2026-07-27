"""Painel de filtros avancados da tela Estoque Atual."""

from __future__ import annotations

from PySide6.QtWidgets import QGridLayout, QLabel, QLineEdit, QVBoxLayout

from app.ui.components.advanced_filter_panel import (
    EMPTY_DATE,
    AdvancedFilterPanel,
)
from app.ui.components.filter_multi_select import FilterMultiSelect

# Compatibilidade com testes existentes
_EMPTY_DATE = EMPTY_DATE


class InventoryFilterPanel(AdvancedFilterPanel):
    """Filtros de estoque com multi-selecao (checkboxes pesquisaveis)."""

    COLUMN_STATUS_FISCAL = "Status Fiscal"
    COLUMN_STATUS_OPERACIONAL = "Status Operacional"
    COLUMN_CLIENTE = "Nome Cliente"
    COLUMN_MATERIAL = "Material"
    COLUMN_DESCRICAO = "Descricao Material"
    COLUMN_NF = "NF"
    COLUMN_DATA_RECEBIMENTO = "Data Recebimento"
    COLUMN_DATA_EXPEDICAO = "Data Expedicao"
    FISCAL_COLUMNS = (
        COLUMN_STATUS_FISCAL,
        "StatusFiscal",
    )

    def __init__(self, parent=None):
        super().__init__("Filtros do estoque", parent)

    def _build_fields(self, root: QVBoxLayout) -> None:
        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)

        self.status_fiscal = self._multi_select("Status fiscal")
        self.status_operacional = self._multi_select("Status operacional")
        self.cliente = self._multi_select("Cliente")
        self.material = self._multi_select("Material")
        self.descricao = self._multi_select("Descrição")
        self.nf = QLineEdit()
        self.nf.setPlaceholderText("Digite a nota fiscal")
        self.nf.setClearButtonEnabled(True)

        self.recebimento_de = self._date_edit()
        self.recebimento_ate = self._date_edit()
        self.expedicao_de = self._date_edit()
        self.expedicao_ate = self._date_edit()

        grid.addWidget(QLabel("Status fiscal"), 0, 0)
        grid.addWidget(self.status_fiscal, 1, 0)
        grid.addWidget(QLabel("Status operacional"), 0, 1)
        grid.addWidget(self.status_operacional, 1, 1)
        grid.addWidget(QLabel("Cliente"), 0, 2)
        grid.addWidget(self.cliente, 1, 2)
        grid.addWidget(QLabel("Material"), 0, 3)
        grid.addWidget(self.material, 1, 3)

        grid.addWidget(QLabel("Descrição"), 2, 0)
        grid.addWidget(self.descricao, 3, 0)
        grid.addWidget(QLabel("Nota fiscal"), 2, 1)
        grid.addWidget(self.nf, 3, 1)
        grid.addWidget(QLabel("Recepção (de)"), 2, 2)
        grid.addWidget(self.recebimento_de, 3, 2)
        grid.addWidget(QLabel("Recepção (até)"), 2, 3)
        grid.addWidget(self.recebimento_ate, 3, 3)

        grid.addWidget(QLabel("Expedição (de)"), 4, 0)
        grid.addWidget(self.expedicao_de, 5, 0)
        grid.addWidget(QLabel("Expedição (até)"), 4, 1)
        grid.addWidget(self.expedicao_ate, 5, 1)

        root.addLayout(grid)

    def set_catalog_options(self, options: dict | None):
        payload = dict(options or {})
        self._fill_multi(self.status_fiscal, payload.get("status_fiscal") or [])
        self._fill_multi(
            self.status_operacional,
            payload.get("status_operacional") or [],
        )
        self._fill_multi(self.cliente, payload.get("clientes") or [])
        self._fill_multi(self.material, payload.get("materiais") or [])
        self._fill_multi(self.descricao, payload.get("descricoes") or [])
        self._catalog_loaded = True

    def populate_values(self, rows: list[dict]):
        sample = list(rows or [])
        # Completa Status fiscal/operacional com o que existe no estoque carregado
        # (mantendo o que ja vier do catalogo/checkboxes marcados).
        fiscal_values = sorted(
            {
                str(row.get(self.COLUMN_STATUS_FISCAL) or "").strip()
                for row in sample
                if str(row.get(self.COLUMN_STATUS_FISCAL) or "").strip()
            },
            key=str.casefold,
        )
        operacional_values = sorted(
            {
                str(row.get(self.COLUMN_STATUS_OPERACIONAL) or "").strip()
                for row in sample
                if str(row.get(self.COLUMN_STATUS_OPERACIONAL) or "").strip()
            },
            key=str.casefold,
        )
        if fiscal_values:
            self._merge_multi(self.status_fiscal, fiscal_values)
        if operacional_values:
            self._merge_multi(self.status_operacional, operacional_values)
        if self._catalog_loaded:
            return
        self._fill_multi(
            self.cliente,
            sorted(
                {
                    str(row.get(self.COLUMN_CLIENTE) or "").strip()
                    for row in sample
                    if str(row.get(self.COLUMN_CLIENTE) or "").strip()
                },
                key=str.casefold,
            ),
        )
        self._fill_multi(
            self.material,
            sorted(
                {
                    str(row.get(self.COLUMN_MATERIAL) or "").strip()
                    for row in sample
                    if str(row.get(self.COLUMN_MATERIAL) or "").strip()
                },
                key=str.casefold,
            ),
        )
        self._fill_multi(
            self.descricao,
            sorted(
                {
                    str(row.get(self.COLUMN_DESCRICAO) or "").strip()
                    for row in sample
                    if str(row.get(self.COLUMN_DESCRICAO) or "").strip()
                },
                key=str.casefold,
            ),
        )

    def selected_filters(self) -> dict:
        return {
            "status_fiscal": self.status_fiscal.selected_values(),
            "status_operacional": self.status_operacional.selected_values(),
            "cliente": self.cliente.selected_values(),
            "material": self.material.selected_values(),
            "descricao": self.descricao.selected_values(),
            "nf": self.nf.text().strip(),
            "recebimento_de": self._date_or_none(self.recebimento_de),
            "recebimento_ate": self._date_or_none(self.recebimento_ate),
            "expedicao_de": self._date_or_none(self.expedicao_de),
            "expedicao_ate": self._date_or_none(self.expedicao_ate),
        }

    def clear_filters(self):
        self._reset_multis(
            self.status_fiscal,
            self.status_operacional,
            self.cliente,
            self.material,
            self.descricao,
        )
        self.nf.clear()
        self._reset_dates(
            self.recebimento_de,
            self.recebimento_ate,
            self.expedicao_de,
            self.expedicao_ate,
        )
        self.filters_changed.emit()

    def _row_matches(self, row: dict, filters: dict) -> bool:
        if not self._matches_fiscal_any(row, filters["status_fiscal"]):
            return False
        if not self._in_ci(
            row, filters["status_operacional"], self.COLUMN_STATUS_OPERACIONAL
        ):
            return False
        if not self._contains_any(row, filters["cliente"], self.COLUMN_CLIENTE):
            return False
        if not self._contains_any(row, filters["material"], self.COLUMN_MATERIAL):
            return False
        if not self._contains_any(row, filters["descricao"], self.COLUMN_DESCRICAO):
            return False
        if filters["nf"] and not self._contains(row, filters["nf"], self.COLUMN_NF):
            return False
        if not self._date_in_range(
            row.get(self.COLUMN_DATA_RECEBIMENTO),
            filters["recebimento_de"],
            filters["recebimento_ate"],
        ):
            return False
        if not self._date_in_range(
            row.get(self.COLUMN_DATA_EXPEDICAO),
            filters["expedicao_de"],
            filters["expedicao_ate"],
        ):
            return False
        return True

    def _merge_multi(self, widget: FilterMultiSelect, values: list[str]) -> None:
        """Mantem opcoes do catalogo e acrescenta o que vier das linhas carregadas."""
        merged: list[str] = []
        seen: set[str] = set()
        for raw in [*widget.options(), *values]:
            text = str(raw or "").strip()
            if not text:
                continue
            key = text.casefold()
            if key in seen:
                continue
            seen.add(key)
            merged.append(text)
        merged.sort(key=str.casefold)
        self._fill_multi(widget, merged)

    @classmethod
    def _matches_fiscal_any(cls, row: dict, expected_values: list[str]) -> bool:
        values = cls._as_value_list(expected_values)
        if not values:
            return True
        return any(cls._matches_fiscal(row, value) for value in values)

    @classmethod
    def _matches_fiscal(cls, row: dict, expected: str) -> bool:
        """AG/RE aceitam codigo curto ou texto (armazenagem/venda)."""
        wanted = str(expected or "").strip()
        if not wanted:
            return True
        code = wanted.upper()
        for column in cls.FISCAL_COLUMNS:
            text = str(row.get(column) or "").strip()
            if not text:
                continue
            if text.casefold() == wanted.casefold():
                return True
            upper = text.upper()
            lowered = text.casefold()
            if code == "AG" and (upper == "AG" or "armaz" in lowered):
                return True
            if code == "RE" and (upper == "RE" or "venda" in lowered):
                return True
        return False
