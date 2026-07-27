"""Cliente HTTP legado para integracao do Terminal Expedire."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

API_BASE = "https://www.appsheet.com/api/v2/apps"


class AppSheetError(RuntimeError):
    """Erro retornado pela integracao do Terminal."""


class AppSheetClient:
    def __init__(
        self,
        app_id: str,
        application_access_key: str,
        *,
        locale: str = "pt-BR",
        timezone: str = "America/Sao_Paulo",
        timeout: int = 120,
    ):
        if not app_id:
            raise AppSheetError("App ID do Terminal não configurado.")
        if not application_access_key:
            raise AppSheetError("Application Access Key do Terminal não configurada.")

        self.app_id = app_id
        self.application_access_key = application_access_key
        self.locale = locale
        self.timezone = timezone
        self.timeout = timeout

    def _endpoint(self, table_name: str, operation: str) -> str:
        table_segment = urllib.parse.quote(table_name, safe="")
        operation_segment = urllib.parse.quote(operation, safe="")
        return f"{API_BASE}/{self.app_id}/tables/{table_segment}/{operation_segment}"

    def _request(self, table_name: str, operation: str, payload: dict[str, Any]) -> Any:
        url = self._endpoint(table_name, operation)
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(url, data=body, method="POST")
        request.add_header("ApplicationAccessKey", self.application_access_key)
        request.add_header("Content-Type", "application/json")

        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read().decode("utf-8")
                if not raw:
                    return None
                return json.loads(raw)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise AppSheetError(
                f"Terminal {operation} em '{table_name}' falhou (HTTP {exc.code}): {detail}"
            ) from exc
        except urllib.error.URLError as exc:
            raise AppSheetError(f"Falha de rede ao acessar Terminal: {exc}") from exc

    def _base_properties(self, *, selector: str | None = None) -> dict[str, Any]:
        properties: dict[str, Any] = {
            "Locale": self.locale,
            "Timezone": self.timezone,
        }
        if selector:
            properties["Selector"] = selector
        return properties

    def find(
        self,
        table_name: str,
        *,
        selector: str | None = None,
        keys: list[dict[str, Any]] | None = None,
    ) -> list[dict[str, Any]]:
        payload = {
            "Properties": self._base_properties(selector=selector),
            "Rows": keys or [],
        }
        result = self._request(table_name, "Find", payload)
        if result is None:
            return []
        if isinstance(result, list):
            return result
        if isinstance(result, dict):
            rows = result.get("Rows")
            if isinstance(rows, list):
                return rows
        raise AppSheetError(f"Resposta inesperada em Find('{table_name}').")

    def add(self, table_name: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return self._rows_response(table_name, "Add", rows)

    def edit(self, table_name: str, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return self._rows_response(table_name, "Edit", rows)

    def delete(self, table_name: str, keys: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return self._rows_response(table_name, "Delete", keys)

    def invoke_action(
        self,
        table_name: str,
        action_name: str,
        keys: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        return self._rows_response(table_name, action_name, keys)

    def _rows_response(
        self,
        table_name: str,
        operation: str,
        rows: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        payload = {
            "Properties": self._base_properties(),
            "Rows": rows,
        }
        result = self._request(table_name, operation, payload)
        if result is None:
            return []
        if isinstance(result, list):
            return result
        if isinstance(result, dict):
            response_rows = result.get("Rows")
            if isinstance(response_rows, list):
                return response_rows
        raise AppSheetError(f"Resposta inesperada em {operation}('{table_name}').")
