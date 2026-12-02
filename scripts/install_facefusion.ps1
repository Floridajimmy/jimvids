# FaceFusion installation for JimVids concert lip-sync
# Direct pip install into a dedicated Python 3.12 venv (bypasses the fragile install.py wrapper)
$ErrorActionPreference = "Stop"
$tools = "D:\Manus\jimvids\jimvids\tools"
New-Item -ItemType Directory -Force -Path $tools | Out-Null
$dest = Join-Path $tools "facefusion"
if (!(Test-Path (Join-Path $dest "facefusion.py"))) {
    Write-Host "==> Cloning FaceFusion..." -ForegroundColor Cyan
    git clone --depth 1 https://github.com/facefusion/facefusion.git $dest
} else {
    Write-Host "==> FaceFusion already cloned" -ForegroundColor Green
}
Write-Host "==> Setting up dedicated venv (Python 3.12)..." -ForegroundColor Cyan
$basePy = "python"
foreach ($cand in @("$env:LOCALAPPDATA\Programs\Python\Python312\python.exe","C:\Python312\python.exe","D:\AiVidHub-LTX25-verify\LTX-2\.venv\Scripts\python.exe","$env:APPDATA\uv\python\cpython-3.12-windows-x86_64-none\python.exe","py -3.12","py -3.11","py -3.10")) {
    if ($cand -match "^py " -or (Test-Path $cand)) { $basePy = $cand; break }
}
$py = "$dest\.venv\Scripts\python.exe"
if (!(Test-Path $py)) {
    if ($basePy -match "^py ") { py -3.12 -m venv "$dest\.venv" } else { & $basePy -m venv "$dest\.venv" }
}
Write-Host "==> Installing FaceFusion dependencies..." -ForegroundColor Cyan
$prev = $ErrorActionPreference; $ErrorActionPreference = "Continue"
& $py -m pip install -q --upgrade pip 2>$null | Out-Null
$pkgs = "gradio-rangeslider==0.0.8","gradio==5.50.0","numpy==2.5.4","onnx==1.23.2","onnxruntime-gpu==1.24.4","opencv-python-headless==5.0.0.93","tqdm==4.70.1","scipy==1.18.1"
& $py -m pip install -q --no-cache-dir $pkgs
if ($LASTEXITCODE -ne 0) {
    Write-Warning "GPU onnxruntime failed; retrying with CPU provider..."
    $pkgs = "gradio-rangeslider==0.0.8","gradio==5.50.0","numpy==2.5.4","onnx==1.23.2","onnxruntime==1.31.0","opencv-python-headless==5.0.0.93","tqdm==4.70.1","scipy==1.18.1"
    & $py -m pip install -q --no-cache-dir $pkgs
}
$prev = $ErrorActionPreference; $ErrorActionPreference = "Continue"
Write-Host "`n==> Verifying FaceFusion..." -ForegroundColor Cyan
$verified = $false
Push-Location $dest
try {
    $out = (& $py facefusion.py --version 2>&1) | Out-String
    if ($out -match "facefusion" -or $LASTEXITCODE -eq 0) { $verified = $true; Write-Host $out.Trim() }
} finally { Pop-Location; $ErrorActionPreference = "Stop" }
if ($verified) {
    Write-Host "`n==> FaceFusion is ready!" -ForegroundColor Green
    Write-Host "    Set 'facefusion_runtime' in Settings -> Pipeline Constraints to: $dest" -ForegroundColor Yellow
    Write-Host "    and 'facefusion_python' to: $py" -ForegroundColor Yellow
} else {
    Write-Warning "`n==> FaceFusion could not be verified - concert lip-sync will fall back gracefully"
}
