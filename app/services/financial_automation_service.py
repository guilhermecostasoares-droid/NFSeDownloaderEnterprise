from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any


@dataclass(frozen=True, slots=True)
class FinancialAutomationSummary:
    processed: int = 0
    generated: int = 0
    kept: int = 0
    blocked: int = 0

    def as_dict(self, *, items: list[dict[str, Any]] | None = None) -> dict[str, Any]:
        return {
            "processed": self.processed,
            "generated": self.generated,
            "kept": self.kept,
            "blocked": self.blocked,
            "items": items or [],
        }


class FinancialAutomationService:
    """Gera e confere titulos financeiros a partir das origens operacionais."""

    PAYABLE_SOURCE_TYPES = {"maintenance_order", "contract"}
    RECEIVABLE_SOURCE_TYPES = {"trip", "transport_fiscal_document", "contract"}

    def __init__(self, repository):
        self.repository = repository

    def run_automatic_financial_generation(self, *, limit: int = 300) -> dict[str, Any]:
        items: list[dict[str, Any]] = []
        for order in self.repository.list_records("erp_maintenance_orders", limit=limit):
            items.append(self.ensure_payable_from_maintenance_order(int(order["id"])))
            if len(items) >= int(limit):
                return self._summary(items)

        for contract in self.repository.list_records("erp_contracts", filters={"status": "Ativo"}, limit=limit):
            items.append(self.ensure_title_from_contract(int(contract["id"])))
            if len(items) >= int(limit):
                return self._summary(items)

        for trip in self.repository.list_records("erp_trips", limit=limit):
            items.append(self.ensure_receivable_from_trip(int(trip["id"])))
            if len(items) >= int(limit):
                return self._summary(items)

        for document in self.repository.list_records(
            "erp_transport_fiscal_documents",
            filters={"status": "Emitido"},
            limit=limit,
        ):
            items.append(self.ensure_receivable_from_transport_document(int(document["id"])))
            if len(items) >= int(limit):
                return self._summary(items)

        return self._summary(items)

    def ensure_payable_from_maintenance_order(self, order_id: int) -> dict[str, Any]:
        order = self.repository.find_by_id("erp_maintenance_orders", int(order_id))
        if not order:
            return self._record_block("maintenance_order", order_id, "Ordem de manutencao nao encontrada.")
        title_number = self._maintenance_title(order)
        existing = self._find_title("erp_accounts_payable", title_number)
        if existing:
            self._link_source_field("erp_maintenance_orders", order, "payable_id", existing["id"])
            return self._record_kept(
                source_type="maintenance_order",
                source_id=order_id,
                title_kind="payable",
                title=existing,
                party_id=order.get("supplier_id"),
                message=f"Conta a pagar {title_number} ja existia e foi vinculada a OS.",
            )
        supplier_id = self._optional_int(order.get("supplier_id"))
        amount = self._money(order.get("total_amount"))
        if not supplier_id:
            return self._record_block("maintenance_order", order_id, "OS sem fornecedor para gerar contas a pagar.")
        if amount <= 0:
            return self._record_block("maintenance_order", order_id, "OS sem valor positivo para gerar contas a pagar.")
        title_id = self.repository.create(
            "erp_accounts_payable",
            {
                "title_number": title_number,
                "supplier_id": supplier_id,
                "source_type": "maintenance_order",
                "source_id": str(order_id),
                "cost_center": order.get("cost_center") or "",
                "description": order.get("description") or f"Pagamento automatico da OS {order.get('order_number')}.",
                "amount": amount,
                "due_date": str(order.get("due_at") or order.get("opened_at") or date.today().isoformat())[:10],
                "paid_at": "",
                "status": "Aberto",
            },
        )
        self._link_source_field("erp_maintenance_orders", order, "payable_id", title_id)
        return self._record_generated(
            source_type="maintenance_order",
            source_id=order_id,
            title_kind="payable",
            title=self.repository.find_by_id("erp_accounts_payable", title_id),
            party_id=supplier_id,
            message=f"Conta a pagar {title_number} gerada automaticamente pela OS.",
        )

    def ensure_title_from_contract(self, contract_id: int) -> dict[str, Any]:
        contract = self.repository.find_by_id("erp_contracts", int(contract_id))
        if not contract:
            return self._record_block("contract", contract_id, "Contrato nao encontrado.")
        if str(contract.get("status") or "") != "Ativo":
            return self._record_block("contract", contract_id, "Contrato nao esta ativo.")
        amount = self._money(contract.get("value"))
        party_id = self._optional_int(contract.get("party_id"))
        if not party_id:
            return self._record_block("contract", contract_id, "Contrato sem parte vinculada.")
        if amount <= 0:
            return self._record_block("contract", contract_id, "Contrato sem valor positivo.")

        contract_type = str(contract.get("contract_type") or "").casefold()
        if any(token in contract_type for token in ("cliente", "receita", "comercial", "pagador")):
            table_name = "erp_accounts_receivable"
            title_kind = "receivable"
            party_field = "customer_id"
            status = "Aberto"
            message = "Conta a receber gerada automaticamente pelo contrato."
        else:
            table_name = "erp_accounts_payable"
            title_kind = "payable"
            party_field = "supplier_id"
            status = "Aberto"
            message = "Conta a pagar gerada automaticamente pelo contrato."

        title_number = self._contract_title(contract)
        existing = self._find_title(table_name, title_number)
        if existing:
            return self._record_kept(
                source_type="contract",
                source_id=contract_id,
                title_kind=title_kind,
                title=existing,
                party_id=party_id,
                message=f"Titulo {title_number} ja existia para o contrato.",
            )
        title_id = self.repository.create(
            table_name,
            {
                "title_number": title_number,
                party_field: party_id,
                "source_type": "contract",
                "source_id": str(contract_id),
                "cost_center": contract.get("cost_center") or "",
                "description": contract.get("billing_rule") or message,
                "amount": amount,
                "due_date": str(contract.get("ends_at") or contract.get("starts_at") or date.today().isoformat())[:10],
                "paid_at" if title_kind == "payable" else "received_at": "",
                "status": status,
            },
        )
        return self._record_generated(
            source_type="contract",
            source_id=contract_id,
            title_kind=title_kind,
            title=self.repository.find_by_id(table_name, title_id),
            party_id=party_id,
            message=message,
        )

    def ensure_receivable_from_trip(self, trip_id: int) -> dict[str, Any]:
        trip = self.repository.find_by_id("erp_trips", int(trip_id))
        if not trip:
            return self._record_block("trip", trip_id, "Viagem nao encontrada.")
        title_number = self._trip_title(trip)
        existing = self._find_title("erp_accounts_receivable", title_number)
        if existing:
            return self._record_kept(
                source_type="trip",
                source_id=trip_id,
                title_kind="receivable",
                title=existing,
                party_id=existing.get("customer_id"),
                message=f"Conta a receber {title_number} ja existia para a viagem.",
            )
        customer_id = self._optional_int(trip.get("recipient_id"))
        amount = self._money(trip.get("freight_value"))
        if (not customer_id or amount <= 0) and trip.get("cte_document_ids"):
            customer_id, amount = self._fill_from_trip_documents(trip, customer_id, amount)
        if not customer_id:
            return self._record_block("trip", trip_id, "Viagem sem cliente/pagador para gerar contas a receber.")
        if amount <= 0:
            return self._record_block("trip", trip_id, "Viagem sem valor de frete/CT-e para gerar contas a receber.")
        title_id = self.repository.create(
            "erp_accounts_receivable",
            {
                "title_number": title_number,
                "customer_id": customer_id,
                "source_type": "trip",
                "source_id": str(trip_id),
                "cost_center": "",
                "description": f"Receita automatica da viagem {trip.get('trip_number') or trip_id}.",
                "amount": amount,
                "due_date": str(trip.get("planned_arrival_at") or trip.get("planned_departure_at") or date.today().isoformat())[:10],
                "received_at": "",
                "status": "Faturado",
            },
        )
        return self._record_generated(
            source_type="trip",
            source_id=trip_id,
            title_kind="receivable",
            title=self.repository.find_by_id("erp_accounts_receivable", title_id),
            party_id=customer_id,
            message=f"Conta a receber {title_number} gerada automaticamente pela viagem.",
        )

    def ensure_receivable_from_transport_document(self, document_id: int) -> dict[str, Any]:
        document = self.repository.find_by_id("erp_transport_fiscal_documents", int(document_id))
        if not document:
            return self._record_block("transport_fiscal_document", document_id, "Documento fiscal nao encontrado.")
        if str(document.get("status") or "") != "Emitido":
            return self._record_block("transport_fiscal_document", document_id, "Documento fiscal ainda nao emitido.")
        title_number = self._document_title(document)
        existing = self._find_title("erp_accounts_receivable", title_number)
        if existing:
            return self._record_kept(
                source_type="transport_fiscal_document",
                source_id=document_id,
                title_kind="receivable",
                title=existing,
                party_id=existing.get("customer_id"),
                message=f"Conta a receber {title_number} ja existia para o documento fiscal.",
            )
        customer_id = self._optional_int(document.get("customer_id"))
        amount = self._money(document.get("total_amount"))
        if not customer_id:
            return self._record_block("transport_fiscal_document", document_id, "Documento fiscal sem cliente/pagador.")
        if amount <= 0:
            return self._record_block("transport_fiscal_document", document_id, "Documento fiscal sem valor positivo.")
        title_id = self.repository.create(
            "erp_accounts_receivable",
            {
                "title_number": title_number,
                "customer_id": customer_id,
                "source_type": "transport_fiscal_document",
                "source_id": str(document_id),
                "cost_center": "",
                "description": f"Receita automatica do {document.get('document_type')} {document.get('document_number')}.",
                "amount": amount,
                "due_date": str(document.get("issue_date") or date.today().isoformat())[:10],
                "received_at": "",
                "status": "Faturado",
            },
        )
        return self._record_generated(
            source_type="transport_fiscal_document",
            source_id=document_id,
            title_kind="receivable",
            title=self.repository.find_by_id("erp_accounts_receivable", title_id),
            party_id=customer_id,
            message=f"Conta a receber {title_number} gerada automaticamente pelo documento fiscal.",
        )

    def settle_payable(self, title_id: int, *, paid_at: str | None = None) -> dict[str, Any]:
        return self._settle_title("erp_accounts_payable", int(title_id), "Pago", "paid_at", paid_at)

    def settle_receivable(self, title_id: int, *, received_at: str | None = None) -> dict[str, Any]:
        return self._settle_title("erp_accounts_receivable", int(title_id), "Recebido", "received_at", received_at)

    def due_titles_report(self, *, date_from: str = "", date_to: str = "", limit: int = 500) -> dict[str, Any]:
        payables = self._due_rows("erp_accounts_payable", "payable", date_from=date_from, date_to=date_to, limit=limit)
        receivables = self._due_rows("erp_accounts_receivable", "receivable", date_from=date_from, date_to=date_to, limit=limit)
        total_payable = sum(self._money(row.get("amount")) for row in payables if row.get("status") != "Pago")
        total_receivable = sum(self._money(row.get("amount")) for row in receivables if row.get("status") != "Recebido")
        return {
            "payables": payables,
            "receivables": receivables,
            "total_payable": total_payable,
            "total_receivable": total_receivable,
            "net_cashflow": total_receivable - total_payable,
        }

    def _settle_title(self, table_name: str, title_id: int, status: str, date_field: str, settled_at: str | None) -> dict[str, Any]:
        title = self.repository.find_by_id(table_name, title_id)
        if not title:
            raise ValueError("Titulo financeiro nao encontrado.")
        values = {**title, "status": status, date_field: (settled_at or date.today().isoformat())[:10]}
        self.repository.update(table_name, title_id, values)
        refreshed = self.repository.find_by_id(table_name, title_id) or values
        self._record_item(
            item_type="Baixa",
            status="Resolvido",
            source_type=str(refreshed.get("source_type") or table_name),
            source_id=str(refreshed.get("source_id") or title_id),
            title_kind="payable" if table_name == "erp_accounts_payable" else "receivable",
            title=refreshed,
            party_id=refreshed.get("supplier_id") or refreshed.get("customer_id"),
            message=f"Baixa manual registrada para {refreshed.get('title_number')}.",
        )
        return refreshed

    def _due_rows(self, table_name: str, title_kind: str, *, date_from: str, date_to: str, limit: int) -> list[dict[str, Any]]:
        where = [self.repository.scope_where()]
        parameters: list[Any] = [*self.repository.scope_values()]
        if date_from:
            where.append("due_date >= ?")
            parameters.append(date_from[:10])
        if date_to:
            where.append("due_date <= ?")
            parameters.append(date_to[:10])
        parameters.append(int(limit))
        rows = self.repository.query(
            f"""
            SELECT *, ? AS title_kind
            FROM {table_name}
            WHERE {" AND ".join(where)}
            ORDER BY due_date, id DESC
            LIMIT ?
            """,
            (title_kind, *parameters),
        )
        return [dict(row) for row in rows]

    def _fill_from_trip_documents(self, trip: dict[str, Any], customer_id: int | None, amount: float) -> tuple[int | None, float]:
        for document_id in self._split_ids(trip.get("cte_document_ids")):
            document = self.repository.find_by_id("erp_transport_fiscal_documents", document_id)
            if not document:
                continue
            customer_id = customer_id or self._optional_int(document.get("customer_id"))
            amount = amount or self._money(document.get("total_amount"))
            if customer_id and amount > 0:
                break
        return customer_id, amount

    def _find_title(self, table_name: str, title_number: str) -> dict[str, Any] | None:
        return self.repository.find_by_field(table_name, "title_number", title_number)

    def _link_source_field(self, table_name: str, source: dict[str, Any], field: str, value: Any) -> None:
        if self._optional_int(source.get(field)) == self._optional_int(value):
            return
        self.repository.update_field(table_name, int(source["id"]), field, value)

    def _record_generated(self, *, source_type: str, source_id: Any, title_kind: str, title: dict[str, Any] | None, party_id: Any, message: str) -> dict[str, Any]:
        return self._record_item(
            item_type="Gerado",
            status="Resolvido",
            source_type=source_type,
            source_id=str(source_id),
            title_kind=title_kind,
            title=title or {},
            party_id=party_id,
            message=message,
        )

    def _record_kept(self, *, source_type: str, source_id: Any, title_kind: str, title: dict[str, Any] | None, party_id: Any, message: str) -> dict[str, Any]:
        return self._record_item(
            item_type="Mantido",
            status="Resolvido",
            source_type=source_type,
            source_id=str(source_id),
            title_kind=title_kind,
            title=title or {},
            party_id=party_id,
            message=message,
        )

    def _record_block(self, source_type: str, source_id: Any, message: str) -> dict[str, Any]:
        return self._record_item(
            item_type="Bloqueado",
            status="Aberto",
            source_type=source_type,
            source_id=str(source_id),
            title_kind="",
            title={},
            party_id=None,
            message=message,
        )

    def _record_item(
        self,
        *,
        item_type: str,
        status: str,
        source_type: str,
        source_id: str,
        title_kind: str,
        title: dict[str, Any],
        party_id: Any,
        message: str,
    ) -> dict[str, Any]:
        title_number = str(title.get("title_number") or "").strip().upper()
        self.repository.execute(
            """
            DELETE FROM erp_financial_automation_items
            WHERE company_id = ?
              AND branch_id = ?
              AND source_type = ?
              AND source_id = ?
              AND item_type = ?
              AND title_number = ?
            """,
            (*self.repository.scope_values(), source_type, source_id, item_type, title_number),
        )
        values = {
            "item_type": item_type,
            "status": status,
            "source_type": source_type,
            "source_id": source_id,
            "title_kind": title_kind,
            "title_id": self._optional_int(title.get("id")),
            "title_number": title_number,
            "party_id": self._optional_int(party_id),
            "amount": self._money(title.get("amount")),
            "due_date": str(title.get("due_date") or "")[:10],
            "message": message,
            "resolved_at": date.today().isoformat() if status == "Resolvido" else "",
        }
        item_id = self.repository.create("erp_financial_automation_items", values)
        return self.repository.find_by_id("erp_financial_automation_items", item_id) or values

    def _summary(self, items: list[dict[str, Any]]) -> dict[str, Any]:
        summary = FinancialAutomationSummary(
            processed=len(items),
            generated=sum(1 for item in items if item.get("item_type") == "Gerado"),
            kept=sum(1 for item in items if item.get("item_type") == "Mantido"),
            blocked=sum(1 for item in items if item.get("item_type") == "Bloqueado"),
        )
        return summary.as_dict(items=items)

    @classmethod
    def _maintenance_title(cls, order: dict[str, Any]) -> str:
        order_number = cls._clean_code(order.get("order_number") or order.get("id"))
        return order_number if order_number.startswith("OS-") else f"OS-{order_number}"

    @classmethod
    def _contract_title(cls, contract: dict[str, Any]) -> str:
        return f"CTR-{cls._clean_code(contract.get('contract_number') or contract.get('id'))}"

    @classmethod
    def _trip_title(cls, trip: dict[str, Any]) -> str:
        return f"VIA-{cls._clean_code(trip.get('trip_number') or trip.get('id'))}"

    @classmethod
    def _document_title(cls, document: dict[str, Any]) -> str:
        document_type = cls._clean_code(document.get("document_type") or "DOC")
        document_number = cls._clean_code(document.get("document_number") or document.get("id"))
        return f"DOC-{document_type}-{document_number}"

    @staticmethod
    def _split_ids(value: Any) -> list[int]:
        ids: list[int] = []
        for raw in str(value or "").replace(";", ",").split(","):
            try:
                parsed = int(float(raw.strip()))
            except ValueError:
                continue
            if parsed not in ids:
                ids.append(parsed)
        return ids

    @staticmethod
    def _optional_int(value: Any) -> int | None:
        text = str(value or "").strip()
        if not text:
            return None
        try:
            return int(float(text))
        except ValueError:
            return None

    @staticmethod
    def _money(value: Any) -> float:
        text = str(value or "0").strip()
        if "," in text:
            text = text.replace(".", "").replace(",", ".")
        try:
            return float(text)
        except ValueError:
            return 0.0

    @staticmethod
    def _clean_code(value: Any) -> str:
        text = str(value or "").strip().upper()
        result = []
        for char in text:
            if char.isalnum():
                result.append(char)
            elif char in {"-", "_"}:
                result.append(char)
        return "".join(result) or "AUTO"
