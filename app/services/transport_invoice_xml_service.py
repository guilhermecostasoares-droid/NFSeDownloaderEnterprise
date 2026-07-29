"""Importacao de NF-e por chave para o transporte de descarga."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET


class TransportInvoiceXmlError(RuntimeError):
    pass


class TransportInvoiceXmlService:
    def __init__(
        self,
        config: dict[str, Any],
        row_provider: Callable[[str], list[dict]],
        certificate_password: str = "",
    ):
        self.config = config
        self.row_provider = row_provider
        self.certificate_password = certificate_password

    def import_by_access_key(self, transport: dict[str, Any], access_key: str) -> dict[str, Any]:
        key = "".join(char for char in str(access_key or "") if char.isdigit())
        if len(key) != 44:
            raise TransportInvoiceXmlError("A chave da NF-e deve conter 44 digitos.")
        transport_id = str(transport.get("TransporteId") or "").strip()
        if not transport_id:
            raise TransportInvoiceXmlError("Transporte sem identificacao.")

        content, source = self._find_xml(transport, key)
        if content:
            values = self._parse_xml(content)
            parsed_key = str(values.get("ChaveAcesso") or "")
            if parsed_key and parsed_key != key:
                raise TransportInvoiceXmlError("O XML localizado pertence a outra chave de NF-e.")
            values.update({
                "NotaFiscalId": key,
                "ChaveAcesso": key,
                "TransporteId": transport_id,
                "XMLArquivo": source,
                "XMLHash": hashlib.sha256(content).hexdigest(),
                "XMLStatus": "Importado",
                "XMLImportadoEm": datetime.now().isoformat(timespec="seconds"),
                "Status": values.get("Status") or "Importada",
            })
            return values

        return {
            "NotaFiscalId": key,
            "TransporteId": transport_id,
            "ChaveAcesso": key,
            "Numero": str(int(key[25:34])),
            "Serie": str(int(key[22:25])),
            "Modelo": key[20:22],
            "XMLStatus": "Pendente",
            "Status": "Aguardando XML",
        }

    def _find_xml(self, transport: dict[str, Any], key: str) -> tuple[bytes | None, str]:
        transport_keys = {
            str(transport.get(column) or "").strip().casefold()
            for column in ("TransporteId", "NumeroTransporte", "IdLegado")
            if str(transport.get(column) or "").strip()
        }
        candidate_names = []
        try:
            xml_rows = self.row_provider("XML Notas Fiscais") or []
        except Exception:
            xml_rows = []
        for row in xml_rows:
            row_transport = str(row.get("Transporte") or "").strip().casefold()
            row_key = "".join(char for char in str(row.get("ChaveAcesso") or "") if char.isdigit())
            if row_key == key or (row_transport and row_transport in transport_keys):
                candidate_names.append(str(row.get("Arquivo XML") or row.get("Arquivo") or "").strip())

        roots = []
        for raw in (
            self.config.get("xml_folder"),
            Path.cwd() / "downloads" / "xml",
        ):
            path = Path(raw) if raw else None
            if path and path.exists() and path not in roots:
                roots.append(path)

        for name in candidate_names:
            direct = Path(name)
            if direct.exists() and direct.is_file():
                return direct.read_bytes(), str(direct)
            basename = direct.name
            if basename:
                for root in roots:
                    matches = list(root.rglob(basename))
                    if matches:
                        return matches[0].read_bytes(), str(matches[0])

        for root in roots:
            for path in root.rglob("*.xml"):
                if key in path.name:
                    return path.read_bytes(), str(path)

        from app.services.sefaz_nfe_distribution_service import (
            SefazNfeDistributionService,
            distribution_settings,
        )

        settings = distribution_settings(self.config)
        if bool(settings.get("enabled", True)) and (
            settings.get("certificate_path") or self.config.get("certificate_path", "")
        ):
            document = SefazNfeDistributionService(
                self.config,
                self.certificate_password,
            ).fetch_by_access_key(key)
            root = Path(self.config.get("xml_folder", "") or Path.cwd() / "downloads" / "xml")
            target = root / "nfe" / f"{key}.xml"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(document.content)
            return document.content, str(target)
        return None, candidate_names[0] if candidate_names else ""

    @staticmethod
    def _parse_xml(content: bytes) -> dict[str, Any]:
        try:
            root = ET.fromstring(content)
        except ET.ParseError as exc:
            raise TransportInvoiceXmlError(f"XML da NF-e invalido: {exc}") from exc

        inf = _first_element(root, "infNFe")
        if inf is None:
            raise TransportInvoiceXmlError("O arquivo nao contem uma NF-e (infNFe).")
        ide = _first_element(inf, "ide")
        emit = _first_element(inf, "emit")
        dest = _first_element(inf, "dest")
        total = _first_element(inf, "ICMSTot")
        transp = _first_element(inf, "transp")
        transporter = _first_element(transp, "transporta") if transp is not None else None
        vehicle = _first_element(transp, "veicTransp") if transp is not None else None
        volumes = list(_elements(transp, "vol")) if transp is not None else []
        items = []
        for det in _elements(inf, "det"):
            product = _first_element(det, "prod")
            items.append({
                "item": det.attrib.get("nItem", ""),
                "codigo": _text(product, "cProd"),
                "descricao": _text(product, "xProd"),
                "ncm": _text(product, "NCM"),
                "cfop": _text(product, "CFOP"),
                "unidade": _text(product, "uCom"),
                "quantidade": _text(product, "qCom"),
                "valorUnitario": _text(product, "vUnCom"),
                "valorTotal": _text(product, "vProd"),
            })

        raw_text = content.decode("utf-8", errors="replace")
        access_key = str(inf.attrib.get("Id") or "").removeprefix("NFe")
        return {
            "ChaveAcesso": access_key,
            "Numero": _text(ide, "nNF"),
            "Serie": _text(ide, "serie"),
            "Modelo": _text(ide, "mod"),
            "NaturezaOperacao": _text(ide, "natOp"),
            "DataEmissao": _text(ide, "dhEmi") or _text(ide, "dEmi"),
            "EmitenteCNPJ": _text(emit, "CNPJ") or _text(emit, "CPF"),
            "EmitenteNome": _text(emit, "xNome"),
            "EmitenteIE": _text(emit, "IE"),
            **_address_values(emit, "enderEmit", "Emitente"),
            "DestinatarioCNPJ": _text(dest, "CNPJ") or _text(dest, "CPF"),
            "DestinatarioNome": _text(dest, "xNome"),
            "DestinatarioIE": _text(dest, "IE"),
            **_address_values(dest, "enderDest", "Destinatario"),
            "ValorProdutos": _text(total, "vProd"),
            "ValorFrete": _text(total, "vFrete"),
            "ValorSeguro": _text(total, "vSeg"),
            "ValorDesconto": _text(total, "vDesc"),
            "ValorIPI": _text(total, "vIPI"),
            "ValorICMS": _text(total, "vICMS"),
            "ValorTotal": _text(total, "vNF"),
            "PesoLiquido": sum(_decimal(_text(vol, "pesoL")) for vol in volumes),
            "PesoBruto": sum(_decimal(_text(vol, "pesoB")) for vol in volumes),
            "Volumes": sum(_decimal(_text(vol, "qVol")) for vol in volumes),
            "TransportadoraCNPJ": _text(transporter, "CNPJ") or _text(transporter, "CPF"),
            "TransportadoraNome": _text(transporter, "xNome"),
            "PlacaVeiculo": _text(vehicle, "placa"),
            "UFVeiculo": _text(vehicle, "UF"),
            "ItensJSON": json.dumps(items, ensure_ascii=False),
            "XMLConteudo": raw_text if len(raw_text) <= 45000 else "",
        }


def _local_name(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _elements(parent, name):
    if parent is None:
        return []
    return [element for element in parent.iter() if _local_name(element.tag) == name]


def _first_element(parent, name):
    matches = _elements(parent, name)
    return matches[0] if matches else None


def _text(parent, name):
    element = _first_element(parent, name)
    return str(element.text or "").strip() if element is not None else ""


def _address_values(parent, address_tag, prefix):
    address = _first_element(parent, address_tag)
    parts = [_text(address, key) for key in ("xLgr", "nro", "xCpl", "xBairro", "CEP")]
    return {
        f"{prefix}Endereco": ", ".join(part for part in parts if part),
        f"{prefix}Logradouro": _text(address, "xLgr"),
        f"{prefix}NumeroEndereco": _text(address, "nro"),
        f"{prefix}Bairro": _text(address, "xBairro"),
        f"{prefix}CEP": _text(address, "CEP"),
        f"{prefix}MunicipioCodigo": _text(address, "cMun"),
        f"{prefix}Municipio": _text(address, "xMun"),
        f"{prefix}UF": _text(address, "UF"),
    }


def _decimal(value):
    try:
        return float(str(value or "0").replace(",", "."))
    except ValueError:
        return 0.0
