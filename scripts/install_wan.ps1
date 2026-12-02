# Installs WanGP (Wan 2.2 browser UI) + the Wan 2.2 TI2V-5B model (~10 GB)
# This is the easiest way to test Wan video on your 3090 before integrating with JimVids.
$ErrorActionPreference = "Stop"
Write-Host "`n==> Wan 2.2 Installer (WanGP browser UI + 5B model)" -ForegroundColor Cyan
$tools = "D:\Manus\jimvids\jimvids\tools"
New-Item -ItemType Directory -Force -Path $tools | Out-Null
$dest = Join-Path $tools "WanGP"
if (!(Test-Path $dest)) {
    Write-Host "--> Cloning WanGP..." -ForegroundColor Cyan
    git clone --depth 1 https://github.com/deepbeepmeep/WanGP.git $dest
} else { Write-Host "    WanGP already cloned" }
Write-Host "`n--> Creating dedicated venv..." -ForegroundColor Cyan
$py = "$dest\.venv\Scripts\python.exe"
$basePy = "python"
foreach ($cand in @("D:\AiVidHub-LTX25-verify\LTX-2\.venv\Scripts\python.exe","D:\Manus\jimvids\jimvids\.venv\Scripts\python.exe","py -3.12","py -3.11")) {
    if ($cand -match "^py " -or (Test-Path $cand)) { $basePy = $cand; break }
}
$broken = $false
if (Test-Path $py) {
    $prev = $ErrorActionPreference; $ErrorActionPreference = "Continue"
    try { & $py -c "import torch; print(1)" 2>$null | Out-Null; if ($LASTEXITCODE -ne 0) { $broken = $true } } finally { $ErrorActionPreference = $prev }
}
if (!(Test-Path $py) -or $broken) {
    Write-Host "    Setting up venv with working Python..." -ForegroundColor Yellow
    Remove-Item "$dest\.venv" -Recurse -Force -ErrorAction SilentlyContinue
    if ($basePy -match "^py ") { py -3.12 -m venv "$dest\.venv" } else { & $basePy -m venv "$dest\.venv" }
}
$prev = $ErrorActionPreference; $ErrorActionPreference = "Continue"
$ready = $false
try { & $py -c "import torch, gradio; print(1)" 2>$null | Out-Null; if ($LASTEXITCODE -eq 0) { $ready = $true } } finally { $ErrorActionPreference = $prev }
if (!$ready) {
    & $py -m pip install -q --upgrade pip
    & $py -m pip install -q torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu124
    & $py -m pip install -q "numpy<2"
    & $py -m pip install -q -r "$dest\requirements.txt"
    & $py -m pip install -q gradio "huggingface_hub>=0.23"
} else {
    Write-Host "    venv already has torch + gradio" -ForegroundColor Green
}
$models = Join-Path $dest "models"
if (Test-Path "$models\Wan2.2-TI2V-5B\config.json") {
    Write-Host "`n--> Wan 2.2 model already downloaded ($models\Wan2.2-TI2V-5B)" -ForegroundColor Green
} else {
    Write-Host "`n--> Downloading Wan 2.2 TI2V-5B (~10 GB, resumes if interrupted)..." -ForegroundColor Green
    & $py -c "from huggingface_hub import snapshot_download; snapshot_download('Wan-AI/Wan2.2-TI2V-5B', local_dir=r'$models\\Wan2.2-TI2V-5B', resume_download=True)"
}
$bat = "D:\Manus\jimvids\jimvids\start_wangp.bat"
@"
@echo off
cd /d "$dest"
call .venv\Scripts\activate.bat
start http://127.0.0.1:7860
python app.py
pause
"@ | Set-Content -Encoding UTF8 $bat
Write-Host "`n==> Wan 2.2 + WanGP installed!" -ForegroundColor Green
Write-Host "    Launch it anytime with: start_wangp.bat (opens browser at http://127.0.0.1:7860)" -ForegroundColor Yellow
Write-Host "    Drop one of your new SDXL stills in, pick 5B, hit Generate  -  that's your first Wan clip!" -ForegroundColor Cyan
Write-Host "    Inside WanGP you can also 1-click download the larger 14B model when ready." -ForegroundColor Gray
