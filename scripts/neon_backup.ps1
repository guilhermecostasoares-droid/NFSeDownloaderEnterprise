param(
    [ValidateSet("homologacao", "producao")]
    [string]$Environment = $(if ($env:EXPEDIRE_ENV) { $env:EXPEDIRE_ENV } else { "homologacao" }),
    [string]$OutputDir = "backups/neon"
)

$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $root

$env:EXPEDIRE_ENV = $Environment
$dsn = python -c "from app.core.environment import database_dsn; print(database_dsn())"

New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$file = Join-Path $OutputDir "expedire-$Environment-$stamp.dump"

pg_dump --format=custom --no-owner --no-acl --file=$file $dsn
Write-Host "Backup Neon criado em $file"
