$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

python -m pip install --upgrade pip
pip install -r requirements-dev.txt

python -m pytest tests -m "slow" -v
