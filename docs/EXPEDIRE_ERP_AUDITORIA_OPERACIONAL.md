# Expedire ERP - auditoria operacional e plano de aceleracao

Data da checagem: 2026-07-28.

## Resultado da checagem

- Testes automatizados: `520 passed, 2 skipped`.
- Lint: `ruff check app tests scripts` sem erros.
- PostgreSQL/Neon: `Schema ERP OK no Neon: 22 tabelas e 19 indices verificados.`
- Ajuste aplicado: `pytest.ini` agora usa `.tmp/pytest` como temporario padrao, evitando falha de permissao no Temp do Windows.
- Ajuste aplicado: corrigida referencia ausente `SELECTED_LAYOUT` em `terminal_transport_selected_dialog.py`.
- Ajuste aplicado: correcoes automaticas de lint e imports pelo Ruff.

## Tabelas e funcoes verificadas

O sistema ja possui uma fundacao ERP funcional com escopo multiempresa/multifilial:

- empresas, filiais e acesso por filial;
- partes unificadas: clientes, fornecedores, terceiros, transportadoras e pagadores;
- condutores, veiculos e ordens de manutencao;
- contas a pagar e receber;
- centros de custo, plano de contas, contratos, colaboradores e oportunidades;
- documentos fiscais de transporte, certificados, series e perfis fiscais;
- CT-e: perfis, lotes, notas vinculadas e sincronizacao de emitidos;
- viagens, rotas e vinculo viagem x CT-e;
- cache AppSheet/Terminal e tabelas operacionais existentes.

## Pontos que nao estavam adequados

- A suite podia falhar fora do fluxo normal por dependencia do diretorio temporario global do Windows.
- A tela de transporte selecionado tinha uma referencia indefinida (`SELECTED_LAYOUT`) que poderia quebrar quando aberta para tabelas que nao fossem `Transportes`.
- O projeto acumulava inconsistencias de lint, principalmente imports desordenados e pequenas modernizacoes Python.
- Scripts manuais usam `sys.path` antes de imports do app; isso e esperado para scripts operacionais e agora esta explicitado no lint.

## Melhorias ERP prioritarias

1. Prontidao operacional automatizada

Criar um motor unico de bloqueios que avalie viagem, veiculo, motorista, terceiro, contrato, certificado, documento fiscal e checklist. Resultado esperado: a operacao so avanca quando tudo obrigatorio estiver apto, com motivo claro de bloqueio.

2. Workflow ponta a ponta da viagem

Padronizar estados: planejada, programada, chegada, em operacao, liberada, em transito, concluida, cancelada. Cada mudanca deve gravar auditoria, horario real e responsavel.

3. Financeiro automatico por origem

Gerar contas a pagar/receber automaticamente a partir de OS, contrato, CT-e, NFS-e, viagem e terceiros. Evitar titulos soltos sem `source_type/source_id`.

4. Emissao fiscal homologada

Consolidar CT-e/MDF-e/CIOT em homologacao com validacao cadastral antes do envio, certificado por filial, serie por ambiente, XML assinado, protocolo, rejeicoes e retry controlado.

5. Cadastro mestre mais forte

Unificar validacoes de CNPJ/CPF, IE/IM, municipio IBGE, CEP, placa, CNH, vencimentos e duplicidade por escopo. Cadastros devem ter importacao XLSX, inativacao e historico.

6. Rotinas de automacao

Criar fila operacional para importacao SAP, sincronizacao AppSheet/Terminal, consulta SEFAZ, download XML/PDF, reprocessamento de rejeicoes e alertas de vencimento.

7. Indicadores executivos

Montar dashboards por empresa, filial, cliente, contrato, frota e centro de custo: margem por viagem, custo por km, atraso operacional, documentos pendentes, fiscal rejeitado, caixa previsto x realizado.

8. Controle de permissoes

Evoluir `expedire_user_branch_access` para permissoes por modulo e acao: visualizar, criar, editar, aprovar, emitir, cancelar, exportar e administrar.

9. Qualidade e release

Separar testes unitarios, integracao local, PostgreSQL real e homologacao fiscal. Cada fatia ERP deve entrar com migration, repository, service, controller, UI e testes.

## Ordem de producao recomendada

### Sprint 1 - Operacao pronta para teste

- Motor de prontidao operacional.
- Tela/lista de pendencias por viagem/transporte.
- Bloqueios por motorista, veiculo, certificado, contrato e documento fiscal.
- Testes de service e repository.

### Sprint 2 - Financeiro automatico

- Geracao de contas a pagar a partir de OS e contratos.
- Geracao de contas a receber a partir de NFS-e/CT-e/viagem.
- Baixa manual com auditoria.
- Relatorio de titulos por vencimento.

### Sprint 3 - Fiscal transporte homologacao

- Validacao completa de perfil CT-e.
- Numeracao/serie por filial.
- Envio homologacao, protocolo e armazenamento XML.
- Reprocessamento de rejeicoes.

