# Fluxo principal ponta a ponta

Este documento descreve o caminho operacional principal do Expedire, da abertura
do aplicativo ate o fechamento fiscal/operacional dos registros.

## 1. Inicializacao

1. O usuario executa `python main.py`.
2. `ApplicationManager` aplica fonte, tema e abre o login.
3. O login carrega usuarios do backend Terminal, preferindo cache local/Neon e
   permitindo recarga remota quando necessario.
4. Com usuario autenticado, o app registra eventos SAP, aquece cadastros e agenda
   do dia, e abre a janela principal.

## 2. Navegacao principal

1. A tela inicial apresenta areas de trabalho: SGQ, Footprint, Equipamentos,
   SST, Estoque, Checklists, Transito, Metodologias, Indicadores e NFS-e.
2. Cada area abre apenas as paginas necessarias sob demanda.
3. O modulo Terminal concentra consultas, cadastros, agenda, programacoes,
   transportes, lotes, estoque, checklists e evidencias.

## 3. Backend operacional

1. O Terminal usa PostgreSQL/Neon como backend principal quando
   `EXPEDIRE_POSTGRES_DSN` esta configurado.
2. O manifesto ativo define tabelas, chaves, tipos, referencias e operacoes CRUD.
3. Tabelas ativas incluem Transportes, Agendamentos, Lotes Operacionais, Notas
   Fiscais, Eventos do Lote, Estoque Atual e Checklist Normalizado.
4. Scripts em `scripts/postgres_*.py` criam, migram, inventariam e verificam as
   tabelas operacionais.

## 4. Entrada de dados e SAP

1. O usuario baixa modelos de input na tela de Inputs.
2. As planilhas preenchidas importam cadastros, transportes, fiscal de lotes,
   frota, condutores, governanca e produtos.
3. Arquivos SAP Fiori de lotes sao importados para Lotes Operacionais e vinculos
   entre lotes, notas fiscais e transportes.
4. Quando uma descarga ou carregamento e criada, o Expedire vincula lotes
   existentes ao transporte correto.

## 5. Operacao de lotes

1. Cada lote fisico existe uma unica vez em Lotes Operacionais.
2. A relacao lote x nota fiscal fica em Notas Fiscais do Lote.
3. A relacao lote x transporte fica em Transportes do Lote.
4. Eventos do Lote registra entrada, saida, movimentacao, anomalia,
   reclassificacao e demais mudancas relevantes.
5. Imagens ficam ligadas aos eventos como evidencia operacional.
6. Estoque Atual e derivado de Lotes Operacionais.

## 6. Agenda e programacoes

1. A agenda mostra eventos por dia, semana ou mes.
2. Transportes aguardando agendamento entram como eventos suspensos quando
   possuem data prevista.
3. Programacoes podem ser vistas em lista, status, recursos, semana, mes ou dia.
4. Filtros por periodo e cliente reduzem a carga visual e operacional.

## 7. Checklists e PDFs

1. Checklists operacionais sao registrados em tabelas normalizadas.
2. O Expedire exporta PDFs de transporte, entrada operacional e empilhadeiras.
3. O PDF gerado e gravado no registro do checklist quando aplicavel.
4. Evidencias e itens NOK/P/NA alimentam a rastreabilidade da operacao.

## 8. NFS-e e gestao fiscal

1. A gestao fiscal importa planilhas, XMLs e dados de pagamento/upload.
2. O emissor monta requisicoes de NFS-e, RPS/DPS e integra com portais ou APIs
   disponiveis.
3. Downloads de XML/PDF preservam arquivos existentes, salvo configuracao de
   substituicao.
4. Historico, status persistido, arquivos e auditoria permitem acompanhar cada
   nota ate sua conclusao.

## 9. Verificacao diaria recomendada

```powershell
.\scripts\run-lint.ps1
.\scripts\run-tests.ps1
```

Para validar integracoes, navegadores, PostgreSQL/Neon e fluxos maiores:

```powershell
.\scripts\run-slow-tests.ps1
```
