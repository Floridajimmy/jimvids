# JimVids Windows installer
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

Write-Host "=== JimVids installer (Windows) ===" -ForegroundColor Cyan
if (-not (Test-Path .venv)) { python -m venv .venv }
& .venv\Scripts\python.exe -m pip install --upgrade pip
& .venv\Scripts\python.exe -m pip install -r requirements.txt

if ((-not (Test-Path .env)) -and (Test-Path .env.example)) { Copy-Item .env.example .env }

if (Get-Command node -ErrorAction SilentlyContinue) {
    Write-Host "=== Building frontend ===" -ForegroundColor Cyan
    Push-Location frontend
    npm install --no-fund --no-audit
    npm run build
    Pop-Location
} else {
    Write-Host "Node.js not found - install Node 18+ to build the dashboard UI." -ForegroundColor Yellow
}

Write-Host ""
Write-Host "=== Done! Start JimVids with: ===" -ForegroundColor Green
Write-Host "  powershell -ExecutionPolicy Bypass -File scripts\run.ps1"
