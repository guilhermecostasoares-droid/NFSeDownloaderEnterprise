# Expedire ERP - plano de evolucao

O Expedire deixa de ser apenas uma aplicacao de terminais e passa a ser uma
plataforma de gestao empresarial multiempresa e multifilial. Todo modulo novo
deve respeitar o escopo ativo por `company_id` e `branch_id`, reutilizando o
`TenantContext` e a auditoria operacional ja existentes.

## Principios de arquitetura

- Todo dado transacional ou cadastro operacional deve conter `company_id` e
  `branch_id`.
- Cadastros mestres devem ser entregues antes dos modulos que dependem deles.
- Cada modulo deve ter migration, repository, service, controller, pagina de UI
  e testes focados.
- Integracoes fiscais devem ser isoladas por provedor/servico para permitir
  homologacao e producao por filial.
- O financeiro deve nascer vinculado a documentos, contratos, manutencoes,
  frota e operacoes, evitando controles paralelos sem origem rastreavel.
- Eventos relevantes devem gravar trilha em `operational_audit_log`.

## Ordem recomendada de entrega

### 1. Base administrativa e cadastros gerais

Objetivo: criar a base comum para frota, fiscal, financeiro, RH e comercial.

Entidades iniciais:

- empresas e filiais;
- partes empresariais em cadastro unico: clientes, fornecedores, terceiros,
  transportadoras e pagadores;
- transportadoras;
- terceiros/prestadores;
- centros de custo;
- planos de contas;
- formas de pagamento;
- bancos e contas bancarias;
- municipios, UFs, CFOP/CST/servicos fiscais parametrizaveis;
- usuarios, perfis e permissoes por filial.

Entregaveis:

- tela administrativa de empresa/filial;
- selecao/troca de filial ativa;
- cadastros mestres com importacao XLSX;
- filtros sempre limitados ao escopo ativo;
- auditoria de criacao, edicao, inativacao e exclusao logica.

### 2. Frota e equipamentos

Objetivo: consolidar controle de frota propria, agregada e equipamentos
operacionais.

Entidades iniciais:

- veiculos;
- carretas/implementos;
- equipamentos;
- condutores;
- vinculo motorista x veiculo;
- documentos do veiculo;
- documentos do condutor;
- disponibilidade operacional;
- movimentacoes entre filiais;
- checklists de veiculo/equipamento.

Entregaveis:

- cadastro completo de frota;
- controle de validade de documentos;
- bloqueio operacional por documento vencido, checklist pendente ou manutencao
  critica;
- historico de uso por transporte/viagem;
- indicadores de disponibilidade.

### 3. Manutencao e custos operacionais

Objetivo: transformar manutencao de frota/equipamentos em processo financeiro e
operacional rastreavel.

Entidades iniciais:

- ordens de servico;
- planos preventivos;
- lancamentos de manutencao;
- pecas e materiais;
- fornecedores de manutencao;
- garantias;
- apontamento de parada;
- medidores, hodometro e horimetro.

Entregaveis:

- OS preventiva/corretiva;
- calendario de preventivas;
- custo por veiculo/equipamento;
- custo por centro de custo e filial;
- MTBF/MTTR;
- integracao com contas a pagar.

### 4. Contratos com terceiros

Objetivo: controlar prestadores, agregados, SLA, tarifas e documentos
contratuais.

Entidades iniciais:

- contratos;
- aditivos;
- vigencias;
- tabelas de preco;
- regras de reajuste;
- documentos obrigatorios;
- SLA operacional;
- vinculo contrato x fornecedor/transportador/terceiro.

Entregaveis:

- alertas de vencimento;
- contratos ativos por filial;
- bloqueios por documento vencido;
- validacao de tarifa por operacao;
- integracao com contas a pagar/receber.

### 5. Financeiro completo

Objetivo: criar a camada financeira unificada do ERP.

Entidades iniciais:

- contas a pagar;
- contas a receber;
- titulos;
- parcelas;
- baixa financeira;
- conciliacao bancaria;
- caixa e bancos;
- centros de custo;
- rateios;
- anexos fiscais/contratuais;
- aprovacao de pagamentos.

Entregaveis:

- lancamentos manuais e automaticos;
- contas a pagar geradas por manutencao, contrato e terceiros;
- contas a receber geradas por servicos/transportes/documentos fiscais;
- fluxo de caixa;
- DRE gerencial por empresa/filial/centro de custo;
- trilha de aprovacao.

### 6. Controladoria

Objetivo: consolidar visao gerencial e analitica.

Entidades iniciais:

- orcamentos;
- metas;
- centros de resultado;
- rateios gerenciais;
- fechamento mensal;
- indicadores economicos.

Entregaveis:

- comparativo orcado x realizado;
- margem por cliente, contrato, filial e frota;
- custo por km, por viagem, por tonelada e por equipamento;
- pacote mensal de fechamento;
- exportacoes para contabilidade.

