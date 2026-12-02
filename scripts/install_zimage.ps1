# Installs Z-Image Turbo 6B (~12 GB)  -  Apache 2.0, very fast image generation
$ErrorActionPreference = "Stop"
Write-Host "`n==> Z-Image Turbo 6B Installer" -ForegroundColor Cyan
Write-Host "    Very fast Apache-2.0 image model. Download ~12 GB." -ForegroundColor Yellow
$py = "D:\Manus\jimvids\jimvids\.venv\Scripts\python.exe"
if (!(Test-Path $py)) { $py = (Get-Command python).Source }
& $py -m pip install -q -U "huggingface_hub>=0.23" diffusers accelerate transformers
$dest = "D:\Manus\jimvids\jimvids\models\z-image-turbo"
if (Test-Path (Join-Path $dest "model_index.json")) {
    Write-Host "`n==> Z-Image Turbo already installed at $dest" -ForegroundColor Green
    Write-Host "    Select 'z-image-turbo' in JimVids Settings -> Direct AI Images" -ForegroundColor Yellow
    exit 0
}
New-Item -ItemType Directory -Force -Path (Split-Path $dest) | Out-Null
& $py -c "from huggingface_hub import snapshot_download; snapshot_download('Tongyi-MAI/Z-Image-Turbo', local_dir=r'$dest', resume_download=True)"
if (Test-Path (Join-Path $dest "model_index.json")) {
    Write-Host "`n==> Z-Image Turbo installed at $dest" -ForegroundColor Green
    Write-Host "    Select 'z-image-turbo' in JimVids Settings -> Direct AI Images" -ForegroundColor Yellow
} else {
    Write-Error "Download incomplete. Re-run this script to resume."
}
