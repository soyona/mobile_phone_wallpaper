#requires -Version 7.0
# Only create fixture sets in an isolated temporary workspace.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$work = Join-Path $root ('.tmp/delivery-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $work | Out-Null
Copy-Item -LiteralPath (Join-Path $root 'sets/_template') -Destination $work -Recurse
$manifest = Join-Path $work 'manifest.json'
function Invoke-DeliveryFixture([hashtable]$extra) {
    $data = @{theme='测试';count=1;brief='测试简报';date='2026-12-21'} + $extra
    $data | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $manifest -Encoding utf8
    & (Join-Path $PSScriptRoot 'initialize-set.ps1') -ManifestPath $manifest -SetsRoot $work | ConvertFrom-Json
}
function Assert-DeliveryRejected([hashtable]$extra, [string]$reason) {
    try { Invoke-DeliveryFixture $extra | Out-Null }
    catch { if ($_.Exception.Message -match $reason) { return }; throw }
    throw "Expected rejection: $reason"
}
$static = Invoke-DeliveryFixture @{setId='A1221'}
$note = Get-Content -LiteralPath (Join-Path $static.path '记录.md') -Raw
if ($note -notmatch '5 张 PNG' -or $note -notmatch '默认宣传图：6 张' -or
    $note -match '实况制作与验收' -or (Test-Path (Join-Path $static.path 'motion'))) { throw 'Static default regression' }
$live = Invoke-DeliveryFixture @{setId='B1221';deliveryType='live'}
$note = Get-Content -LiteralPath (Join-Path $live.path '记录.md') -Raw
if ($note -notmatch '1 张 LIVP' -or $note -notmatch '默认宣传图：3 张' -or
    $note -notmatch '实况制作与验收' -or $note -match 'iPad|MacBook' -or
    !(Test-Path (Join-Path $live.path 'motion')) -or !(Test-Path (Join-Path $live.path 'publish/xhs/live'))) { throw 'Live initialization regression' }
Assert-DeliveryRejected @{setId='B1221';deliveryType='live'} 'already in use'
Assert-DeliveryRejected @{setId='C1221';deliveryType='both'} 'static or live'
Assert-DeliveryRejected @{setId='C1221';deliveryType='live';platform='抖音'} 'iPhone'
Assert-DeliveryRejected @{setId='C1221';deliveryType='live';wallpaperTarget='ipad-landscape'} 'iPhone'
$custom = Invoke-DeliveryFixture @{setId='C1221';deliveryType='static';wallpaperTarget='ipad-landscape';delivery='4k'}
if ((Get-Content (Join-Path $custom.path '记录.md') -Raw) -notmatch '1 张 PNG') {throw 'Static custom regression'}
Write-Output "Delivery fixtures passed: $work"
