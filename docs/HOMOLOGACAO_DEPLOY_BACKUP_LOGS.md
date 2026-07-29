# Homologacao, deploy, backup e logs

## Ambientes

Use `EXPEDIRE_ENV=homologacao` para testes coletivos e `EXPEDIRE_ENV=producao`
somente para operacao oficial. Cada ambiente pode ter seu proprio DSN:

```powershell
$env:EXPEDIRE_ENV = "homologacao"
$env:EXPEDIRE_POSTGRES_DSN_HOMOLOGACAO = "postgresql://..."
```

O app carrega `app/config/settings.json`, depois `app/config/settings.<ambiente>.json`
quando existir, e por ultimo `app/config/settings.local.json`.

## Deploy simples

A rotina esperada e:

```text
git push -> GitHub Actions -> ruff/testes -> scripts/deploy.ps1 -> deploy
```

Defina o secret `EXPEDIRE_DEPLOY_COMMAND` no ambiente do GitHub Actions com o
comando real de deploy do servidor. Enquanto ele nao existir, a esteira valida
o codigo e encerra sem publicar.

## Backup

Crie backup:

```powershell
.\scripts\neon_backup.ps1 -Environment homologacao
```

Restaure backup:

```powershell
.\scripts\neon_restore.ps1 -Environment homologacao -BackupFile backups\neon\arquivo.dump
```

Use `-Clean` apenas quando quiser limpar objetos existentes antes de restaurar.

## Logs centralizados

Erros nao tratados da API mobile e do desktop sao gravados em
`logs/centralized/errors-<ambiente>.jsonl`. Quando o DSN esta configurado,
tambem sao enviados para a tabela `expedire_error_log` no Neon.

Para desativar o envio ao banco:

```powershell
$env:EXPEDIRE_CENTRAL_LOG_POSTGRES = "0"
```
