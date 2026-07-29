from __future__ import annotations

from typing import Any

import requests


class PostalCodeService:
    """Consulta CEP em provedor publico e devolve campos normalizados."""

    def __init__(self, *, session_factory=requests.Session):
        self.session_factory = session_factory

    def lookup(self, postal_code: str) -> dict[str, Any]:
        digits = "".join(char for char in str(postal_code or "") if char.isdigit())
        if len(digits) != 8:
            return {}
        session = self.session_factory()
        try:
            response = session.get(f"https://viacep.com.br/ws/{digits}/json/", timeout=8)
            response.raise_for_status()
            data = response.json()
        except Exception:
            return {}
        finally:
            session.close()
        if not isinstance(data, dict) or data.get("erro"):
            return {}
        return {
            "zip": digits,
            "street": str(data.get("logradouro") or "").strip(),
            "district": str(data.get("bairro") or "").strip(),
            "city": str(data.get("localidade") or "").strip(),
            "state": str(data.get("uf") or "").strip().upper()[:2],
            "municipality_code": str(data.get("ibge") or "").strip(),
        }
