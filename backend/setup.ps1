# Owner: M1 (Platform)
# One-time setup on Windows PowerShell. Run from the backend folder:   .\setup.ps1
# Creates .venv, installs dependencies, copies .env.example to .env if missing, runs the tests.
$ErrorActionPreference = "Stop"
if (-not (Test-Path .venv)) { python -m venv .venv }
.\.venv\Scripts\python.exe -m pip install -q -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env; Write-Host "Created .env (edit JWT_SECRET before using the API)" }
.\.venv\Scripts\python.exe -m pytest -q
Write-Host "Setup finished. Activate with:  .\.venv\Scripts\Activate.ps1"
