from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Literal

import requests

SapTerminalOperation = Literal["M", "R", "E", "B", "C"]


class SapTerminalApiError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        payload: dict[str, Any] | None = None,
        headers: dict[str, Any] | None = None,
        status_code: int | None = None,
        response_text: str = "",
    ):
        self.message = message
        self.payload = payload
        self.headers = headers or {}
        self.status_code = status_code
        self.response_text = response_text
        super().__init__(self._format_message())

    def _format_message(self) -> str:
        parts = [self.message]
        if self.status_code is not None:
            parts.append(f"HTTP: {self.status_code}")
        if self.payload:
            parts.append(
                "Payload enviado ao SAP:\n"
                + json.dumps(self.payload, ensure_ascii=False, indent=2)
            )
        if self.headers:
            parts.append(
                "Headers enviados ao SAP:\n"
                + json.dumps(self._safe_headers(), ensure_ascii=False, indent=2)
            )
        if self.response_text:
            parts.append(f"Resposta bruta SAP:\n{self.response_text[:4000]}")
        return "\n\n".join(parts)

    def _safe_headers(self) -> dict[str, Any]:
        safe = dict(self.headers)
        authorization = str(safe.get("Authorization") or "").strip()
        if authorization:
            safe["Authorization"] = f"{authorization.split()[0]} ***presente***"
        return safe


@dataclass(slots=True)
class SapTerminalConfig:
    url: str = (
        "https://integrationqas.arcelormittal.com.br/RESTAdapter/"
        "TERMINAIS/ImportacaoEmMassa"
    )
    terminal: str = "TERMINAL"
    node: str = "BMG-TERMINAL"
    origin: str = "TERMINAL"
    timeout: int = 60


@dataclass(slots=True)
class SapTerminalItem:
    operation: SapTerminalOperation
    operation_date: date | str | None = None
    invoice_number: str = ""
    transport: str = ""
    plate: str = ""
    invoice_date: date | str | None = None
    ag_re: str = ""
    material: str = ""
    batch: str = ""
    quantity: Decimal | float | int | str | None = None
    unit: str = ""
    gross_weight: Decimal | float | int | str | None = None
    weight_unit: str = ""
    block: bool | str = False
    block_reason: str = ""
    observation: str = ""
    terminal: str = ""
    node: str = ""


@dataclass(slots=True)
class SapTerminalResponseRow:
    status: str = ""
    error: str = ""
    data: dict[str, Any] | None = None

    @property
    def ok(self) -> bool:
        return self.status.upper() == "OK"


