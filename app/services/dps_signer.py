"""Assinatura XMLDSig da DPS (NFS-e Nacional).

A SEFIN rejeita prefixos de namespace (E1228). A Signature deve usar
xmlns default do XMLDSig, sem prefixo ds:.
"""

from __future__ import annotations

import re
from pathlib import Path

from lxml import etree
from signxml import XMLSigner, methods

NFSE_NS = "http://www.sped.fazenda.gov.br/nfse"
DSIG_NS = "http://www.w3.org/2000/09/xmldsig#"


class DpsSignerError(RuntimeError):
    pass


def sign_dps_xml(xml: str, *, certificate_pem: str | Path, private_key_pem: str | Path) -> str:
    """
    Assina o elemento infDPS e insere Signature como irmã (após infDPS),
    sem prefixos de namespace (exigência SEFIN E1228).
    """
    try:
        cert_path = Path(certificate_pem)
        key_path = Path(private_key_pem)
        cert_data = (
            cert_path.read_bytes() if cert_path.exists() else str(certificate_pem).encode()
        )
        key_data = (
            key_path.read_bytes() if key_path.exists() else str(private_key_pem).encode()
        )

        root = etree.fromstring(xml.encode("utf-8"))
        inf = root.find(f"{{{NFSE_NS}}}infDPS")
        if inf is None:
            raise DpsSignerError("XML da DPS sem elemento infDPS.")
        reference_uri = inf.get("Id")
        if not reference_uri:
            raise DpsSignerError("infDPS sem atributo Id.")

        signer = XMLSigner(
            method=methods.enveloped,
            signature_algorithm="rsa-sha256",
            digest_algorithm="sha256",
            c14n_algorithm="http://www.w3.org/2001/10/xml-exc-c14n#",
        )
        signed = signer.sign(
            root,
            key=key_data,
            cert=cert_data,
            reference_uri=f"#{reference_uri}",
        )
        signature = signed.find(f"{{{DSIG_NS}}}Signature")
        if signature is None:
            signature = signed.find(f".//{{{DSIG_NS}}}Signature")
        if signature is None:
            raise DpsSignerError("Assinatura XMLDSig não foi gerada.")

        parent = signature.getparent()
        if parent is not None:
            parent.remove(signature)

        dps_root = signed
        inf_signed = dps_root.find(f"{{{NFSE_NS}}}infDPS")
        if inf_signed is None:
            raise DpsSignerError("infDPS ausente após assinatura.")
        inf_signed.addnext(signature)

        etree.cleanup_namespaces(dps_root)
        xml_out = etree.tostring(
            dps_root,
            encoding="utf-8",
            xml_declaration=True,
        ).decode("utf-8")
        return _strip_namespace_prefixes(xml_out)
    except DpsSignerError:
        raise
    except Exception as error:
        raise DpsSignerError(f"Falha ao assinar a DPS: {error}") from error


def _strip_namespace_prefixes(xml: str) -> str:
    """Remove prefixos (ns0:, ds:, etc.) mantendo xmlns default nas raízes."""
    xml = re.sub(
        r'\sxmlns:(?:ds|ns\d+)="http://www\.w3\.org/2000/09/xmldsig#"',
        f' xmlns="{DSIG_NS}"',
        xml,
    )
    xml = re.sub(
        r'\sxmlns:(?:ns\d+|n)="http://www\.sped\.fazenda\.gov\.br/nfse"',
        f' xmlns="{NFSE_NS}"',
        xml,
    )
    for prefix in ("ds", "ns0", "ns1", "ns2", "n"):
        xml = xml.replace(f"<{prefix}:", "<").replace(f"</{prefix}:", "</")
    xml = re.sub(r'\sxmlns=""', "", xml)
    # Garante xmlns do XMLDSig na Signature se o strip removeu a declaração
    if "<Signature" in xml and f'xmlns="{DSIG_NS}"' not in xml.split("<Signature", 1)[1][:120]:
        xml = xml.replace(
            "<Signature",
            f'<Signature xmlns="{DSIG_NS}"',
            1,
        )
    return xml
