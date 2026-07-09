param(
    [switch]$InstallPlaywright
)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

python -m pip install --upgrade pip
pip install -r requirements-dev.txt

if ($InstallPlaywright) {
    python -m playwright install chromium
}

python -m unittest discover -s tests -v
