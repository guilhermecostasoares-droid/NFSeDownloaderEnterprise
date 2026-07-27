$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

python -m pip install --upgrade pip
pip install -r requirements-dev.txt

python -m ruff check app tests scripts
python -m mypy app
python scripts\check_encoding.py