### Sprint 4 - Viagens e produtividade

- Workflow da viagem.
- Vinculo viagem x CT-e x NF-e x veiculo x motorista.
- Tempo real planejado x realizado.
- Dashboards operacionais.

### Sprint 5 - Governanca empresarial

- Permissoes granulares.
- Auditoria pesquisavel.
- Parametros por filial.
- Checklist de release e backup.

## Proxima implementacao sugerida

Comecar pelo motor de prontidao operacional, porque ele reduz erro humano e protege todos os modulos seguintes. A primeira versao deve produzir uma lista de `bloqueios`, `alertas` e `itens aprovados` para uma viagem/transporte, sem depender ainda de UI complexa.

## Progresso da automacao ERP

Implementado apos a auditoria:

- motor `OperationalReadinessService` para avaliar prontidao de viagem;
- acao de UI `Prontidao` na lista de viagens;
- acao de UI `Preparar automatico` na lista de viagens;
- criacao/vinculo automatico de veiculo pelo campo de placa da viagem;
- criacao/vinculo automatico de motorista pelo CPF ou nome informado na viagem;
- geracao automatica de conta a receber vinculada a viagem quando houver cliente/pagador e valor de frete;
- preparacao automatica disparada tambem na criacao de viagem por CT-e;
- testes de nao duplicidade para cadastro automatico e financeiro.

Proxima evolucao recomendada:

- trazer checklists reais do Terminal para a checagem de prontidao da viagem, usando `TransporteId`/numero da viagem;
- criar fila de automacao para preparar todas as viagens planejadas do dia;
- gerar pendencias operacionais persistidas por viagem para dashboard executivo.

## Sprint 1 - Operacao pronta para teste

Entregue:

- tabela `erp_trip_readiness_items` para persistir bloqueios, alertas e aprovacoes por viagem;
- tela/lista `Pendencias de viagem` no menu Comercial > Execucao comercial;
- botao `Prontidao` na tela de viagens, gravando a avaliacao atual na fila;
- botao `Preparar automatico`, criando/vinculando cadastros mestre e financeiro da viagem;
- botao `Preparar planejadas`, processando em lote viagens `Planejada` e `Programada`;
- deduplicacao da fila por viagem a cada nova avaliacao, evitando acumulo de pendencias antigas;
- indices por viagem/status/severidade para uso operacional e dashboard;
- testes cobrindo persistencia, nao duplicidade, processamento em lote e schema.

Fluxo de teste recomendado:

1. Criar ou importar CT-e.
2. Criar viagem por CT-e ou cadastrar viagem planejada.
3. Abrir `Viagens` e executar `Preparar planejadas`.

## Sprint 2 - Financeiro automatico

Entregue:

- motor `FinancialAutomationService` para gerar titulos a partir de OS, contratos, viagens e documentos fiscais emitidos;
- fila `erp_financial_automation_items` para registrar titulos gerados, mantidos, bloqueados e baixas manuais;
- menu `Financeiro > Automacao financeira`;
- botao `Gerar financeiro` em contas a pagar, contas a receber e automacao financeira;
- botao `Baixar` em contas a pagar/receber, com registro auditavel e data automatica;
- botao `Vencimentos` com total a pagar, total a receber e fluxo liquido previsto;
- nao duplicidade por numero de titulo (`OS-*`, `CTR-*`, `VIA-*`, `DOC-*`);
- bloqueios de conferencia quando falta fornecedor, cliente/pagador ou valor;
- indices por status, origem e vencimento para relatorio operacional.

Fluxo de teste recomendado:

1. Criar OS com fornecedor e valor ou contrato ativo com valor.
2. Criar viagem/documento fiscal com cliente e valor.
3. Abrir `Financeiro > Contas a pagar` ou `Contas a receber`.
4. Executar `Gerar financeiro`.
5. Conferir `Financeiro > Automacao financeira`.
6. Selecionar um titulo e executar `Baixar`.
4. Abrir `Pendencias de viagem`.
5. Conferir bloqueios e alertas; corrigir cadastro/contrato/fiscal/checklist.
6. Rodar `Prontidao` novamente na viagem corrigida.

## Sprint 3 - Fiscal transporte homologacao

Entregue:

- motor `CteHomologationService` para validar perfil CT-e, preparar XML de homologacao e controlar retry;
- validacao completa de perfil CT-e por filial: emitente, IE, UF, serie, CFOP, CST, modal, tipo de servico, tipo CT-e e municipios IBGE;
- reserva automatica de numeracao por `empresa + filial + CT-e + serie + ambiente`, usando `erp_fiscal_series.next_number`;
- criacao automatica da serie fiscal quando a filial ainda nao possui sequencia cadastrada;
- preparacao de CT-e em homologacao gravando `xml_path`, `payload_json`, `validation_status` e tentativa em `erp_fiscal_emission_attempts`;
- registro de retorno/protocolo/autorizacao/rejeicao sem sobrescrever historico tecnico;
- reprocessamento controlado apenas para CT-e rejeitado, limpando rejeicao e preparando novo XML;
- botoes em `Fiscal transporte`: `Validar perfil CT-e`, `Preparar homologacao` e `Reprocessar rejeicao`;
- novos status fiscais aceitos: `Preparado` e `Rejeitado`;
- testes de perfil, numeracao, XML, protocolo, rejeicao e reprocessamento.

