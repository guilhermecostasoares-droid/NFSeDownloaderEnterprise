# Expedire multiempresa e multifilial

O Expedire passa a ter um escopo empresarial explicito para separar dados,
configuracoes e auditoria por empresa e filial.

## Escopo padrao

Para preservar a operacao atual unificada, a migracao cria automaticamente:

- Empresa: `tsgjml`
- Filial: `tsgjml-matriz`

Enquanto existir apenas uma filial em uso, o comportamento visual permanece igual
ao modelo anterior.

## Tabelas de base

- `expedire_companies`: empresas/tenants.
- `expedire_branches`: filiais/unidades/terminais.
- `expedire_user_branch_access`: vinculo entre usuarios e filiais.
- `expedire_branch_settings`: parametros especificos por filial.

## Contrato para novos modulos

Todo dado operacional novo deve persistir:

- `company_id`
- `branch_id`

Servicos e repositorios devem receber o escopo ativo pelo `TenantContext`,
disponivel no `ServiceContainer.tenant_context`.

## Backend terminal/PostgreSQL

O cache PostgreSQL do Terminal agora recebe `company_id` e `branch_id`.
Quando as tabelas fisicas possuem essas colunas, as consultas e escritas sao
filtradas pelo escopo ativo. O script `scripts/postgres_build_terminal_tables.py`
ja recria tabelas `terminal_*` com chave:

```sql
PRIMARY KEY(company_id, branch_id, source_row_key)
```

## Proxima etapa

## Modulos convertidos

- Gestao de NFS-e: `service_invoices` usa `company_id` e `branch_id` em
  upserts, buscas, filtros, dashboards, exclusoes e atualizacoes de status.
- Downloads/Historico: `downloads` grava e consulta pelo escopo ativo.
- Tomadores/cadastros fiscais: `service_recipients` permite o mesmo codigo em
  filiais diferentes e filtra buscas/listagens pelo escopo ativo.
- Terminal operacional: o cache PostgreSQL do Terminal e as tabelas
  `terminal_*` usam escopo por filial. Transportes, lotes, estoque e checklists
  passam por esse backend e herdam o filtro de filial ativa.

## Proxima etapa de produto

Os fluxos existentes ja respeitam o escopo ativo na camada de dados. As proximas
frentes devem expor esse escopo na experiencia do usuario:

- tela de selecao/troca de empresa e filial;
- cadastro administrativo de empresas e filiais;
- permissoes por usuario/filial;
- parametros fiscais e operacionais por filial;
- API central para o futuro app Flutter.
