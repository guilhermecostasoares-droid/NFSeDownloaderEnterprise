# Prontidao fiscal de transporte

Status atual: o Expedire possui controle cadastral e gerencial inicial para
documentos fiscais e uma camada tecnica de preparacao para homologacao. Ainda
nao deve ser tratado como emissor fiscal pronto para producao.

## Ja implementado

- Cadastro unico de partes para clientes, fornecedores, transportadoras,
  terceiros e pagadores.
- Controle inicial de documentos fiscais em
  `erp_transport_fiscal_documents`.
- Campos de controle para CT-e, CT-e OS, MDF-e, CIOT, SOT, NF-e, NFC-e e NFS-e.
- Vinculos gerenciais com cliente, transportadora, veiculo, condutor, origem,
  XML, PDF, status e valor.
- Persistencia multiempresa/multifilial no schema `erp_*`.
- Cadastro de metadados de certificado A1 por filial em
  `erp_fiscal_certificates`.
- Controle de serie/numeracao de homologacao em `erp_fiscal_series`.
- Historico tecnico em `erp_fiscal_emission_attempts`.
- Validacao minima de payload obrigatorio por tipo de documento.
- Geracao de XML tecnico de homologacao do Expedire e assinatura XMLDSig local
  para validar certificado/assinatura antes da integracao SEFAZ.
- Catalogo de webservices fiscais por documento, operacao, UF, ambiente e
  provedor, com suporte a overrides por configuracao.
- Cliente SOAP 1.2 com mTLS A1 para chamadas oficiais de homologacao.
- Registro de chamadas, retornos, protocolo, chave e rejeicoes em
  `erp_fiscal_emission_attempts`.
- Geracao de XML oficial para operacoes auxiliares de homologacao:
  status, consulta, inutilizacao, cancelamento/evento e encerramento MDF-e.
- Catalogo de Minas Gerais verificado para NF-e, NFC-e, CT-e, CT-e OS e MDF-e.
- Criacao de CT-e por dois modos: manual e lote por chaves de NF-e.
- Lote CT-e com opcao de um documento por NF-e ou um CT-e consolidado para todas as NF-e.
- Rateio do frete total por peso da NF-e ou volume da NF-e, com vinculo das NF-e importadas.
- Previa editavel por NF-e antes da criacao dos CT-e, permitindo ajuste manual do valor de cada documento.
- Campos comuns de lote aplicados a todos os CT-e: numero do transporte, placa do veiculo e observacoes gerais.
- Tela de sincronizacao de CT-e emitidos por filial/CNPJ, ambiente, serie e periodo.
- Sincronizacao historica por XML local, distribuicao DF-e por NSU e consulta CT-e por chave.
- Estado de ultimo NSU em `erp_cte_sync_states` por filial/CNPJ/ambiente/serie.
- Controle de viagens separado da base de transportes do terminal, apto a vincular CT-e, MDF-e, CIOT e contratos com terceiros.
- Cadastro de rotas por CEP, endereco, cidade/UF ou coordenadas, com distancia calculada ou informada.
- Criacao assistida de viagem a partir de CT-e, solicitando apenas dados faltantes.
- Perfis CT-e por filial para padronizar emitente, serie, CFOP, CST, modal, tipo de servico e tomador.
- Bloqueio de ambiente de producao nesta fase.

## Ainda nao implementado como emissao fiscal

- Formulario fiscal completo por layout oficial de CT-e.
- Geracao final do XML CT-e completo conforme layout oficial para autorizacao, a partir dos rascunhos/payloads.
- Formulario fiscal completo por layout oficial de MDF-e.
- Formulario fiscal completo por layout oficial de NF-e.
- Formulario fiscal completo por layout oficial de NFC-e.
- SOT, quando aplicavel ao processo operacional/fiscal definido.
- Validacao por UF, regime tributario, CFOP/CST/CSOSN, tomador, remetente,
  destinatario, expedidor, recebedor e componentes de frete.
- Assinatura XML fiscal oficial por leiaute MOC.
- Geracao do XML fiscal oficial por layout MOC de cada documento antes do envio.
- Envio oficial de homologacao validado contra cada autorizador UF/provedor.
- Envio para ambiente de producao.
- Consulta de status/autorizacao.
- Cancelamento, inutilizacao, encerramento e demais eventos fiscais.
- DACTE, DAMDFE, DANFE e DANFCE oficiais.
- Controle de serie, numeracao e contingencia.
- Homologacao real contra o autorizador fiscal por filial/certificado A1.

## Fontes oficiais de layout

- CT-e: Portal SVRS/ENCAT, MOC CT-e 4.00 e schemas publicados em 2026.
- NF-e/NFC-e: Portal SVRS, MOC NF-e/NFC-e 7.00 e pacotes de schemas vigentes.
- MDF-e: Portal SVRS, MOC MDF-e 3.00b e notas tecnicas vigentes.
- NFS-e Nacional: portal gov.br NFS-e, documentacao de producao e homologacao.

## Condicao para liberar operadores

Operadores podem usar as telas atuais para cadastrar e controlar documentos,
mas nao para emitir documentos fiscais autorizados.

Para liberar emissao real, cada documento precisa passar por:

1. definicao do provedor fiscal ou emissao direta SEFAZ;
2. parametrizacao por empresa/filial;
3. formulario completo com validacoes obrigatorias;
4. geracao e assinatura do XML;
5. homologacao no ambiente fiscal;
6. autorizacao, cancelamento e eventos testados;
7. armazenamento de XML/PDF oficial;
8. trilha de auditoria e controle de numeracao.

## Operacoes webservice modeladas

- NF-e/NFC-e: status, autorizacao, retorno da autorizacao, consulta,
  inutilizacao, evento e cancelamento.
- CT-e/CT-e OS: status, autorizacao sincronizada, consulta, evento,
  cancelamento e inutilizacao.
- MDF-e: status, autorizacao sincronizada, retorno da autorizacao, consulta,
  evento, cancelamento, encerramento e consulta de nao encerrados.
- CIOT/SOT: roteamento por provedor externo configuravel. Nao ha autorizador
  SEFAZ nacional unico catalogado no Expedire.

Minas Gerais esta detalhado em `docs/FISCAL_MINAS_GERAIS_HOMOLOGACAO.md`.
