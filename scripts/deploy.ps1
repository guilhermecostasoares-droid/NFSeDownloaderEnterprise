param(
    [ValidateSet("homologacao", "producao")]
    [string]$Environment = $(if ($env:EXPEDIRE_ENV) { $env:EXPEDIRE_ENV } else { "homologacao" }),
    [string]$DeployCommand = $env:EXPEDIRE_DEPLOY_COMMAND
)

$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $root

Write-Host "Expedire deploy: ambiente=$Environment commit=$env:GITHUB_SHA"

python -m pip install --upgrade pip
pip install -r requirements-dev.txt
python -m ruff check app tests scripts
python -m unittest discover -s tests -v

if ([string]::IsNullOrWhiteSpace($DeployCommand)) {
    Write-Host "EXPEDIRE_DEPLOY_COMMAND nao definido. Testes concluidos; deploy externo pulado."
    exit 0
}

$env:EXPEDIRE_ENV = $Environment
$env:EXPEDIRE_GIT_SHA = $env:GITHUB_SHA
Write-Host "Executando comando de deploy configurado."
Invoke-Expression $DeployCommand
