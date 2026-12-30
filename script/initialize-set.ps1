# Initialize a wallpaper set from a confirmed stage-01 manifest.
#requires -Version 7.0
[CmdletBinding()]
param(
    [Parameter(Mandatory, ParameterSetName='File')][string]$ManifestPath,
    [Parameter(Mandatory, ParameterSetName='Inline')][string]$ManifestJson,
    [string]$SetsRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) 'sets')
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if ($PSCmdlet.ParameterSetName -eq 'File') {
    $ManifestJson = Get-Content -LiteralPath $ManifestPath -Raw -Encoding UTF8
}
$m = $ManifestJson | ConvertFrom-Json
$theme = ([string]$m.theme).Trim()
if (!$theme -or $theme -match '[<>:"/\\|?*\x00-\x1f]' -or $theme.EndsWith('.') -or $theme -in '.', '..') { throw 'Invalid theme for directory name.' }
if ($m.count -isnot [long] -and $m.count -isnot [int]) { throw 'count must be a positive integer.' }
if ($m.count -lt 1 -or [string]::IsNullOrWhiteSpace([string]$m.brief)) { throw 'Confirmed brief and positive count are required.' }
$date = if ($m.date) { [datetime]::ParseExact([string]$m.date,'yyyy-MM-dd',[cultureinfo]::InvariantCulture).ToString('yyyy-MM-dd') } else { Get-Date -Format yyyy-MM-dd }
$setId = ([string]$m.setId).Trim()
$monthDay = $date.Substring(5).Replace('-', '')
if ($setId -cnotmatch "^[A-Z]${monthDay}$") {
    throw "setId must be a user-provided uppercase letter followed by $monthDay."
}
$platform = if ($m.platform) { [string]$m.platform } else { '小红书' }
$type = 'static'
if ($m.PSObject.Properties['deliveryType']) {
    if ($m.deliveryType -isnot [string] -or $m.deliveryType -cnotin 'static','live') {
        throw 'deliveryType must be static or live.'
    }
    $type = $m.deliveryType
}
$catalog = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'wallpaper-sizes.json') -Raw -Encoding UTF8 | ConvertFrom-Json -AsHashtable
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
if ($type -eq 'live') {
    if ($platform -ne '小红书' -or $m.PSObject.Properties['wallpaperTargets'] -or
        $m.PSObject.Properties['wallpaperTarget'] -or $m.PSObject.Properties['delivery']) {
        throw 'Live is iPhone / 小红书 only. Omit static wallpaperTargets, wallpaperTarget and delivery.'
    }
    $targets = @()
} elseif ($m.PSObject.Properties['wallpaperTargets']) {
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
if ($type -eq 'live') {
    $format = 'LIVP'
    $deliveryLabel = 'iPhone 实况锁屏'
    $filesPerWork = 1
    $publicationCount = 3 * $m.count
}
$slug = switch ($platform) {
    '小红书' { 'xhs' }
    '抖音' { 'douyin' }
    default { [string]$m.platformDirectory }
}
if ($slug -notmatch '^[a-z][a-z0-9_-]*$') { throw 'Unknown platform: provide a valid platformDirectory.' }
$sets = (Resolve-Path -LiteralPath $SetsRoot).Path
$materials = Join-Path $root 'inbox'
if ($sets -eq $materials -or $sets.StartsWith($materials + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Root inbox is reserved for input materials.'
}
$template = Join-Path $sets '_template'
$templateRecord = Join-Path $template '记录.md'
$record = Get-Content -LiteralPath $templateRecord -Raw -Encoding UTF8
if (!$record.Contains('[初始进度]') -or !$record.Contains('[已确认简报]') -or $record -notmatch '(?m)^\| \| \| \|\s*$') { throw 'Unexpected record template structure.' }

function Cell([string]$value) {
    return ($value -replace '\|','&#124;' -replace '\r?\n','<br>').Trim()
}
$name = "${date}_${theme}_${setId}"
$target = Join-Path $sets $name
if (Get-ChildItem -LiteralPath $sets -Directory -Filter "${date}_*_${setId}" -Force) {
    throw "setId $setId is already in use for $date."
}
$rows = [System.Collections.Generic.List[string]]::new()
$copies = [System.Collections.Generic.List[object]]::new()
$names = [System.Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
foreach ($item in @($m.sources)) {
    if ($null -eq $item) { continue }
    $location = [string]$item.location
    $kind = [string]$item.kind
    if ([string]::IsNullOrWhiteSpace($location) -or [string]::IsNullOrWhiteSpace([string]$item.usage)) { throw 'Each source requires location and usage.' }
    $origin = if ($item.origin) { [string]$item.origin } else { '待补充' }
    if ($kind -eq 'link') {
        if ($location -notmatch '^https?://[^\s]+$') { throw "Invalid source URL: $location" }
        $destination = $location
        if (!$item.origin) { $origin = $location }
    } elseif ($kind -in 'copy','reference') {
        $path = if ([IO.Path]::IsPathRooted($location)) { $location } else { Join-Path $root $location }
        $file = Get-Item -LiteralPath $path
        if ($file.PSIsContainer) { throw "Source must be a file: $location" }
        if ($kind -eq 'copy') {
            if (!$names.Add($file.Name) -or $file.Name -eq '.gitkeep') { throw "Duplicate or reserved source filename: $($file.Name)" }
            $destination = 'sources/' + $file.Name
            $copies.Add(@{ Source = $file.FullName; Name = $file.Name })
        } else {
            $library = [IO.Path]::GetFullPath((Join-Path $root 'library')) + [IO.Path]::DirectorySeparatorChar
            if (!$file.FullName.StartsWith($library,[StringComparison]::OrdinalIgnoreCase)) { throw 'reference must point to a project library file.' }
            $destination = [IO.Path]::GetRelativePath($target,$file.FullName).Replace('\','/')
        }
    } else { throw "Unsupported source kind: $kind" }
    $rows.Add("| $(Cell $destination) | $(Cell $origin) | $(Cell ([string]$item.usage)) |")
}
if ($rows.Count -eq 0) { $rows.Add('| 无参考素材 | — | 根据原创意向创作 |') }

$progress = "- 阶段 01：创作简报已确认。`n- 阶段 02：初始化完成。`n- 待执行：阶段 03A 主壁纸创作。"
$brief = "- 编号：$setId`n- 主题：$theme`n- 作品数量：$($m.count)`n- 壁纸成品：$($filesPerWork * $m.count) 张 $format`n- 交付规格：$deliveryLabel`n- 默认宣传图：$publicationCount 张`n- 发布平台：$platform`n`n$(([string]$m.brief).Trim())"
$record = $record.Replace('[交付类型]', $type).Replace('[初始进度]', $progress)
if ($type -eq 'static') {
    $record = [regex]::Replace($record, '(?s)## 实况制作与验收\r?\n.*?(?=## 平台发布)', '')
    $record = $record -replace '(?m)^领取闭环：待核实\r?\n(\r?\n)?', ''
}
$record = $record.Replace('# [本组主题]', "# $theme").Replace('### [小红书或抖音，每次发布复制本节]', "### $platform")
$record = $record.Replace('[已确认简报]', $brief)
$record = [regex]::Replace($record, '(?m)(## 素材来源\r?\n\r?\n[^\n]+\n[^\n]+\n)\| \| \| \|[ \t]*\r?$', [System.Text.RegularExpressions.MatchEvaluator]{ param($match) $match.Groups[1].Value + ($rows -join "`n") })

# All inputs validated before creating the destination. Never overwrite an existing set.
New-Item -ItemType Directory -Path $target | Out-Null
try {
    Get-ChildItem -LiteralPath $template -Force | Copy-Item -Destination $target -Recurse -Force
    New-Item -ItemType Directory -Path (Join-Path $target "publish/$slug") -Force | Out-Null
    if ($type -eq 'live') {
        foreach ($sub in 'motion','publish/xhs/live') {
            New-Item -ItemType Directory -Path (Join-Path $target $sub) -Force | Out-Null
        }
    }
    foreach ($copy in $copies) {
        Copy-Item -LiteralPath $copy.Source -Destination (Join-Path $target ('sources/' + $copy.Name))
    }
    Set-Content -LiteralPath (Join-Path $target '记录.md') -Value $record -Encoding utf8 -NoNewline
} catch {
    throw "Initialization incomplete at $target. Inspect before retrying. $($_.Exception.Message)"
}
[pscustomobject]@{ status='initialized'; path=$target; copied=$copies.Count; sources=$rows.Count; deliveryType=$type; nextStage='03' } | ConvertTo-Json -Compress
