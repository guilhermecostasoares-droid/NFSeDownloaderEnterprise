"""Verifica o catalogo de webservices fiscais de Minas Gerais em homologacao."""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.services.fiscal_webservice_catalog import resolve_fiscal_endpoint  # noqa: E402

CHECKS = (
    ("NF-e", "status", "https://hnfe.fazenda.mg.gov.br/nfe2/services/NFeStatusServico4"),
    ("NF-e", "authorize", "https://hnfe.fazenda.mg.gov.br/nfe2/services/NFeAutorizacao4"),
    ("NF-e", "ret_authorize", "https://hnfe.fazenda.mg.gov.br/nfe2/services/NFeRetAutorizacao4"),
    ("NF-e", "query", "https://hnfe.fazenda.mg.gov.br/nfe2/services/NFeConsultaProtocolo4"),
    ("NF-e", "inutilize", "https://hnfe.fazenda.mg.gov.br/nfe2/services/NFeInutilizacao4"),
    ("NF-e", "cancel", "https://hnfe.fazenda.mg.gov.br/nfe2/services/NFeRecepcaoEvento4"),
    ("NFC-e", "status", "https://hnfce.fazenda.mg.gov.br/nfce/services/NFeStatusServico4"),
    ("NFC-e", "authorize", "https://hnfce.fazenda.mg.gov.br/nfce/services/NFeAutorizacao4"),
    ("NFC-e", "ret_authorize", "https://hnfce.fazenda.mg.gov.br/nfce/services/NFeRetAutorizacao4"),
    ("NFC-e", "query", "https://hnfce.fazenda.mg.gov.br/nfce/services/NFeConsultaProtocolo4"),
    ("NFC-e", "inutilize", "https://hnfce.fazenda.mg.gov.br/nfce/services/NFeInutilizacao4"),
    ("NFC-e", "cancel", "https://hnfce.fazenda.mg.gov.br/nfce/services/NFeRecepcaoEvento4"),
    ("CT-e", "status", "https://hcte.fazenda.mg.gov.br/cte/services/CTeStatusServicoV4"),
    ("CT-e", "authorize", "https://hcte.fazenda.mg.gov.br/cte/services/CTeRecepcaoSincV4"),
    ("CT-e", "query", "https://hcte.fazenda.mg.gov.br/cte/services/CTeConsultaV4"),
    ("CT-e", "cancel", "https://hcte.fazenda.mg.gov.br/cte/services/CTeRecepcaoEventoV4"),
    ("CT-e OS", "authorize", "https://hcte.fazenda.mg.gov.br/cte/services/CTeRecepcaoOSV4"),
    ("MDF-e", "status", "https://mdfe-homologacao.svrs.rs.gov.br/ws/MDFeStatusServico/MDFeStatusServico.asmx"),
    ("MDF-e", "authorize", "https://mdfe-homologacao.svrs.rs.gov.br/ws/MDFeRecepcaoSinc/MDFeRecepcaoSinc.asmx"),
    ("MDF-e", "query", "https://mdfe-homologacao.svrs.rs.gov.br/ws/MDFeConsultaProtocolo/MDFeConsultaProtocolo.asmx"),
    ("MDF-e", "close", "https://mdfe-homologacao.svrs.rs.gov.br/ws/MDFeRecepcaoEvento/MDFeRecepcaoEvento.asmx"),
)


def main() -> int:
    failures = []
    for document_type, operation, expected_url in CHECKS:
        endpoint = resolve_fiscal_endpoint(
            document_type=document_type,
            operation=operation,
            uf="MG",
            environment="homologacao",
        )
        if endpoint.url != expected_url:
            failures.append(
                f"{document_type}/{operation}: esperado {expected_url}, obtido {endpoint.url}"
            )
    if failures:
        print("Catalogo fiscal MG inconsistente:")
        for failure in failures:
            print(f"- {failure}")
        return 1
    print(f"Catalogo fiscal MG OK: {len(CHECKS)} endpoints de homologacao verificados.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

