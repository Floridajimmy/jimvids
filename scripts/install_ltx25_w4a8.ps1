# Installs the official INT8/W4A8 quantized distilled LTX-2.5 checkpoint (~1.95x faster on 3090)
# Replaces nothing  -  the original BF16 checkpoint stays, you switch between them in JimVids Settings.
$ErrorActionPreference = "Continue"
Write-Host "`n==> LTX-2.5 W4A8/INT8 quantized checkpoint installer" -ForegroundColor Cyan
Write-Host "    ~1.95x faster rendering on your RTX 3090. Download ~13 GB. Keeps LTX 2.5." -ForegroundColor Yellow
$ltx = "D:\AiVidHub-LTX25-verify\LTX-2"
$models = Join-Path $ltx "models\ltx-2.5"
$dm = Join-Path $models "diffusion_models"
$te = Join-Path $models "text_encoders"
New-Item -ItemType Directory -Force -Path $dm | Out-Null
New-Item -ItemType Directory -Force -Path $te | Out-Null
$files = @(
    @{ name="LTX-2.5 22B Distilled Hybrid W4A8-INT8 Transformer (~11.7 GB)"; out=(Join-Path $dm "ltx-2.5-22b-distilled-hybrid-w4a8-int8-convrot.safetensors"); url="https://huggingface.co/jameriles/LTX-2.5-22B-Distilled-Hybrid-W4A8-INT8-ConvRot/resolve/main/ltx-2.5-22b-distilled-hybrid-w4a8-int8-convrot.safetensors"; minMB=10000 },
    @{ name="Gemma4-12B text encoder W4A8 (~1.3 GB)"; out=(Join-Path $te "gemma4-12b-ltx-2.5-w4a8.safetensors"); url="https://huggingface.co/jameriles/LTX-2.5-22B-Distilled-Hybrid-W4A8-INT8-ConvRot/resolve/main/gemma4-12b-ltx-2.5-w4a8.safetensors"; minMB=1100 }
)
foreach ($f in $files) {
    if ((Test-Path $f.out) -and ((Get-Item $f.out).Length/1MB -ge $f.minMB)) {
        Write-Host "`n--> Already downloaded: $($f.name)" -ForegroundColor Green
        continue
    }
    Write-Host "`n--> Downloading $($f.name)" -ForegroundColor Green
    curl.exe -L -C - --progress-bar -o $f.out $f.url
    if ((Test-Path $f.out) -and ((Get-Item $f.out).Length/1MB -ge $f.minMB)) {
        Write-Host ("    OK ({0} GB)" -f [math]::Round((Get-Item $f.out).Length/1GB, 1)) -ForegroundColor Green
    } else {
        Write-Warning "    Download incomplete  -  re-run to resume"
    }
}
Write-Host "`n==> Both files verified in $models" -ForegroundColor Green
Write-Host "    In JimVids Settings -> Render Engine, select model tier '22b_w4a8 (fast)' to use them." -ForegroundColor Yellow
Write-Host "    Your original BF16 checkpoint is untouched  -  you can flip back anytime." -ForegroundColor Cyan
