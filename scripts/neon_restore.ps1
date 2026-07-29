param(
    [Parameter(Mandatory = $true)]
    [string]$BackupFile,
    [ValidateSet("homologacao", "producao")]
    [string]$Environment = $(if ($env:EXPEDIRE_ENV) { $env:EXPEDIRE_ENV } else { "homologacao" }),
    [switch]$Clean
)

$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $root

if (-not (Test-Path $BackupFile)) {
    throw "Arquivo de backup nao encontrado: $BackupFile"
}

$env:EXPEDIRE_ENV = $Environment
$dsn = python -c "from app.core.environment import database_dsn; print(database_dsn())"

$args = @("--no-owner", "--no-acl", "--dbname=$dsn")
if ($Clean) {
    $args = @("--clean", "--if-exists") + $args
}
$args += $BackupFile

pg_restore @args
Write-Host "Restore Neon concluido em $Environment"
