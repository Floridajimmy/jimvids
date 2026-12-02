# Master installer for the community-recommended stack.
# All downloads resume if interrupted (safe to re-run).
$ErrorActionPreference = "Continue"
$root = $PSScriptRoot
Write-Host ""
Write-Host "==========================================================" -ForegroundColor Magenta
Write-Host "  JimVids Community-Stack Installer" -ForegroundColor Magenta
Write-Host "==========================================================" -ForegroundColor Magenta
$freeGB = [math]::Round((Get-PSDrive D).Free / 1GB, 1)
Write-Host ("  Free on D: drive: {0} GB  (full stack needs ~56 GB)" -f $freeGB) -ForegroundColor Yellow
Write-Host ""
Write-Host "  [1] SDXL checkpoints only  ~17 GB (Juggernaut XL + CyberRealistic Pony + RealVisXL)"
Write-Host "  [2] WanGP + Wan 2.2 5B      ~15 GB (browser UI for Wan video)"
Write-Host "  [3] Z-Image Turbo 6B       ~12 GB (fast Apache-2.0 image model)"
Write-Host "  [4] LTX-2.5 W4A8 fast      ~13 GB (~1.95x faster LTX rendering)"
Write-Host "  [5] EVERYTHING (1+2+3+4 unattended)" -ForegroundColor Green
Write-Host "  [Q] Quit"
$c = Read-Host "`n  Choice"
$all = ($c -eq "5")
if ($c -eq "1" -or $all) { powershell -ExecutionPolicy Bypass -File (Join-Path $root "install_sdxl_models.ps1") }
if ($c -eq "2" -or $all) { powershell -ExecutionPolicy Bypass -File (Join-Path $root "install_wan.ps1") }
if ($c -eq "3" -or $all) { powershell -ExecutionPolicy Bypass -File (Join-Path $root "install_zimage.ps1") }
if ($c -eq "4" -or $all) { powershell -ExecutionPolicy Bypass -File (Join-Path $root "install_ltx25_w4a8.ps1") }
Write-Host "`n==> Installation summary:" -ForegroundColor Cyan
$checks = [ordered]@{
    "SDXL checkpoints" = "D:\Manus\jimvids\jimvids\models\sdxl"
    "WanGP"            = "D:\Manus\jimvids\jimvids\tools\WanGP"
    "Z-Image"          = "D:\Manus\jimvids\jimvids\models\z-image-turbo"
    "LTX-2.5 W4A8"     = "D:\AiVidHub-LTX25-verify\LTX-2\models\ltx-2.5\diffusion_models\ltx-2.5-22b-distilled-hybrid-w4a8-int8-convrot.safetensors"
}
foreach ($kv in $checks.GetEnumerator()) {
    $ok = Test-Path $kv.Value
    $st = if ($ok) { "INSTALLED" } else { "not yet" }
    $col = if ($ok) { "Green" } else { "DarkGray" }
    Write-Host ("  {0,-18} : {1}" -f $kv.Key, $st) -ForegroundColor $col
}
Write-Host "`nDone. Next steps:" -ForegroundColor Yellow
Write-Host "  - Open JimVids dashboard (http://127.0.0.1:8000) -> Settings to pick new models" -ForegroundColor Gray
Write-Host "  - For Wan testing: double-click start_wangp.bat -> http://127.0.0.1:7860" -ForegroundColor Gray
