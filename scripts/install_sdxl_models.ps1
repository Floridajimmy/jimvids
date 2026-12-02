# Downloads the 3 best SDXL checkpoints for realistic/adult imagery
# into JimVids + your ComfyUI models folder (~17 GB total). Downloads resume if interrupted.
$ErrorActionPreference = "Continue"
Write-Host "`n==> SDXL Models Installer (Juggernaut XL + CyberRealistic Pony + RealVisXL)" -ForegroundColor Cyan
Write-Host "    Total download: ~17 GB. Partial downloads resume if interrupted (safe to re-run)." -ForegroundColor Yellow
$dir = "D:\Manus\jimvids\jimvids\models\sdxl"
New-Item -ItemType Directory -Force -Path $dir | Out-Null
$comfy = Get-ChildItem -Path "D:\" -Filter "ComfyUI_windows_portable" -Directory -Recurse -Depth 3 -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty FullName
if ($comfy) { $comfyDir = Join-Path $comfy "ComfyUI\models\checkpoints" } else { $comfyDir = $null }
$models = @(
    @{ name="JuggernautXL_ragnarok (FP8)"; file="juggernautXL_ragnarok_fp8_e4m3fn.safetensors"; minMB=3300; url="https://huggingface.co/Kandoo/Juggernaut-XL-Ragnarok/resolve/main/juggernautXL_ragnarok_fp8_e4m3fn.safetensors" },
    @{ name="CyberRealistic Pony V14.1"; file="CyberRealisticPony_V14.1_FP16.safetensors"; minMB=6400; url="https://huggingface.co/cyberdelia/CyberRealisticPony/resolve/main/CyberRealisticPony_V14.1_FP16.safetensors" },
    @{ name="RealVisXL V5.0"; file="RealVisXL_V5.0_fp16.safetensors"; minMB=6400; url="https://huggingface.co/SG161222/RealVisXL_V5.0/resolve/main/RealVisXL_V5.0_fp16.safetensors" }
)
foreach ($m in $models) {
    $out = Join-Path $dir $m.file
    if ((Test-Path $out) -and ((Get-Item $out).Length/1MB -ge $m.minMB)) {
        Write-Host "`n--> Already downloaded: $($m.name)" -ForegroundColor Green
        if ($comfyDir) {
            $lnk = Join-Path $comfyDir $m.file
            if (!(Test-Path $lnk)) { Copy-Item $out $lnk -ErrorAction SilentlyContinue }
        }
        continue
    }
    Write-Host "`n--> Downloading $($m.name) -> $out" -ForegroundColor Green
    curl.exe -L -C - --progress-bar -o $out $m.url
    if ((Test-Path $out) -and ((Get-Item $out).Length/1MB -ge $m.minMB)) {
        Write-Host ("    OK ({0} GB)" -f [math]::Round((Get-Item $out).Length/1GB, 1)) -ForegroundColor Green
        if ($comfyDir -and (Test-Path $comfyDir)) {
            $lnk = Join-Path $comfyDir $m.file
            if (!(Test-Path $lnk)) { Copy-Item $out $lnk -ErrorAction SilentlyContinue }
        }
    } else {
        Write-Warning "    Download incomplete  -  re-run this script to resume"
    }
}
Write-Host "`n==> Done. Installed in $dir" -ForegroundColor Green
if ($comfyDir) { Write-Host "    also copied into ComfyUI checkpoints" -ForegroundColor Green }
Write-Host "    In JimVids Settings, the new models will appear under Direct AI Images." -ForegroundColor Yellow
