# One-command demo start (Windows PowerShell 5.1+). Free, local, no paid calls.
#   powershell -ExecutionPolicy Bypass -File scripts\run_demo.ps1            # API on http://localhost:8000
#   powershell -ExecutionPolicy Bypass -File scripts\run_demo.ps1 -Port 8001
#   set $env:DB_BACKEND = "sqlite" first for the local fallback (no network, no keys); the default is supabase
# Steps: session secret (created once, reused) -> build the read-side serving DB if missing -> apply app-state migrations -> seed the sample data (skipped when
# already seeded) -> start the API. Stop it with Ctrl+C. Reset app state between rehearsals: scripts\reset_demo.ps1.
param([int]$Port = 8000)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$Py = $env:TAXONOMY_PYTHON
if (-not $Py) { $Py = "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe" }
if (-not (Test-Path $Py)) { throw "Python 3.11 not found at $Py (set TAXONOMY_PYTHON to python.exe)" }

# no paid calls: the API never calls an LLM; make sure no key is even visible to it
Remove-Item Env:ANTHROPIC_API_KEY -ErrorAction SilentlyContinue
$env:HF_HUB_OFFLINE = "1"          # the small local embedding model must already be cached
if (-not $env:CORS_ORIGINS) { $env:CORS_ORIGINS = "http://localhost:5173,http://localhost:3000" }
# sessions survive an API restart: one secret, created once in datapp_state\session_secret.txt (untracked), reused
if (-not $env:APP_SESSION_SECRET) {
    $env:APP_SESSION_SECRET = (& $Py scripts\session_secret.py)
    if ($LASTEXITCODE -ne 0) { throw "session_secret.py failed" }
}

if (-not (Test-Path "data\serving\serving_v1.sqlite")) {
    Write-Host "Serving DB missing: building it (about 30 s)..."
    & $Py scripts\build_serving_db.py
    if ($LASTEXITCODE -ne 0) { throw "build_serving_db.py failed (inputs: see docs/HANDOFF_2026-12-05.md section 7)" }
}
& $Py scripts\migrate_app.py
if ($LASTEXITCODE -ne 0) { throw "migrate_app.py failed" }
& $Py scripts\seed_sample_app.py
if ($LASTEXITCODE -ne 0) { throw "seed_sample_app.py failed" }

if (-not $env:DB_BACKEND) { $env:DB_BACKEND = "supabase" }
Write-Host "API: http://localhost:$Port   docs: http://localhost:$Port/docs   backend: $env:DB_BACKEND   CORS: $env:CORS_ORIGINS"
& $Py -m uvicorn app.main:app --host 127.0.0.1 --port $Port
