# Reset the demo app state between rehearsals (Windows PowerShell 5.1+). Free, local.
#   powershell -ExecutionPolicy Bypass -File scripts\reset_demo.ps1                   # DB_BACKEND=sqlite
#   powershell -ExecutionPolicy Bypass -File scripts\reset_demo.ps1 --confirm-shared  # supabase: demo runner only
# Deletes data\app_state\app_state_v1.sqlite (or $env:APP_STATE_DB), re-applies the migrations and re-seeds the
# fictional sample data. Does NOT touch the read-side serving DB (data\serving\). The API can keep running.
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root
$Py = $env:TAXONOMY_PYTHON
if (-not $Py) { $Py = "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" }
if (-not (Test-Path $Py)) { throw "Python 3.11 not found at $Py (set TAXONOMY_PYTHON to python.exe)" }
Remove-Item Env:ANTHROPIC_API_KEY -ErrorAction SilentlyContinue
$env:HF_HUB_OFFLINE = "1"
& $Py scripts\reset_demo.py @args
if ($LASTEXITCODE -ne 0) { throw "reset_demo.py failed" }
Write-Host "Demo app state reset. Sign in again (POST /session)."
