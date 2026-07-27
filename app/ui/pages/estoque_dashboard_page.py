"""Dashboard BI de estoque (filtros laterais + pivot + tabelas)."""

from __future__ import annotations

from typing import Any

from app.services.appsheet.bi_dashboard_service import (
    consolidate_estoque,
    format_peso,
    parse_peso,
    unique_sorted,
)
from app.services.appsheet.estoque_atual import ESTOQUE_ATUAL_TABLE
from app.ui.pages.bi_dashboard_base import BiDashboardPage
from app.ui.workers.appsheet_worker import AppSheetWorker


class EstoqueDashboardPage(BiDashboardPage):
    TABLE_NAME = ESTOQUE_ATUAL_TABLE
    PAGE_TITLE = "Dashboard de Estoque"
    PAGE_SUBTITLE = (
        "Visão analítica por cliente, material e status operacional — "
        "filtros laterais atualizam o pivot e as tabelas."
    )
    STATUS_KEY = "Status Operacional"
    PESO_KEY = "Peso Atual"
    CLIENTE_KEY = "Nome Cliente"

    def _wire_sidebar_filters(self) -> None:
        self.sidebar.add_multi_filter("cliente", "ClienteNF")
        self.sidebar.add_multi_filter("material", "CodMaterial")
        self.sidebar.add_multi_filter("descricao", "Descricao")
        self.sidebar.add_multi_filter("uf", "UF")
        self.sidebar.add_multi_filter("cidade", "Cidade")
        self.sidebar.add_multi_filter("localizacao", "Localização")
        self.sidebar.add_multi_filter("status_fiscal", "Status Fiscal")
        self.sidebar.add_multi_filter("status_operacional", "Status Operacional")
        self.sidebar.add_text_filter("nf", "Nota Fiscal", "Digite a NF")
        self.sidebar.status_checklist.value_header.setText("PesoLote")
        self.sidebar.donut.set_title("Status Operacional")

    def refresh(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        self.refresh_button.setEnabled(False)
        self.status_label.setText("Carregando dados…")

        def operation():
            estoque = self.controller.fetch_rows(ESTOQUE_ATUAL_TABLE, limit=None) or []
            clientes = self.controller.fetch_rows("Clientes", limit=None) or []
            return self._enrich_with_clientes(estoque, clientes)

        worker = AppSheetWorker(operation, self)
        worker.succeeded.connect(self._on_rows_loaded)
        worker.failed.connect(self._on_load_failed)
        worker.finished_safe.connect(self._on_worker_finished)
        self._worker = worker
        worker.start()

    @staticmethod
    def _enrich_with_clientes(
        estoque: list[dict],
        clientes: list[dict],
    ) -> list[dict]:
        by_name: dict[str, dict] = {}
        for row in clientes:
            name = str(
                row.get("CLIENTE")
                or row.get("Nome")
                or row.get("Nome Cliente")
                or row.get("Cliente")
                or ""
            ).strip()
            if not name:
                continue
            by_name[name.casefold()] = row
        enriched: list[dict] = []
        for row in estoque:
            item = dict(row)
            name = str(item.get("Nome Cliente") or "").strip()
            cliente = by_name.get(name.casefold()) if name else None
            if cliente:
                item["UF"] = str(cliente.get("UF") or "").strip()
                item["Cidade"] = str(
                    cliente.get("Cidade") or cliente.get("Mun") or ""
                ).strip()
            else:
                item.setdefault("UF", "")
                item.setdefault("Cidade", "")
            enriched.append(item)
        return enriched

    def _populate_filter_options(self, rows: list[dict]) -> None:
        self.sidebar.set_multi_options("cliente", unique_sorted(rows, "Nome Cliente"))
        self.sidebar.set_multi_options("material", unique_sorted(rows, "Material"))
        self.sidebar.set_multi_options(
            "descricao", unique_sorted(rows, "Descricao Material")
        )
        self.sidebar.set_multi_options("uf", unique_sorted(rows, "UF"))
        self.sidebar.set_multi_options("cidade", unique_sorted(rows, "Cidade"))
        self.sidebar.set_multi_options(
            "localizacao", unique_sorted(rows, "Localizacao Atual")
        )
        self.sidebar.set_multi_options(
            "status_fiscal", unique_sorted(rows, "Status Fiscal")
        )
        self.sidebar.set_multi_options(
            "status_operacional", unique_sorted(rows, "Status Operacional")
        )

    def _filter_rows(self, rows: list[dict]) -> list[dict]:
        cliente = self.sidebar.multi_values("cliente")
        material = self.sidebar.multi_values("material")
        descricao = self.sidebar.multi_values("descricao")
        uf = self.sidebar.multi_values("uf")
        cidade = self.sidebar.multi_values("cidade")
        localizacao = self.sidebar.multi_values("localizacao")
        status_fiscal = self.sidebar.multi_values("status_fiscal")
        status_operacional = self.sidebar.multi_values("status_operacional")
        nf = self.sidebar.text_value("nf")

        output: list[dict] = []
        for row in rows:
            if not self._match_multi(row, cliente, "Nome Cliente"):
                continue
            if not self._match_multi(row, material, "Material"):
                continue
            if not self._match_multi(row, descricao, "Descricao Material"):
                continue
            if not self._match_multi(row, uf, "UF"):
                continue
            if not self._match_multi(row, cidade, "Cidade"):
                continue
            if not self._match_multi(row, localizacao, "Localizacao Atual"):
                continue
            if not self._match_multi(row, status_fiscal, "Status Fiscal"):
                continue
            if not self._match_multi(row, status_operacional, "Status Operacional"):
                continue
            if not self._match_contains(row, nf, "NF"):
                continue
            output.append(row)
        return output

    def _build_mid_rows(self, rows: list[dict]) -> tuple[list[str], list[list[Any]]]:
        consolidated = consolidate_estoque(rows)
        headers = [
            "Nota Fiscal",
            "Material",
            "Descricao",
            "ClienteNF",
            "Status Fiscal",
            "Status Operacional",
            "PesoLote",
            "Lotes",
        ]
        table_rows: list[list[Any]] = []
        total_peso = 0.0
        total_lotes = 0
        for item in consolidated:
            peso = float(item.get("PesoLote") or 0)
            lotes = int(item.get("Lotes") or 0)
            total_peso += peso
            total_lotes += lotes
            table_rows.append(
                [
                    item.get("Nota Fiscal") or "",
                    item.get("Material") or "",
                    item.get("Descricao") or "",
                    item.get("ClienteNF") or "",
                    item.get("Status Fiscal") or "",
                    item.get("Status Operacional") or "",
                    format_peso(peso),
                    str(lotes),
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
                    "",
                    format_peso(total_peso),
                    str(total_lotes),
                ]
            )
        self.mid_table.set_title("Consolidado por NF / Material / Status")
        return headers, table_rows

    def _build_detail_rows(self, rows: list[dict]) -> tuple[list[str], list[list[Any]]]:
        headers = [
            "Lote",
            "NF",
            "Material",
            "Descricao",
            "Cliente",
            "Cidade",
            "UF",
            "Status Fiscal",
            "Status Operacional",
            "Localizacao",
            "Peso Atual",
            "Data Recebimento",
            "Transporte Saida",
        ]
        table_rows: list[list[Any]] = []
        for row in rows[:500]:
            table_rows.append(
                [
                    row.get("Lote") or "",
                    row.get("NF") or "",
                    row.get("Material") or "",
                    row.get("Descricao Material") or "",
                    row.get("Nome Cliente") or "",
                    row.get("Cidade") or "",
                    row.get("UF") or "",
                    row.get("Status Fiscal") or "",
                    row.get("Status Operacional") or "",
                    row.get("Localizacao Atual") or "",
                    format_peso(parse_peso(row.get("Peso Atual"))),
                    row.get("Data Recebimento") or "",
                    row.get("Transporte Saida") or "",
                ]
            )
        self.detail_table.set_title(
            f"Detalhe dos lotes ({min(len(rows), 500)} de {len(rows)})"
        )
        return headers, table_rows
