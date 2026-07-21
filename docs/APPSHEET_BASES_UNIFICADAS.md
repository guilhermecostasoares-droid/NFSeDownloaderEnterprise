# AppSheet - Migracao para bases unificadas

Planilha: `Expedire - Bases Operacionais Unificadas`

## Ordem segura

1. Adicionar as abas `Transportes`, `Coletas`, `Veiculos` e `Notas Fiscais Transporte` como novas tabelas.
2. Definir as chaves: `TransporteId`, `ColetaId`, `VeiculoId` e `NotaFiscalId`.
3. Configurar `Coletas[TransporteId]` e `Notas Fiscais Transporte[TransporteId]` como Ref para `Transportes[TransporteId]`.
4. Configurar os tres campos de veiculo de `Transportes` como Ref para `Veiculos[VeiculoId]`.
5. Criar slices de agenda usando `TipoOperacao = "Descarga"` e `TipoOperacao = "Carregamento"`.
6. Criar slices de coleta usando `TipoEvento = "Entrada"`, `"Saida"` e `"Movimentacao"`.
7. Aplicar `Required_If` em `Coletas[EnderecoDestino]`:
   `IN([TipoEvento], {"Entrada", "Movimentacao"})`.
8. Substituir as views antigas pelas novas slices e validar contagens e referencias.
9. Manter as tabelas antigas somente leitura por pelo menos um ciclo de homologacao.
10. Depois da homologacao, remover as tabelas antigas do sync e arquivar as planilhas, sem excluir o historico.

## Operadores

Usar uma slice da tabela `Users` com:

`CONTAINS(LOWER([Funcao]), "operador")`

Nao manter um segundo cadastro manual de operadores.

## Estoque

O SAP/Base de Lotes continua como mestre do lote. A tabela `Coletas` registra apenas eventos.

- `AG` ou `Armazem`: estoque de Armazem.
- `RE` e demais valores: estoque de Venda.
- Entrada e movimentacao atualizam endereco.
- Saida zera a disponibilidade operacional sem alterar o historico fiscal.

## NF-e

Na descarga, a acao deve abrir o formulario de `Notas Fiscais Transporte` com
`TransporteId` preenchido. O Expedire valida a chave, busca o XML no acervo,
preenche os campos principais e preserva o arquivo/XML de origem.

## Proximas otimizacoes recomendadas

- Unificar checklists em `Checklists`, com `TipoChecklist`, `EntidadeTipo` e `EntidadeId`.
- Unificar imagens e documentos em `Evidencias`, com referencia generica e categoria.
- Arquivar eventos operacionais antigos por ano, mantendo no app apenas o periodo ativo.
- Usar Security Filters no AppSheet por unidade, funcao e periodo.
- Evitar colunas virtuais que executem `SELECT()` sobre tabelas completas; preferir Ref e dereference.
- Manter XML e imagens como arquivos no Drive; no Sheets ficam chave, hash, metadados e caminho.
