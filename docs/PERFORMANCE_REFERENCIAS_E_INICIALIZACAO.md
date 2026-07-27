# Performance de referencias e inicializacao

## Estado aplicado

- Related/detail: `TerminalService.find_related` resolve referencias por valores no cache (`find_rows_by_values`) antes de qualquer fallback limitado. Isso evita varredura completa quando o usuario abre uma linha com filhos relacionados.
- SAP terminal: resolucao de transporte, notas fiscais, motorista e veiculo passou a usar `_rows_by_values`, com busca por colunas-chave e fallback limitado por `search_text`.
- Upsert de vinculos SAP: a checagem de existencia agora busca somente as chaves recebidas no lote de importacao, em vez de carregar a tabela inteira.
- Inicializacao: o warmup pos-login ficou restrito a conexao e cadastros essenciais (`Users`, `Operadores Ativos`). Filtros de estoque e agenda do dia foram diferidos para carregamento sob demanda pela tela.

## Pontos monitorados

- Dashboards agregados ainda podem carregar conjuntos maiores porque precisam calcular visoes completas.
- Importadores de planilha ainda fazem leitura ampla durante reconciliacao; isso ocorre em fluxo explicito de carga, nao na navegacao de detalhes.
- `WindowScheduleService` ainda recebe a base de janelas completa ao sugerir vagas de descarga, mas a tabela e pequena e o fluxo e acionado por evento especifico.

## Regra operacional

Referencias de tela devem procurar por chave/valor e carregar somente as linhas relacionadas ao registro visivel. Cargas completas ficam restritas a sincronizacao, importacao, relatorios agregados e reconstrucoes deliberadas de cache.
