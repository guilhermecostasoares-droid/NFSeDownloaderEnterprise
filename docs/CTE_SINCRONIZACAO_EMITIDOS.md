# CT-e emitidos: sincronizacao de historico

A tela `Sincronizar CT-e emitidos` fica no modulo ERP, em `Fiscal transporte`.

## Filtros

- empresa e filial;
- CNPJ da filial emitente;
- ambiente: homologacao ou producao;
- UF e provedor;
- serie;
- periodo inicial e final;
- pasta local com XMLs de CT-e;
- chaves de CT-e para consulta;
- senha do certificado A1;
- uso de distribuicao DF-e por NSU;
- quantidade maxima de lotes NSU por execucao.

## Fontes de sincronizacao

1. Importacao XML local
   - Varre a pasta informada.
   - Lê `cteProc`/`infCte`.
   - Filtra por CNPJ, serie e periodo.
   - Cria ou atualiza `erp_transport_fiscal_documents`.

2. Distribuicao DF-e CT-e
   - Usa certificado A1 e ultimo NSU salvo.
   - Atualiza `erp_cte_sync_states` com `last_nsu`, `max_nsu`, status e mensagem.
   - Endpoint padrao pode ser sobrescrito em `sefaz_cte_distribution.endpoint`.

3. Consulta por chave
   - Usa `CTeConsultaV4` para chaves informadas.
   - Registra tentativa em `erp_fiscal_emission_attempts`.
   - Atualiza protocolo/status quando o retorno oficial traz essas informacoes.

## Tabelas

- `erp_transport_fiscal_documents`: historico CT-e conhecido pelo Expedire.
- `erp_cte_sync_states`: ultimo NSU por empresa, filial, CNPJ, ambiente e serie.
- `erp_fiscal_emission_attempts`: retornos tecnicos de consulta por chave.

## Regras

- A importacao e idempotente pela chave de acesso do CT-e.
- Se a chave ja existir, o registro e atualizado.
- Se nao existir chave mas houver mesmo numero, serie e ambiente, o registro tambem e atualizado.
- Sincronizacao historica e diferente de emissao. A emissao em producao continua controlada separadamente.
