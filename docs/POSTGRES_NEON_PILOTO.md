# Piloto PostgreSQL com Neon

Este piloto serve para validar dados compartilhados e carregamento sob demanda sem
remover o SQLite local.

## 1. Configurar a conexao

Crie um arquivo `.env` na raiz do projeto:

```powershell
Copy-Item .env.example .env
```

Edite o `.env` e cole a connection string do Neon em `EXPEDIRE_POSTGRES_DSN`.
Nao versionar esse arquivo. Ele contem senha.

## 2. Instalar dependencias

```powershell
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## 3. Testar conexao

```powershell
python scripts\postgres_test_connection.py
```

## 4. Criar schema e migrar cache AppSheet

```powershell
python scripts\postgres_migrate_appsheet_cache.py
```

Por padrao, o script copia os dados do SQLite local em `database/nfse_enterprise.db`
para tabelas PostgreSQL equivalentes:

- `appsheet_cache_meta`
- `appsheet_cache_rows`

## 5. Proximo passo no app

Depois da migracao, altere `app/config/settings.local.json` para testar o
backend compartilhado:

```json
{
    "appsheet": {
        "backend": "postgres"
    }
}
```

Para voltar ao modo local/offline:

```json
{
    "appsheet": {
        "backend": "sqlite"
    }
}
```

O ganho de desempenho dependera de substituir chamadas que carregam tudo por
consultas paginadas e filtradas. O piloto ja permite validar leitura/escrita no
PostgreSQL mantendo SQLite como retorno rapido.

## 6. Inventario e limpeza

Gere um inventario do que existe no Neon:

```powershell
python scripts\postgres_inventory_appsheet_cache.py
```

O resultado fica em:

- `reports/postgres/appsheet_cache_inventory.csv`
- `reports/postgres/appsheet_cache_inventory.md`

Simule a limpeza de tabelas fora da politica ativa:

```powershell
python scripts\postgres_prune_appsheet_cache.py
python scripts\cleanup_sqlite_terminal_cache.py
```

Para executar de fato:

```powershell
python scripts\postgres_prune_appsheet_cache.py --apply
python scripts\cleanup_sqlite_terminal_cache.py --apply
```

## 7. Tabelas reais no Neon

Para criar tabelas relacionais `terminal_*` no Neon a partir do cache JSONB:

```powershell
python scripts\postgres_build_terminal_tables.py --drop
```

O script cria tambem:

- `terminal_table_catalog`: mapa da tabela original para a tabela real.
- `terminal_column_catalog`: mapa de colunas originais para colunas normalizadas.

Com o backend `postgres`, o Expedire passa a consultar as tabelas `terminal_*`
como origem principal. O cache `appsheet_cache_*` fica preservado para
compatibilidade, auditoria e reconstrução.

Exemplo:

```sql
select numerotransporte, status, destino, dataprevista
from terminal_transportes
limit 20;
```

Para garantir as bases de cadastro operacional `Produtos` e
`Prioridades Materiais` (vazias, prontas para escrita/importacao):

```powershell
python scripts\postgres_ensure_produtos_prioridades.py
```

Opcional: semear `Produtos` a partir de materiais distintos em `Lotes Operacionais`
(somente se `Produtos` ainda estiver vazia):

```powershell
python scripts\postgres_ensure_produtos_prioridades.py --seed-from-lotes
```

Template de importacao:

- `app/resources/templates/inputs/expedire_input_produtos.xlsx`

Para descobrir o nome normalizado das colunas:

```sql
select source_column, target_column
from terminal_column_catalog
where source_table = 'Transportes'
order by source_column;
```