class SapTerminalApiClient:
    """Cliente da interface REST dos Terminais SAP/Fiori.

    O PDF "Interfaces dos Terminais" define um endpoint unico e diferencia as
    chamadas pela tag Operacao: M, R, E, B ou C.
    """

    def __init__(
        self,
        config: SapTerminalConfig | None = None,
        *,
        session: requests.Session | None = None,
        auth: Any | None = None,
        headers: dict[str, str] | None = None,
    ):
        self.config = config or SapTerminalConfig()
        self.session = session or requests.Session()
        self.session.headers.update(
            {
                "Accept": "application/json",
                "Content-Type": "application/json",
                "User-Agent": "ExpedireEnterprise/1.0",
            }
        )
        if headers:
            self.session.headers.update(headers)
        if auth is not None:
            self.session.auth = auth

    def close(self) -> None:
        self.session.close()

    def list_block_reasons(self) -> list[dict[str, Any]]:
        return [row.data or {} for row in self.submit([SapTerminalItem(operation="M")])]

    def consult_invoice(
        self,
        *,
        invoice_number: str,
        transport: str = "",
        plate: str = "",
        operation_date: date | str | None = None,
    ) -> list[SapTerminalResponseRow]:
        return self.submit(
            [
                SapTerminalItem(
                    operation="C",
                    operation_date=operation_date,
                    invoice_number=invoice_number,
                    transport=transport,
                    plate=plate,
                )
            ]
        )

    def submit(self, items: Iterable[SapTerminalItem]) -> list[SapTerminalResponseRow]:
        payload = self.build_payload(items, self.config)
        request_headers = {
            key: value
            for key, value in self.session.headers.items()
            if key.lower() in {"authorization", "accept", "content-type", "user-agent"}
        }
        try:
            response = self.session.post(
                self.config.url,
                json=payload,
                timeout=self.config.timeout,
            )
        except requests.RequestException as error:
            raise SapTerminalApiError(
                f"Falha de comunicacao com SAP Fiori: {error}",
                payload=payload,
                headers=request_headers,
            ) from error

        if response.status_code in {401, 403}:
            raise SapTerminalApiError(
                "SAP Fiori recusou as credenciais da interface.",
                payload=payload,
                headers=request_headers,
                status_code=response.status_code,
                response_text=response.text or "",
            )
        if not response.ok:
            raise SapTerminalApiError(
                f"SAP Fiori retornou HTTP {response.status_code}.",
                payload=payload,
                headers=request_headers,
                status_code=response.status_code,
                response_text=response.text or "",
            )

        rows = self._parse_rows(response)
        errors = [row.error for row in rows if row.status.upper() == "NOK" and row.error]
        if errors:
            raise SapTerminalApiError(
                "; ".join(errors),
                payload=payload,
                headers=request_headers,
                status_code=response.status_code,
                response_text=response.text or "",
            )
        return rows

    @classmethod
    def build_payload(
        cls,
        items: Iterable[SapTerminalItem],
        config: SapTerminalConfig | None = None,
    ) -> dict[str, Any]:
        cfg = config or SapTerminalConfig()
        rows = [cls._item_to_row(item, cfg) for item in items]
        if not rows:
            raise SapTerminalApiError("Informe ao menos uma operacao SAP.")
        operations = {str(row.get("Operacao") or "").strip().upper() for row in rows}
        if len(operations) != 1:
            raise SapTerminalApiError("Nao e permitido mesclar operacoes SAP na mesma mensagem.")
        return {"Origem": cfg.origin, "Rows": rows}

    @classmethod
    def _item_to_row(cls, item: SapTerminalItem, config: SapTerminalConfig) -> dict[str, str]:
        operation = str(item.operation or "").strip().upper()
        if operation not in {"M", "R", "E", "B", "C"}:
            raise SapTerminalApiError(f"Operacao SAP invalida: {operation!r}.")

        row = {
            "Operacao": operation,
            "DataOperacao": cls._format_date(item.operation_date),
            "Terminal": item.terminal or config.terminal,
            "No": item.node or config.node,
            "NotaFiscal": cls._digits(item.invoice_number, width=9),
            "Transporte": cls._digits(item.transport, width=10) if item.transport else "",
            "Placa": cls._format_plate(item.plate),
            "DataNotaFiscal": cls._format_date(item.invoice_date),
            "AgRe": str(item.ag_re or "").strip().upper(),
            "Material": cls._digits(item.material, width=18) if item.material else "",
            "Lote": str(item.batch or "").strip(),
            "Quantidade": cls._format_decimal(item.quantity),
            "UnidadeMedida": str(item.unit or "").strip().upper(),
            "PesoBruto": cls._format_decimal(item.gross_weight),
            "UnidadePeso": str(item.weight_unit or "").strip().upper(),
            "Bloquear": "X" if item.block is True or str(item.block).upper() == "X" else "",
            "MotivoBloqueio": str(item.block_reason or "").strip(),
            "Observacao": str(item.observation or "").strip(),
        }
        cls._validate_required(row)
        if operation == "M":
            return {"Operacao": "M"}
        return row

    @staticmethod
    def _validate_required(row: dict[str, str]) -> None:
        operation = row["Operacao"]
        required_by_operation = {
            "R": (
                "DataOperacao",
                "Terminal",
                "No",
                "NotaFiscal",
                "Transporte",
                "Placa",
                "DataNotaFiscal",
                "AgRe",
                "Material",
                "Lote",
                "Quantidade",
                "UnidadeMedida",
            ),
            "E": (
                "DataOperacao",
                "Terminal",
                "No",
                "NotaFiscal",
                "Material",
                "Lote",
                "Quantidade",
                "UnidadeMedida",
            ),
            "B": (
                "DataOperacao",
                "Terminal",
                "No",
                "NotaFiscal",
                "AgRe",
                "Material",
                "Lote",
                "Quantidade",
                "UnidadeMedida",
                "Bloquear",
                "MotivoBloqueio",
                "Observacao",
            ),
            "C": ("DataOperacao", "Terminal", "No", "NotaFiscal"),
        }
        for field in required_by_operation.get(operation, ()):
            if not str(row.get(field) or "").strip():
                raise SapTerminalApiError(
                    f"Campo obrigatorio ausente para operacao {operation}: {field}."
                )

    @staticmethod
    def _format_date(value: date | str | None) -> str:
        if value in (None, ""):
            return ""
        if isinstance(value, datetime):
            return value.strftime("%Y%m%d")
        if isinstance(value, date):
            return value.strftime("%Y%m%d")
        text = str(value).strip()
        if len(text) == 8 and text.isdigit():
            return text
        for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d.%m.%Y"):
            try:
                return datetime.strptime(text, fmt).strftime("%Y%m%d")
            except ValueError:
                continue
        raise SapTerminalApiError(f"Data invalida para SAP: {text!r}.")

    @staticmethod
    def _format_decimal(value: Decimal | float | int | str | None) -> str:
        if value in (None, ""):
            return ""
        text = str(value).strip().replace(",", ".")
        try:
            number = Decimal(text)
        except InvalidOperation as error:
            raise SapTerminalApiError(f"Numero invalido para SAP: {value!r}.") from error
        return f"{number.quantize(Decimal('0.01')):.2f}"

    @staticmethod
    def _format_plate(value: Any) -> str:
        text = str(value or "").strip().upper()
        compact = text.replace("-", "").replace(" ", "")
        if len(compact) == 7 and compact[:3].isalpha():
            return f"{compact[:3]}-{compact[3:]}"
        return text

    @staticmethod
    def _digits(value: Any, *, width: int | None = None) -> str:
        digits = "".join(char for char in str(value or "") if char.isdigit())
        if not digits:
            return ""
        return digits.zfill(width) if width else digits

    @staticmethod
    def _parse_rows(response: requests.Response) -> list[SapTerminalResponseRow]:
        try:
            data = response.json()
        except ValueError as error:
            raise SapTerminalApiError("SAP Fiori nao retornou JSON valido.") from error
        rows = data.get("Rows") if isinstance(data, dict) else None
        if not isinstance(rows, list):
            raise SapTerminalApiError("SAP Fiori retornou JSON sem a lista Rows.")
        parsed: list[SapTerminalResponseRow] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            parsed.append(
                SapTerminalResponseRow(
                    status=str(row.get("Status") or "").strip(),
                    error=str(row.get("Erro") or "").strip(),
                    data=row,
                )
            )
        return parsed
