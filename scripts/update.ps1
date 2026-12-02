# JimVids updater  -  finds the newest jimvids zip and applies it.
# Config, auth credentials, and jobs are NEVER touched (the zip excludes them).
param([string]$Zip)
$ErrorActionPreference = "Stop"
$root = "D:\Manus\jimvids\jimvids"
if (!(Test-Path $root)) { $root = Split-Path -Parent $PSScriptRoot }
if ($Zip -and (Test-Path $Zip)) {
    $z = (Resolve-Path $Zip).Path
} else {
    $cands = Get-ChildItem -Path "$HOME\Downloads", "D:\Downloads", "$env:USERPROFILE\Downloads" -Filter "*jimvids*.zip" -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending
    if (!$cands) { Write-Error "No jimvids*.zip found in Downloads."; exit 1 }
    Write-Host ""
    Write-Host "==> Available jimvids zip(s)  -  picking the newest:" -ForegroundColor Cyan
    $i = 0
    foreach ($c in $cands) {
        $mb = [math]::Round($c.Length / 1MB, 1)
        $marker = if ($i -eq 0) { "  --> " } else { "      " }
        Write-Host ("{0}{1}  ({2} MB, {3})" -f $marker, $c.FullName, $mb, $c.LastWriteTime) -ForegroundColor Yellow
        $i++
    }
    $z = ($cands | Select-Object -First 1).FullName
    if ($cands.Count -gt 1) {
        Write-Host "`nTip: delete older jimvids*.zip files so only the newest remains." -ForegroundColor DarkGray
    }
}
$fi = Get-Item $z
$mb = [math]::Round($fi.Length / 1MB, 1)
Write-Host ""
Write-Host ("==> Applying: {0}  ({1} MB)" -f $z, $mb) -ForegroundColor Cyan
$tmp = Join-Path (Split-Path -Parent $root) "_jimvids_new"
Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
Expand-Archive $z $tmp -Force
Copy-Item (Join-Path $tmp "jimvids\*") $root -Recurse -Force
Remove-Item $tmp -Recurse -Force
$idx = Join-Path $root "frontend\dist\index.html"
if (Test-Path $idx) {
    $js = [regex]::Match((Get-Content $idx -Raw), 'index-[A-Za-z0-9_]+\.js').Value
    Write-Host ("    Installed build: {0}" -f $js) -ForegroundColor DarkCyan
}
Write-Host "`n==> Update complete." -ForegroundColor Green
Write-Host "    Now close your current JimVids terminal and re-run:" -ForegroundColor Green
Write-Host ("    powershell -ExecutionPolicy Bypass -File `"{0}\scripts\run.ps1`"" -f $root) -ForegroundColor Cyan
