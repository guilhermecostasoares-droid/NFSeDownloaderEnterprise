"""Dashboard BI de transportes (filtros laterais + pivot + tabelas)."""

from __future__ import annotations

from typing import Any

from app.services.appsheet.bi_dashboard_service import (
    consolidate_transportes,
    format_peso,
    parse_peso,
    unique_sorted,
)
from app.services.appsheet.transportes_terminal import TRANSPORTES_TERMINAL_TABLE
from app.ui.pages.bi_dashboard_base import BiDashboardPage


class TransportesDashboardPage(BiDashboardPage):
    TABLE_NAME = TRANSPORTES_TERMINAL_TABLE
    PAGE_TITLE = "Dashboard de Transportes"
    PAGE_SUBTITLE = (
        "Painel analítico de transportes por cliente, destino e status — "
        "use os filtros laterais para drill-down."
    )
    STATUS_KEY = "Status Transporte"
    PESO_KEY = "Peso"
    CLIENTE_KEY = "Cliente"

    def _wire_sidebar_filters(self) -> None:
        self.sidebar.add_multi_filter("status", "Status")
        self.sidebar.add_multi_filter("operacoes", "Operações")
        self.sidebar.add_multi_filter("transportadora", "Transportadora")
        self.sidebar.add_multi_filter("destino", "Destino")
        self.sidebar.add_multi_filter("cliente", "Cliente")
        self.sidebar.add_multi_filter("motorista", "Motorista")
        self.sidebar.add_text_filter("transporte", "Transporte", "Número do transporte")
        self.sidebar.add_date_filter("prevista_de", "Previsão de embarque (de)")
        self.sidebar.add_date_filter("prevista_ate", "Previsão de embarque (até)")
        self.sidebar.status_checklist.value_header.setText("Peso")
        self.sidebar.donut.set_title("Status Transporte")

    def _populate_filter_options(self, rows: list[dict]) -> None:
        self.sidebar.set_multi_options(
            "status", unique_sorted(rows, "Status Transporte", "Status")
        )
        self.sidebar.set_multi_options("operacoes", unique_sorted(rows, "Operacoes"))
        self.sidebar.set_multi_options(
            "transportadora", unique_sorted(rows, "Transportadora")
        )
        self.sidebar.set_multi_options("destino", unique_sorted(rows, "Destino"))
        self.sidebar.set_multi_options("cliente", unique_sorted(rows, "Cliente"))
        self.sidebar.set_multi_options("motorista", unique_sorted(rows, "Motorista"))

    def _filter_rows(self, rows: list[dict]) -> list[dict]:
        status = self.sidebar.multi_values("status")
        operacoes = self.sidebar.multi_values("operacoes")
        transportadora = self.sidebar.multi_values("transportadora")
        destino = self.sidebar.multi_values("destino")
        cliente = self.sidebar.multi_values("cliente")
        motorista = self.sidebar.multi_values("motorista")
        transporte = self.sidebar.text_value("transporte")
        prevista_de = self.sidebar.date_value("prevista_de")
        prevista_ate = self.sidebar.date_value("prevista_ate")

        output: list[dict] = []
        for row in rows:
            if not self._match_multi(row, status, "Status Transporte", "Status"):
                continue
            if not self._match_multi(row, operacoes, "Operacoes", "Operações"):
                continue
            if not self._match_multi(row, transportadora, "Transportadora"):
                continue
            if not self._match_multi(row, destino, "Destino"):
                continue
            if not self._match_multi(row, cliente, "Cliente"):
                continue
            if not self._match_multi(row, motorista, "Motorista"):
                continue
            if not self._match_contains(
                row, transporte, "Transporte", "TransporteId", "NumeroTransporte"
            ):
                continue
            if not self._match_date_range(
                row, prevista_de, prevista_ate, "Data Prevista", "DataPrevista"
            ):
                continue
            output.append(row)
        return output

    def _build_mid_rows(self, rows: list[dict]) -> tuple[list[str], list[list[Any]]]:
        consolidated = consolidate_transportes(rows)
        headers = [
            "Cliente",
            "Destino",
            "Status",
            "Operacoes",
            "Transportadora",
            "Peso",
            "Transportes",
            "Lotes",
            "NFs",
        ]
        table_rows: list[list[Any]] = []
        total_peso = 0.0
        total_transportes = 0
        total_lotes = 0
        total_nfs = 0
        for item in consolidated:
            peso = float(item.get("Peso") or 0)
            transportes = int(item.get("Transportes") or 0)
            lotes = int(item.get("Lotes") or 0)
            nfs = int(item.get("NFs") or 0)
            total_peso += peso
            total_transportes += transportes
            total_lotes += lotes
            total_nfs += nfs
            table_rows.append(
                [
                    item.get("Cliente") or "",
                    item.get("Destino") or "",
                    item.get("Status") or "",
                    item.get("Operacoes") or "",
                    item.get("Transportadora") or "",
                    format_peso(peso),
                    str(transportes),
                    str(lotes),
                    str(nfs),
                ]
            )
        if table_rows:
            table_rows.append(
                [
                    "Total geral",
                    "",
                    "",
                    "",
                    "",
                    format_peso(total_peso),
                    str(total_transportes),
                    str(total_lotes),
                    str(total_nfs),
                ]
            )
        self.mid_table.set_title("Consolidado por Cliente / Destino / Status")
        return headers, table_rows

    def _build_detail_rows(self, rows: list[dict]) -> tuple[list[str], list[list[Any]]]:
        headers = [
            "Transporte",
            "Operacoes",
            "Status",
            "Data Prevista",
            "Cliente",
            "Destino",
            "Transportadora",
            "Motorista",
            "Peso",
            "Qtd Lotes",
            "Qtd NFs",
            "Cavalo",
            "Carreta",
        ]
        table_rows: list[list[Any]] = []
        for row in rows[:500]:
            table_rows.append(
                [
                    row.get("Transporte") or "",
                    row.get("Operacoes") or "",
                    row.get("Status Transporte") or "",
                    row.get("Data Prevista") or "",
                    row.get("Cliente") or "",
                    row.get("Destino") or "",
                    row.get("Transportadora") or "",
                    row.get("Motorista") or "",
                    format_peso(parse_peso(row.get("Peso"))),
                    row.get("Qtd Lotes") or "",
                    row.get("Qtd NFs") or "",
                    row.get("Cavalo") or "",
                    row.get("Carreta") or "",
                ]
            )
        self.detail_table.set_title(
            f"Detalhe dos transportes ({min(len(rows), 500)} de {len(rows)})"
        )
        return headers, table_rows
