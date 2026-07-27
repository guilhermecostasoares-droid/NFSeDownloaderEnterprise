"""Agregacoes para dashboards BI de estoque e transportes."""

from __future__ import annotations

from collections import defaultdict
from typing import Any


def parse_peso(value: Any) -> float:
    if isinstance(value, (int, float)):
        return float(value)
    text = str(value or "").strip()
    if not text:
        return 0.0
    cleaned = text.replace("kg", "").replace("KG", "").replace(" ", "")
    if "," in cleaned and "." in cleaned:
        cleaned = cleaned.replace(".", "").replace(",", ".")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def format_peso(value: float) -> str:
    return f"{value:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def unique_sorted(rows: list[dict], *keys: str) -> list[str]:
    values: list[str] = []
    seen: set[str] = set()
    for row in rows:
        for key in keys:
            text = str(row.get(key) or "").strip()
            if not text:
                continue
            marker = text.casefold()
            if marker in seen:
                continue
            seen.add(marker)
            values.append(text)
    values.sort(key=str.casefold)
    return values


def status_breakdown(
    rows: list[dict],
    *,
    status_key: str,
    peso_key: str,
) -> list[dict[str, Any]]:
    buckets: dict[str, dict[str, Any]] = {}
    for row in rows:
        status = str(row.get(status_key) or "").strip() or "(sem status)"
        bucket = buckets.setdefault(
            status,
            {"status": status, "peso": 0.0, "lotes": 0, "count": 0},
        )
        bucket["peso"] += parse_peso(row.get(peso_key))
        bucket["lotes"] += 1
        bucket["count"] += 1
    items = sorted(buckets.values(), key=lambda item: (-item["peso"], item["status"].casefold()))
    total_peso = sum(item["peso"] for item in items) or 1.0
    for item in items:
        item["percent"] = round(100.0 * item["peso"] / total_peso, 1)
    return items


def pivot_cliente_status(
    rows: list[dict],
    *,
    cliente_key: str,
    status_key: str,
    peso_key: str,
) -> tuple[list[str], list[dict[str, Any]]]:
    statuses = unique_sorted(rows, status_key)
    if not statuses:
        statuses = ["(sem status)"]

    matrix: dict[str, dict[str, dict[str, float]]] = defaultdict(
        lambda: defaultdict(lambda: {"peso": 0.0, "lotes": 0.0})
    )
    for row in rows:
        cliente = str(row.get(cliente_key) or "").strip() or "(sem cliente)"
        status = str(row.get(status_key) or "").strip() or "(sem status)"
        cell = matrix[cliente][status]
        cell["peso"] += parse_peso(row.get(peso_key))
        cell["lotes"] += 1.0

    output: list[dict[str, Any]] = []
    for cliente in sorted(matrix.keys(), key=str.casefold):
        row_data: dict[str, Any] = {"Cliente": cliente}
        total_peso = 0.0
        total_lotes = 0.0
        for status in statuses:
            cell = matrix[cliente].get(status) or {"peso": 0.0, "lotes": 0.0}
            row_data[f"{status}|peso"] = cell["peso"]
            row_data[f"{status}|lotes"] = int(cell["lotes"])
            total_peso += cell["peso"]
            total_lotes += cell["lotes"]
        row_data["Total|peso"] = total_peso
        row_data["Total|lotes"] = int(total_lotes)
        output.append(row_data)
    return statuses, output


def consolidate_estoque(rows: list[dict]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, ...], dict[str, Any]] = {}
    for row in rows:
        key = (
            str(row.get("NF") or "").strip(),
            str(row.get("Material") or "").strip(),
            str(row.get("Nome Cliente") or "").strip(),
            str(row.get("Status Operacional") or "").strip(),
            str(row.get("Status Fiscal") or "").strip(),
        )
        target = groups.get(key)
        if target is None:
            target = {
                "Nota Fiscal": key[0],
                "Material": key[1],
                "Descricao": str(row.get("Descricao Material") or "").strip(),
                "ClienteNF": key[2],
                "Status Fiscal": key[4],
                "Status Operacional": key[3],
                "PesoLote": 0.0,
                "Lotes": 0,
            }
            groups[key] = target
        target["PesoLote"] += parse_peso(row.get("Peso Atual"))
        target["Lotes"] += 1
    result = list(groups.values())
    result.sort(
        key=lambda item: (
            str(item.get("ClienteNF") or "").casefold(),
            str(item.get("Material") or ""),
        )
    )
    return result


def consolidate_transportes(rows: list[dict]) -> list[dict[str, Any]]:
    groups: dict[tuple[str, ...], dict[str, Any]] = {}
    for row in rows:
        key = (
            str(row.get("Cliente") or "").strip(),
            str(row.get("Destino") or "").strip(),
            str(row.get("Status Transporte") or row.get("Status") or "").strip(),
            str(row.get("Operacoes") or "").strip(),
            str(row.get("Transportadora") or "").strip(),
        )
        target = groups.get(key)
        if target is None:
            target = {
                "Cliente": key[0],
                "Destino": key[1],
                "Status": key[2],
                "Operacoes": key[3],
                "Transportadora": key[4],
                "Peso": 0.0,
                "Transportes": 0,
                "Lotes": 0,
                "NFs": 0,
            }
            groups[key] = target
        target["Peso"] += parse_peso(row.get("Peso"))
        target["Transportes"] += 1
        target["Lotes"] += int(parse_peso(row.get("Qtd Lotes")))
        target["NFs"] += int(parse_peso(row.get("Qtd NFs")))
    result = list(groups.values())
    result.sort(
        key=lambda item: (
            str(item.get("Cliente") or "").casefold(),
            str(item.get("Destino") or "").casefold(),
        )
    )
    return result
