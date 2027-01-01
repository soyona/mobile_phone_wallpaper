$catalog = Get-Content -LiteralPath (Join-Path (Split-Path -Parent $PSScriptRoot) 'wallpaper-sizes.json') -Raw -Encoding UTF8 | ConvertFrom-Json -AsHashtable
$labels = @{
    'standard' = 'iPhone 通用版'
    'iphone-duo-outer' = 'iPhone Duo 闭合外屏'
    'iphone-duo-inner' = 'iPhone Duo 展开内屏'
    'ipad-landscape' = 'iPad 横版'
    'macbook-landscape' = 'MacBook 横版'
    'macbook-pro-16' = 'MacBook Pro 16 英寸专用版'
}
$ratios = @{
    'standard' = @{ '4k' = '9:16'; '8k' = '9:19.5' }
    'iphone-duo-outer' = @{ '4k' = '233:339'; '8k' = '233:339' }
    'iphone-duo-inner' = @{ '4k' = '313:445'; '8k' = '313:445' }
    'ipad-landscape' = @{ '4k' = '4:3'; '8k' = '4:3' }
    'macbook-landscape' = @{ '4k' = '16:10' }
    'macbook-pro-16' = @{ '2x' = '1728:1117' }
}
if ($m.PSObject.Properties['wallpaperTargets']) {
    if ($m.wallpaperTargets -isnot [array] -or !$m.wallpaperTargets.Count) {
        throw 'wallpaperTargets must be a non-empty array.'
    }
    if ($m.PSObject.Properties['wallpaperTarget'] -or $m.PSObject.Properties['delivery']) {
        throw 'Use wallpaperTargets by itself or the legacy wallpaperTarget and delivery fields.'
    }
    $targets = $m.wallpaperTargets
} elseif (!$m.PSObject.Properties['wallpaperTarget'] -and !$m.PSObject.Properties['delivery']) {
    $targets = @(
        @{ target = 'standard'; delivery = '8k' }
        @{ target = 'iphone-duo-outer'; delivery = '4k' }
        @{ target = 'ipad-landscape'; delivery = 'dual' }
        @{ target = 'macbook-landscape'; delivery = '4k' }
    )
} else {
    $legacyTarget = if ($null -eq $m.wallpaperTarget) { 'standard' } else { [string]$m.wallpaperTarget }
    $legacyDelivery = if ($null -eq $m.delivery) { '4k' } else { [string]$m.delivery }
    $targets = switch -CaseSensitive ($legacyTarget) {
        'three-device' {
            @{ target = 'standard'; delivery = $legacyDelivery }
            @{ target = 'ipad-landscape'; delivery = $legacyDelivery }
            @{ target = 'macbook-landscape'; delivery = '4k' }
        }
        'iphone-duo' {
            @{ target = 'iphone-duo-outer'; delivery = $legacyDelivery }
            @{ target = 'iphone-duo-inner'; delivery = $legacyDelivery }
        }
        default { @{ target = $legacyTarget; delivery = $legacyDelivery } }
    }
}
$seen = [System.Collections.Generic.HashSet[string]]::new([StringComparer]::Ordinal)
$filesPerWork = 0
$specs = foreach ($item in $targets) {
    $key = [string]$item.target
    $tier = [string]$item.delivery
    if (!$catalog.Contains($key)) { throw "Unknown wallpaper target: $key" }
    if (!$seen.Add($key)) { throw "Duplicate wallpaper target: $key" }
    if ($tier -cnotin '4k','8k','2x','dual' -or
        ($tier -eq 'dual' -and $catalog[$key].Count -lt 2) -or
        ($tier -ne 'dual' -and !$catalog[$key].Contains($tier))) {
        throw "Invalid delivery '$tier' for wallpaper target '$key'."
    }
    $tiers = if ($tier -eq 'dual') { '4k', '8k' } else { $tier }
    $filesPerWork += $tiers.Count
    $sizes = foreach ($sizeTier in $tiers) {
        $width, $height = $catalog[$key][$sizeTier]
        "$width × $height（$($ratios[$key][$sizeTier])）"
    }
    "$($labels[$key]) $($sizes -join '、')"
}
$deliveryLabel = $specs -join '；'
$publicationCount = 0
if ($seen.Contains('standard')) { $publicationCount += 2 * $m.count }
if ($seen.Contains('iphone-duo-outer') -or $seen.Contains('iphone-duo-inner')) { $publicationCount += $m.count }
if ($seen.Contains('ipad-landscape')) { $publicationCount++ }
if ($seen.Contains('macbook-landscape') -or $seen.Contains('macbook-pro-16')) {
    $publicationCount++
    if ($seen.Contains('standard') -and $seen.Contains('ipad-landscape')) { $publicationCount++ }
}
$format = 'PNG'
$deliveryDirectories = @()
