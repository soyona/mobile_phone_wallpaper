#requires -Version 7.0
# Only create fixture sets in an isolated temporary workspace.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$tempRoot = [IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetTempPath())
$work = Join-Path $tempRoot ('delivery-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $work | Out-Null
try {
    foreach ($kind in 'static','live') {
        $area = New-Item -ItemType Directory -Path (Join-Path $work $kind)
        Copy-Item -LiteralPath (Join-Path $root "sets/$kind/_template") -Destination $area.FullName -Recurse
    }
    function Invoke-DeliveryFixture([hashtable]$extra) {
        $data = @{theme='测试';count=1;brief='测试简报';date='2026-12-21'} + $extra
        $init = Join-Path $PSScriptRoot 'initialize-set.ps1'
        $json = $data | ConvertTo-Json -Depth 6
        if ($extra.setId -eq 'S1221a') {
            $init = Join-Path $PSScriptRoot 'initialize-static.ps1'
            $manifest = Join-Path $work 'manifest.json'
            Set-Content -LiteralPath $manifest -Value $json -Encoding utf8
            return & $init -ManifestPath $manifest -SetsRoot $work | ConvertFrom-Json
        }
        if ($extra.deliveryType -eq 'live') { $init = Join-Path $PSScriptRoot 'initialize-live.ps1' }
        & $init -ManifestJson $json -SetsRoot $work | ConvertFrom-Json
    }
    function Assert-DeliveryRejected([hashtable]$extra, [string]$reason) {
        try { Invoke-DeliveryFixture $extra | Out-Null }
        catch { if ($_.Exception.Message -match $reason) { return }; throw }
        throw "Expected rejection: $reason"
    }
    $static = Invoke-DeliveryFixture @{setId='S1221a'}
    function Read-FixtureState($item) {
        if ((Test-Path (Join-Path $item.path '记录.md')) -or !(Test-Path (Join-Path $item.path '生成提示词.md'))) { throw 'Unexpected archive' }
        Get-Content (Join-Path $item.path ".tmp/$($item.deliveryType)/state.json") -Raw | ConvertFrom-Json
    }
    $state = Read-FixtureState $static
    if ($state.stage -ne '02A' -or $state.targets.Count -ne 4 -or $state.targets[2].delivery -ne 'dual') {throw 'Static default regression'}
    $live = Invoke-DeliveryFixture @{setId='L1221a';deliveryType='live'}
    $state = Read-FixtureState $live
    if ($state.targets.Count -ne 0 -or !(Test-Path (Join-Path $live.path 'motion')) -or !(Test-Path (Join-Path $live.path 'publish/xhs/live'))) {throw 'Live initialization regression'}
    Assert-DeliveryRejected @{setId='S1221c';deliveryType='live'} 'setId must use L'
    Assert-DeliveryRejected @{setId='L1221a';deliveryType='live'} 'already in use'
    Assert-DeliveryRejected @{setId='S1221b';deliveryType='both'} 'static or live'
    Assert-DeliveryRejected @{setId='L1221b';deliveryType='live';platform='抖音'} 'iPhone'
    Assert-DeliveryRejected @{setId='L1221b';deliveryType='live';wallpaperTarget='ipad-landscape'} 'iPhone'
    $custom = Invoke-DeliveryFixture @{setId='S1221b';deliveryType='static';wallpaperTarget='ipad-landscape';delivery='4k'}
    if ((Read-FixtureState $custom).targets[0].target -ne 'ipad-landscape') {throw 'Static custom regression'}
    Write-Output 'Delivery fixtures passed'
} finally {
    $dir = Get-Item -LiteralPath $work -Force
    if ($dir.Parent.FullName -eq $tempRoot -and $dir.Name -match '^delivery-[a-f0-9]{32}$' -and !$dir.LinkType) {
        Remove-Item -LiteralPath $dir.FullName -Recurse -Force
    }
}
