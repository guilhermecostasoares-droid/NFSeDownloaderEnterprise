param(
    [switch]$InstallPlaywright,
    [switch]$All
)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

python -m pip install --upgrade pip
pip install -r requirements-dev.txt

if ($InstallPlaywright) {
    python -m playwright install chromium
}

if ($All) {
    python -m pytest tests -v
} else {
    python -m pytest tests -m "not slow" -v
}
