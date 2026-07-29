# Fiscal Minas Gerais - homologacao

Status: catalogo de webservices de homologacao verificado no Expedire.

## NF-e modelo 55

Fonte oficial: SPED MG, pagina "NF-e > Web Services".

Ambiente de homologacao SEF/MG:

- `NFeAutorizacao4`: `https://hnfe.fazenda.mg.gov.br/nfe2/services/NFeAutorizacao4`
- `NFeRetAutorizacao4`: `https://hnfe.fazenda.mg.gov.br/nfe2/services/NFeRetAutorizacao4`
- `NFeConsultaProtocolo4`: `https://hnfe.fazenda.mg.gov.br/nfe2/services/NFeConsultaProtocolo4`
- `NFeInutilizacao4`: `https://hnfe.fazenda.mg.gov.br/nfe2/services/NFeInutilizacao4`
- `NFeStatusServico4`: `https://hnfe.fazenda.mg.gov.br/nfe2/services/NFeStatusServico4`
- `NFeRecepcaoEvento4`: `https://hnfe.fazenda.mg.gov.br/nfe2/services/NFeRecepcaoEvento4`

## NFC-e modelo 65

Fonte oficial: SPED MG, pagina "NFC-e > Web Services".

Ambiente de homologacao SEF/MG:

- `NFeAutorizacao4`: `https://hnfce.fazenda.mg.gov.br/nfce/services/NFeAutorizacao4`
- `NFeRetAutorizacao4`: `https://hnfce.fazenda.mg.gov.br/nfce/services/NFeRetAutorizacao4`
- `NFeConsultaProtocolo4`: `https://hnfce.fazenda.mg.gov.br/nfce/services/NFeConsultaProtocolo4`
- `NFeInutilizacao4`: `https://hnfce.fazenda.mg.gov.br/nfce/services/NFeInutilizacao4`
- `NFeStatusServico4`: `https://hnfce.fazenda.mg.gov.br/nfce/services/NFeStatusServico4`
- `NFeRecepcaoEvento4`: `https://hnfce.fazenda.mg.gov.br/nfce/services/NFeRecepcaoEvento4`

## CT-e modelo 57 e CT-e OS modelo 67

Fonte oficial: SPED MG, pagina "CT-e > Web Services".

Ambiente de homologacao SEF/MG:

- `CTeRecepcaoSincV4`: `https://hcte.fazenda.mg.gov.br/cte/services/CTeRecepcaoSincV4`
- `CTeRecepcaoOSV4`: `https://hcte.fazenda.mg.gov.br/cte/services/CTeRecepcaoOSV4`
- `CTeConsultaV4`: `https://hcte.fazenda.mg.gov.br/cte/services/CTeConsultaV4`
- `CTeStatusServicoV4`: `https://hcte.fazenda.mg.gov.br/cte/services/CTeStatusServicoV4`
- `CTeRecepcaoEventoV4`: `https://hcte.fazenda.mg.gov.br/cte/services/CTeRecepcaoEventoV4`

## MDF-e modelo 58

Fonte oficial: SPED MG informa que os webservices do MDF-e sao disponibilizados
pela SEFAZ/RS, no ambiente nacional autorizador do manifesto.

Ambiente de homologacao SVRS:

- `MDFeRecepcaoSinc`: `https://mdfe-homologacao.svrs.rs.gov.br/ws/MDFeRecepcaoSinc/MDFeRecepcaoSinc.asmx`
- `MDFeConsultaProtocolo`: `https://mdfe-homologacao.svrs.rs.gov.br/ws/MDFeConsultaProtocolo/MDFeConsultaProtocolo.asmx`
- `MDFeStatusServico`: `https://mdfe-homologacao.svrs.rs.gov.br/ws/MDFeStatusServico/MDFeStatusServico.asmx`
- `MDFeRecepcaoEvento`: `https://mdfe-homologacao.svrs.rs.gov.br/ws/MDFeRecepcaoEvento/MDFeRecepcaoEvento.asmx`

## Verificacao local

```powershell
.\venv\Scripts\python.exe scripts\verify_mg_fiscal_webservices.py
```

Resultado esperado:

```text
Catalogo fiscal MG OK: 21 endpoints de homologacao verificados.
```

## Condicoes para teste real

- empresa credenciada na SEF/MG para o documento;
- certificado A1 da empresa/filial instalado no Expedire;
- serie de homologacao cadastrada;
- XML fiscal oficial completo e assinado conforme MOC do documento;
- chamadas feitas somente em `homologacao` ate concluir a validacao.

