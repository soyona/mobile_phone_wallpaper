# Initialize a wallpaper set from a confirmed stage-01 manifest.
#requires -Version 7.0
[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$ManifestPath,
    [string]$SetsRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) 'sets')
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$m = Get-Content -LiteralPath $ManifestPath -Raw -Encoding UTF8 | ConvertFrom-Json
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
$delivery = if ($null -eq $m.delivery) { '4k' } else { [string]$m.delivery }
$deliveryLabel = switch -CaseSensitive ($delivery) {
    '4k' { '4K 竖屏版' }
    '8k' { '8K 全面屏版' }
    'dual' { '双规格（4K 竖屏版 + 8K 全面屏版）' }
    default { throw 'delivery must be 4k, 8k, or dual.' }
}
$wallpaperTarget = if ($null -eq $m.wallpaperTarget) { 'standard' } else { [string]$m.wallpaperTarget }
$targetLabel = switch -CaseSensitive ($wallpaperTarget) {
    'standard' { '' }
    'iphone-duo' { 'iPhone Duo 内外屏' }
    'iphone-duo-outer' { 'iPhone Duo 外屏' }
    'iphone-duo-inner' { 'iPhone Duo 内屏' }
    'ipad-landscape' { 'iPad 横屏（4:3）' }
    'ipad-portrait' { 'iPad 竖屏（3:4）' }
    default { throw 'wallpaperTarget must be standard, iphone-duo, iphone-duo-outer, iphone-duo-inner, ipad-landscape, or ipad-portrait.' }
}
if ($targetLabel) {
    $tierLabel = if ($delivery -eq 'dual') { '4K + 8K' } else { $delivery.ToUpperInvariant() }
    $deliveryLabel = "$targetLabel · $tierLabel"
}
$slug = switch ($platform) {
    '小红书' { 'xhs' }
    '抖音' { 'douyin' }
    default { [string]$m.platformDirectory }
}
if ($slug -notmatch '^[a-z][a-z0-9_-]*$') { throw 'Unknown platform: provide a valid platformDirectory.' }
$sets = (Resolve-Path -LiteralPath $SetsRoot).Path
$template = Join-Path $sets '_template'
$templateRecord = Join-Path $template '记录.md'
$record = Get-Content -LiteralPath $templateRecord -Raw -Encoding UTF8
if ($record -notmatch '(?s)## 创作简报\r?\n.*?(?=## 实际提示词)' -or $record -notmatch '(?m)^\| \| \| \|\s*$') { throw 'Unexpected record template structure.' }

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

$brief = "## 创作简报`n`n- 主题：$theme`n- 数量：$($m.count)`n- 交付规格：$deliveryLabel`n- 发布平台：$platform`n`n$(([string]$m.brief).Trim())`n`n## 当前进度`n`n- 阶段 01：创作简报已确认。`n- 阶段 02：初始化完成。`n- 待执行：阶段 03 生成壁纸。`n`n"
$record = $record.Replace('# [本组主题]', "# $theme").Replace('### [小红书或抖音，每次发布复制本节]', "### $platform").Replace('[作品组编号]', $setId)
$record = [regex]::Replace($record, '(?s)## 创作简报\r?\n.*?(?=## 实际提示词)', [System.Text.RegularExpressions.MatchEvaluator]{ param($match) $brief })
$record = [regex]::Replace($record, '(?m)(## 素材来源\r?\n\r?\n[^\n]+\n[^\n]+\n)\| \| \| \|[ \t]*\r?$', [System.Text.RegularExpressions.MatchEvaluator]{ param($match) $match.Groups[1].Value + ($rows -join "`n") })

# All inputs validated before creating the destination. Never overwrite an existing set.
New-Item -ItemType Directory -Path $target | Out-Null
try {
    Get-ChildItem -LiteralPath $template -Force | Copy-Item -Destination $target -Recurse -Force
    New-Item -ItemType Directory -Path (Join-Path $target "publish/$slug") -Force | Out-Null
    foreach ($copy in $copies) {
        Copy-Item -LiteralPath $copy.Source -Destination (Join-Path $target ('sources/' + $copy.Name))
    }
    Set-Content -LiteralPath (Join-Path $target '记录.md') -Value $record -Encoding utf8 -NoNewline
} catch {
    throw "Initialization incomplete at $target. Inspect before retrying. $($_.Exception.Message)"
}
[pscustomobject]@{ status='initialized'; path=$target; copied=$copies.Count; sources=$rows.Count; nextStage='03' } | ConvertTo-Json -Compress
