# Lotes Operacionais

## Objetivo

A consulta SAP Fiori pode retornar o mesmo lote fisico em mais de uma nota
(remessa para armazenagem, devolucao simbolica, NF de venda). No Expedire o
lote fisico deve existir uma unica vez; a relacao com NFs e muitos-para-muitos.

## Estruturas principais

- `Notas Fiscais`: entidade documental (XML/SAP/emissao).
- `Lotes Operacionais`: estado atual do lote fisico. **Chave = `Lote`** (unico).
  Sempre reflete a NF vigente (`NFAtual`) e o estado de patio.
- `Notas Fiscais do Lote`: vinculo lote x NF. **Chave = `Lote|NF`**
  (`LoteNotaFiscalId`). Permite o mesmo lote em NFs diferentes sem duplicar o
  estoque.
- `Eventos do Lote`: timeline operacional (entrada, movimentacao, anomalia,
  reclassificacao, saida, ...). Fonte unica de anomalias/reclassificacoes.
- `Imagens`: evidencias filhas de `Eventos do Lote` via `EventoId`
  (tipos Anomalia/Avaria/Reclassificacao).

## Fluxo SAP (descarga)

1. Expedire envia a consulta com as NFs do transporte (em descarga, **uma**
   chamada com todas as notas).
2. SAP devolve a lista de lotes de cada NF.
3. Upsert em `Lotes Operacionais` (insere se o lote ainda nao existir; atualiza
   NF/material/peso se ja existir) e **acrescenta** o `TransporteId` na coluna
   lista `Transportes`.
4. Upsert em `Notas Fiscais do Lote` (par lote+NF unico).

Na montagem de carga (programacao), ao alocar o lote em um transporte de
carregamento, o mesmo `TransporteId` e acrescentado a `Transportes`.

A coluna `Transportes` substitui `TransporteEntrada` / `TransporteSaida`: um
lote pode entrar e sair mais de uma vez, entao a lista acumula todos os IDs.
No detalhe do lote a lista aparece como related de `Transportes`; no detalhe
do transporte aparecem os lotes cujo `Transportes` contem aquele ID.

A antiga base SAP espelhada saiu da esteira operacional por ser redundante com os vinculos. Nao recriar uma tabela espelhada como fonte ativa.

## Estoque Atual

Derivado **somente** de `Lotes Operacionais`.
