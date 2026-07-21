"""Assinatura XMLDSig do RPS ABRASF (InfDeclaracaoPrestacaoServico)."""

from __future__ import annotations

import re
from pathlib import Path

from lxml import etree
from signxml import XMLSigner, methods

ABRASF_NS = "http://www.abrasf.org.br/nfse.xsd"
DSIG_NS = "http://www.w3.org/2000/09/xmldsig#"


class RpsSignerError(RuntimeError):
    pass


class _AbrasfXmlSigner(XMLSigner):
    """ABRASF 2.04 ainda especifica RSA-SHA1 / SHA1 no layout clássico."""

    def check_deprecated_methods(self):
        return


def sign_rps_xml(
    xml: str,
    *,
    certificate_pem: str | Path,
    private_key_pem: str | Path,
) -> str:
    """
    Assina InfDeclaracaoPrestacaoServico e insere Signature como irmã
    (padrão ABRASF tcDeclaracaoPrestacaoServico).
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
        inf = root.find(f".//{{{ABRASF_NS}}}InfDeclaracaoPrestacaoServico")
        if inf is None:
            raise RpsSignerError("XML do RPS sem InfDeclaracaoPrestacaoServico.")
        reference_uri = inf.get("Id")
        if not reference_uri:
            raise RpsSignerError("InfDeclaracaoPrestacaoServico sem atributo Id.")

        signer = _AbrasfXmlSigner(
            method=methods.enveloped,
            signature_algorithm="rsa-sha1",
            digest_algorithm="sha1",
            c14n_algorithm="http://www.w3.org/TR/2001/REC-xml-c14n-20010315",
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
            raise RpsSignerError("Assinatura XMLDSig não foi gerada.")

        parent = signature.getparent()
        if parent is not None:
            parent.remove(signature)

        inf_signed = signed.find(f".//{{{ABRASF_NS}}}InfDeclaracaoPrestacaoServico")
        if inf_signed is None:
            raise RpsSignerError("InfDeclaracaoPrestacaoServico ausente após assinatura.")
        inf_signed.addnext(signature)

        xml_out = etree.tostring(
            signed,
            encoding="utf-8",
            xml_declaration=True,
        ).decode("utf-8")
        return _normalize_signature_namespaces(xml_out)
    except RpsSignerError:
        raise
    except Exception as error:
        raise RpsSignerError(f"Falha ao assinar o RPS: {error}") from error


def _normalize_signature_namespaces(xml: str) -> str:
    """Remove prefixo ds: da Signature (vários provedores ABRASF rejeitam)."""
    xml = re.sub(
        r'\sxmlns:(?:ds|ns\d+)="http://www\.w3\.org/2000/09/xmldsig#"',
        f' xmlns="{DSIG_NS}"',
        xml,
    )
    for prefix in ("ds", "ns0", "ns1", "ns2"):
        xml = xml.replace(f"<{prefix}:", "<").replace(f"</{prefix}:", "</")
    xml = re.sub(r'\sxmlns=""', "", xml)
    if "<Signature" in xml and f'xmlns="{DSIG_NS}"' not in xml.split("<Signature", 1)[1][:160]:
        xml = xml.replace("<Signature", f'<Signature xmlns="{DSIG_NS}"', 1)
    return xml
