# Padroes SIGOT/ArcelorMittal no Expedire

Este documento define a base operacional que o Expedire deve seguir enquanto substitui o fluxo do SIGOT.

## Principios

- **Fonte unica por dominio**: dado fiscal/material vem da Base de Lotes; recepcao vem da Entrada de lotes; saida vem da Coleta Saida; transporte vem de Agendamentos/Descarga/Fila consolidados em Transportes SIGOT.
- **SQLite como cache local**: o banco local acelera telas e mantem operacao em caso de instabilidade.
- **Sheets como base compartilhada temporaria**: alteracoes relevantes sobem para Google Sheets ate a migracao SQL.
- **Operacao sempre enxuta**: telas principais devem usar Estoque Atual, Coleta Saida Enxuta, Eventos do Lote e Transportes SIGOT, evitando historicos gigantes.
- **Cadastros mestres referenciados**: motorista, cavalo, carreta, cliente, transportador, produto e equipamento nao devem ser duplicados em cada evento.

## Fluxos obrigatorios

- Estoque: `Estoque Atual`, `Eventos do Lote`, `Movimentacoes Internas`, `Inventarios Rotativos`, `Prioridades Materiais`, `Produtos`.
- Agendamento: `Programacoes`, `Cargas Programadas`, `Transportes de carregamento`, `Transportes de descarga`, `Fila Operacional`, `Gestao de Janelas`.
- Frota e cadastros: `Motoristas`, `Cavalos`, `Carretas`, `Transportadores`, `Clientes`, `Usuarios`.
- Equipamentos: cadastro de equipamentos, inspecoes, manutencoes, operadores, documentos e movimentacoes na base de governanca.
- NFS-e: base compartilhada `Expedire - Base Compartilhada NFS-e`; `SyncKey = NF cliente + transporte`.

## Regras de chave

- Lote/material: `SapRef` ou `Lote`, conforme disponibilidade da origem.
- Transporte: `_Id`/`Transporte` da tabela operacional, preservando vinculo com carregamento e descarga.
- Motorista: `CPF` e CNH como validacao operacional.
- Cavalo/carreta: placa como identificador principal.
- Transportador: CNPJ.
- Usuario: e-mail/usuario da tabela `Users`.

## Sincronizacao

- Cada alteracao local deve ser persistida no SQLite e enviada para Sheets quando aplicavel.
- Falha de rede nao bloqueia operacao; a alteracao fica em fila local.
- Telas quentes devem sincronizar apenas suas fontes essenciais.
- Historicos, imagens e checklists entram sob demanda pelo detalhe do transporte/lote.

## Entregas implantadas no Expedire

- Limpeza de sync operacional: paginas, relatorios e backups ficam fora da sincronizacao automatica das views quentes.
- Checklist normalizado: `Checklist Normalizado` consolida carregamento, carga, descarga, usina e TSG por transporte.
- Devolucoes: `Devolucoes SIGOT` consolida devolucao por lote, NF devolutiva, cliente, transporte, motivo e origem.
- Homologacao: `Homologacao SIGOT` lista a situacao das frentes criticas para validacao operacional.