### 7. RH

Objetivo: controlar colaboradores, operadores, treinamentos e documentos.

Entidades iniciais:

- colaboradores;
- cargos;
- departamentos;
- treinamentos;
- exames;
- EPIs;
- ferias/afastamentos;
- escala de trabalho;
- competencias operacionais.

Entregaveis:

- cadastro completo de colaboradores;
- matriz de treinamento;
- alertas de vencimento de ASO, CNH, NR e certificacoes;
- bloqueio operacional por inaptidao;
- disponibilidade por escala.

### 8. Comercial

Objetivo: estruturar funil comercial, clientes, propostas e precificacao.

Entidades iniciais:

- leads;
- oportunidades;
- propostas;
- tabelas comerciais;
- clientes;
- contatos;
- contratos comerciais;
- historico de negociacao.

Entregaveis:

- CRM basico;
- proposta comercial;
- aprovacao de tarifa/margem;
- conversao para contrato/operacao;
- analise de rentabilidade por cliente.

### 9. Fiscal transporte: CT-e, MDF-e, CIOT e relacionados

Objetivo: emitir e controlar documentos fiscais de transporte integrados aos
modulos operacional, frota, terceiros e financeiro.

Entidades iniciais:

- documentos fiscais de transporte;
- CT-e;
- MDF-e;
- CIOT;
- eventos fiscais;
- XML/PDF/DACTE/DAMDFE;
- regras fiscais por filial;
- certificados e ambientes SEFAZ;
- vinculos com NF-e, NFS-e, viagem, veiculo, motorista e contrato.

Entregaveis:

- parametrizacao fiscal por filial;
- validacao cadastral antes da emissao;
- emissao em homologacao;
- consulta, cancelamento, encerramento e eventos;
- armazenamento de XML/PDF;
- lancamento financeiro automatico quando aplicavel.

## Modelo minimo de modulos

Cada modulo novo deve seguir o mesmo ciclo:

1. `app/database/migrations.py`: criar tabelas e indices com escopo.
2. `app/models/entities/`: criar dataclasses ou entidades de dominio.
3. `app/repositories/`: isolar persistencia e filtros por filial.
4. `app/services/`: regras de negocio, validacoes e auditoria.
5. `app/controllers/`: contrato entre UI e servico.
6. `app/ui/pages/`: pagina ou dialogo transacional.
7. `tests/`: testes de migration, repository e service.

## Primeira fatia implementavel

A primeira entrega tecnica deve ser pequena, mas fundacional:

- cadastro de empresas e filiais;
- seletor de filial ativa no topo ou dialogo de conta;
- cadastro geral de fornecedores/terceiros;
- cadastro de veiculos e condutores usando tabelas proprias do ERP;
- OS de manutencao vinculada a veiculo/equipamento;
- contas a pagar gerada a partir da OS.

Essa fatia cria a base para contratos, financeiro, controladoria e fiscal de
transporte sem duplicar dados futuramente.

## Primeira fatia implementada

Implementado no aplicativo desktop:

- menu `Gestao Empresarial`;
- tela de empresas e filiais com criacao basica e troca de filial ativa;
- cadastro de fornecedores/terceiros;
- base unica de partes com papeis de cliente, fornecedor, transportadora,
  terceiro e pagador;
- cadastro de condutores;
- cadastro de frota;
- ordens de manutencao vinculadas a veiculo ou equipamento;
- contas a pagar manuais;
- contas a receber manuais;
- contratos;
- centros de custo;
- plano de contas;
- colaboradores/RH;
- oportunidades comerciais;
- controle inicial de documentos fiscais de transporte (CT-e, MDF-e, CIOT);
- geracao automatica de contas a pagar a partir de OS de manutencao;
- persistencia multiempresa/multifilial nas tabelas `erp_*`;
- sincronizacao de tomadores NFS-e para a base unica de partes;
- testes de migration, isolamento por filial, tomador -> partes e vinculo OS ->
  financeiro.

Observacao fiscal: a tela atual de documentos fiscais de transporte e controle
gerencial/cadastral. Ela ainda nao autoriza emissao real em SEFAZ/Receita. O
checklist de prontidao esta em `docs/FISCAL_TRANSPORTE_PRONTIDAO.md`.

## Pontos de decisao antes de fiscal transporte

Antes de iniciar CT-e, MDF-e e CIOT, precisam estar definidos:

- provedor fiscal ou emissao direta SEFAZ;
- certificado A1 por filial;
- ambiente de homologacao/producao por filial;
- regras de numeracao e serie;
- municipios/UFs atendidos;
- dados obrigatorios por tipo de operacao;
- relacao entre operacao, viagem, NF-e, NFS-e, CT-e, MDF-e e CIOT.
