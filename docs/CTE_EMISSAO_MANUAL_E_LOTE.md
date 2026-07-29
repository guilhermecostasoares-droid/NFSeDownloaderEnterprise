# CT-e: emissao manual e em lote

Esta etapa deixa o Expedire preparado para criar rascunhos de CT-e em homologacao por dois modos.

## Modo manual

- O operador preenche os dados fiscais do CT-e diretamente na tela `CT-e manual`.
- Pode selecionar um perfil CT-e da filial para preencher dados padrao.
- O rascunho e gravado em `erp_transport_fiscal_documents` como `document_type = CT-e`, `status = Rascunho` e `environment = homologacao`.

Campos minimos validados:

- CNPJ e IE do emitente;
- UF, serie, CFOP, CST, modal e tipo de servico;
- documento do tomador, remetente e destinatario;
- valor do frete maior que zero.

Quando o tomador nao for informado explicitamente, o sistema tenta resolver pelo cadastro de partes. Se o papel do tomador for `remetente` ou `destinatario`, usa o documento correspondente informado no formulario.

## Modo lote por NF-e

A tela `CT-e em lote` recebe uma ou mais chaves de NF-e e permite:

- criar `um CT-e para cada NF-e`;
- criar `um CT-e para todas as NF-e`;
- ratear o valor total do frete por `peso da NF-e` ou por `volume da NF-e`;
- gerar uma previa de valores por CT-e antes da criacao;
- permitir que o operador edite o valor de cada CT-e antes de gravar os rascunhos;
- selecionar perfil padrao da filial;
- informar tomador, CFOP, CST e demais campos fiscais complementares.
- informar uma vez os dados comuns aplicados a todos os CT-e do lote, como numero do transporte, placa do veiculo e observacoes gerais.

Para cada chave, o Expedire procura o XML em `xml_folder`, tenta importar os dados da NF-e e, quando houver XML, autopreenche:

- chave, numero, serie e modelo da NF-e;
- emitente/remetente;
- destinatario;
- valor total da NF-e;
- peso bruto, peso liquido e volumes;

No rateio por peso, a base e sempre o peso de cada NF-e importada. Exemplo: frete total de 900,00 para tres NF-e com 10.000 kg cada uma gera tres CT-e de 300,00, pois cada nota representa um terco do peso total das notas.

O valor calculado e apenas uma sugestao inicial. Antes de criar o lote, a tela exibe uma lista editavel no formato:

`chave|numero NF|peso NF-e|volumes|valor CT-e`

O operador pode alterar o ultimo campo de cada linha. Na criacao final, o Expedire usa os valores conferidos nessa lista.
- itens em JSON;
- caminho e hash do XML.

O sistema tambem cria/atualiza automaticamente participantes em `erp_parties` para emitente, destinatario e transportadora encontrada no XML.

## Tabelas

- `erp_cte_profiles`: perfis CT-e por empresa/filial.
- `erp_cte_batch_jobs`: controle dos lotes de criacao.
- `erp_cte_linked_invoices`: NF-e vinculadas aos CT-e criados, com frete rateado.
- `erp_transport_fiscal_documents`: rascunhos CT-e criados para emissao fiscal.

## Observacao fiscal

Esta etapa cria rascunhos e payloads estruturados para homologacao. A transmissao oficial continua usando a camada fiscal ja existente de certificado A1, assinatura, catalogo de webservices por UF/provedor e chamadas SOAP oficiais.
