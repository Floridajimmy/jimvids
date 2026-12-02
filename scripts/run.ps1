param([string]$Args = "")
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root
if (Test-Path .venv) { & .venv\Scripts\Activate.ps1 }
if (Test-Path .env) {
    Get-Content .env | ForEach-Object {
        if ($_ -match "^\s*([A-Za-z_][A-Za-z0-9_]*)=(.*)$") {
            [System.Environment]::SetEnvironmentVariable($matches[1], $matches[2].Trim())
        }
    }
}
try { Get-NetTCPConnection -LocalPort 8000 -ErrorAction Stop | Select-Object -ExpandProperty OwningProcess -Unique | ForEach-Object { Stop-Process -Id $_ -Force -ErrorAction SilentlyContinue } } catch {}
$passArgs = @()
if ($Args.Trim()) {
    $passArgs = $Args.Trim().Split(" ") | Where-Object { $_ -match "\S" }
}
if ($passArgs.Count -gt 0) {
    & python run.py @passArgs
} else {
    & python run.py
}
