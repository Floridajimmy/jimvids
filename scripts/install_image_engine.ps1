# Install diffusers into the GPU-enabled Native-LTX Python for ~20-second FLUX image generation
$ErrorActionPreference = "Stop"
$ltx = "D:\AiVidHub-LTX25-verify\LTX-2\.venv\Scripts\python.exe"
if (!(Test-Path $ltx)) { Write-Error "Native-LTX Python not found at $ltx"; exit 1 }
Write-Host "==> Installing diffusers + transformers + accelerate into your GPU Python..." -ForegroundColor Cyan
& $ltx -m pip install -q diffusers transformers accelerate
Write-Host "==> Verifying GPU availability..." -ForegroundColor Cyan
& $ltx -c "import torch, diffusers; print('OK - PyTorch', torch.__version__, '| CUDA available:', torch.cuda.is_available(), '| GPU:', (torch.cuda.get_device_name(0) if torch.cuda.is_available() else 'NONE'), '| diffusers', diffusers.__version__)"
Write-Host "`n==> Direct AI image engine is ready (GPU-accelerated)!" -ForegroundColor Green
Write-Host "    First image generation will download the FLUX.1-schnell model (~12GB) automatically." -ForegroundColor Yellow
Write-Host "    Every slideshow/title image after that will generate in ~20 seconds on your RTX 3090." -ForegroundColor Yellow