Fluxo de teste recomendado:

1. Cadastrar perfil CT-e ativo em `Configuracoes > Parametros fiscais > Perfis CT-e`.
2. Criar CT-e manual ou lote por NF-e.
3. Abrir `Financeiro > Emissao fiscal > Documentos fiscais`.
4. Selecionar o CT-e e executar `Preparar homologacao`.
5. Conferir numero/serie/XML/tentativa fiscal.
6. Simular retorno autorizado ou rejeitado pelos testes de service.
7. Em caso de rejeicao, executar `Reprocessar rejeicao`.

## Sprint 4 - Viagens e produtividade

Entregue:

- workflow da viagem com etapas padronizadas: `Planejada`, `Programada`, `Chegada`, `Em operacao`, `Liberada`, `Em transito`, `Concluida` e `Cancelada`;
- motor de transicao `advance_trip_workflow`, bloqueando saltos indevidos de etapa;
- registro auditavel em `erp_trip_workflow_events` com viagem, status anterior, status destino, horario, ator, origem e mensagem;
- preenchimento automatico de `actual_departure_at` ao entrar em `Em transito`;
- preenchimento automatico de `actual_arrival_at` ao entrar em `Concluida`;
- snapshots de produtividade em `erp_trip_productivity_snapshots`;
- calculo de duracao planejada, duracao real, atraso de saida, atraso de chegada e eficiencia do ciclo;
- relatorio agregado `productivity_report` com viagens processadas, no prazo, atrasadas, sem plano, frete total e distancia total;
- botoes em `Viagens`: `Avancar etapa` e `Produtividade`;
- menus `Eventos da viagem` e `Produtividade de viagens` em `Operacional > Expedicao`;
- indices por viagem/status para workflow e produtividade;
- testes cobrindo transicao, bloqueio de salto, produtividade e persistencia de snapshots.

Fluxo de teste recomendado:

1. Criar viagem por CT-e, documento fiscal ou carregamento.
2. Informar saida/chegada planejadas na viagem.
3. Abrir `Operacional > Expedicao > Viagens`.
4. Executar `Preparar automatico` e conferir prontidao.
5. Usar `Avancar etapa` ate `Em transito` e depois `Concluida`.
6. Abrir `Eventos da viagem` para validar o historico.
7. Abrir `Produtividade de viagens` ou usar o botao `Produtividade` para conferir atrasos e eficiencia.

## Sprint 5 - Governanca empresarial

Entregue:

- motor `EnterpriseGovernanceService` para permissoes, parametros, auditoria pesquisavel e checklist de release;
- permissoes granulares por `modulo + acao` usando `permissions_payload` do acesso por filial;
- acoes padronizadas: `visualizar`, `criar`, `editar`, `aprovar`, `emitir`, `cancelar`, `exportar` e `administrar`;
- perfis administrativos liberam todas as acoes dentro da filial ativa;
- pesquisa de auditoria por usuario, acao, entidade, registro, origem, periodo e termo no payload;
- indices adicionais de auditoria por escopo/data e acao/entidade;
- tabela `erp_branch_parameters` para parametros por empresa/filial, grupo, tipo, valor e status;
- tabela `erp_release_checklist_items` para controle de release, backup, rollback, testes, permissoes e evidencias;
- geracao automatica do checklist padrao de release;
- conclusao de item de release com evidencia e data automatica;
- prontidao de release bloqueando go-live quando itens criticos/altos seguem pendentes;
- menus `Controladoria > Qualidade e auditoria > Auditoria operacional`;
- menus `Controladoria > Qualidade e auditoria > Checklist de release`;
- menu `Configuracoes > Empresa e acesso > Parametros por filial`;
- testes cobrindo permissao granular, administrador, parametros, pesquisa de auditoria e release readiness.

Fluxo de teste recomendado:

1. Abrir `Configuracoes > Empresas e filiais` e revisar acesso do usuario.
2. No acesso, preencher `permissions_payload` com regras por modulo.
3. Abrir `Parametros por filial` e cadastrar chaves operacionais/fiscais/financeiras.
4. Abrir `Auditoria operacional` e pesquisar por usuario, entidade ou acao.
5. Abrir `Checklist de release` e executar `Gerar checklist`.
6. Anexar evidencia nos itens e executar `Concluir item`.
7. Usar `Prontidao release` antes de liberar testes ou go-live.
