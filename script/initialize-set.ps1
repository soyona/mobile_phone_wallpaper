# Initialize a wallpaper set from a confirmed stage-01 manifest.
#requires -Version 7.0
[CmdletBinding()]
param(
    [Parameter(Mandatory, ParameterSetName='File')][string]$ManifestPath,
    [Parameter(Mandatory, ParameterSetName='Inline')][string]$ManifestJson,
    [string]$SetsRoot = (Join-Path (Split-Path -Parent $PSScriptRoot) 'sets'),
    [ValidateSet('static','live')][string]$WorkflowType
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
$platform = if ($m.platform) { [string]$m.platform } else { '小红书' }
$type = 'static'
if ($m.PSObject.Properties['deliveryType']) {
    if ($m.deliveryType -isnot [string] -or $m.deliveryType -cnotin 'static','live') {
        throw 'deliveryType must be static or live.'
    }
    $type = $m.deliveryType
}
if ($WorkflowType) {
    if ($m.PSObject.Properties['deliveryType'] -and $type -ne $WorkflowType) {
        throw 'Manifest deliveryType conflicts with the workflow entry.'
    }
    $type = $WorkflowType
}
$prefix = if ($type -eq 'live') { 'L' } else { 'S' }
if ($setId -cnotmatch ('^' + $prefix + $monthDay + '[a-z]$')) {
    throw "setId must use $prefix followed by $monthDay and a lowercase sequence letter."
}
. (Join-Path $PSScriptRoot "$type/set-delivery.ps1")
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
$sets = Join-Path $sets $type
$template = Join-Path $sets '_template'
foreach ($directory in $sets, $template) {
    $item = Get-Item -LiteralPath $directory -Force
    if (!$item.PSIsContainer -or $item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
        throw "Expected a real workflow directory: $directory"
    }
}
$templateRecord = Join-Path $template '记录.md'
$record = Get-Content -LiteralPath $templateRecord -Raw -Encoding UTF8
if (!$record.Contains('[初始进度]') -or !$record.Contains('[已确认简报]') -or $record -notmatch '(?m)^\| \| \| \|\s*$') { throw 'Unexpected record template structure.' }

function Cell([string]$value) {
    return ($value -replace '\|','&#124;' -replace '\r?\n','<br>').Trim()
}
$name = "${date}_${theme}_${setId}"
$target = Join-Path $sets $name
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
$record = $record.Replace('# [本组主题]', "# $theme").Replace('### [小红书或抖音，每次发布复制本节]', "### $platform")
$record = $record.Replace('[已确认简报]', $brief)
$record = [regex]::Replace($record, '(?m)(## 素材来源\r?\n\r?\n[^\n]+\n[^\n]+\n)\| \| \| \|[ \t]*\r?$', [System.Text.RegularExpressions.MatchEvaluator]{ param($match) $match.Groups[1].Value + ($rows -join "`n") })

# All inputs validated before creating the destination. Never overwrite an existing set.
$lockKey = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData(
    [Text.Encoding]::UTF8.GetBytes("$sets/$date/$setId".ToUpperInvariant())))
$mutex = [Threading.Mutex]::new($false, "WallpaperSet-$lockKey")
$held = $false
try {
    try { $held = $mutex.WaitOne([TimeSpan]::FromSeconds(60)) }
    catch [Threading.AbandonedMutexException] { $held = $true }
    if (!$held) { throw "Timed out waiting for setId $setId." }
    if (Get-ChildItem -LiteralPath $sets -Directory -Filter "${date}_*_${setId}" -Force) {
        throw "setId $setId is already in use for $date."
    }
    New-Item -ItemType Directory -Path $target | Out-Null
    try {
        Get-ChildItem -LiteralPath $template -Force | Copy-Item -Destination $target -Recurse -Force
        New-Item -ItemType Directory -Path (Join-Path $target "publish/$slug") -Force | Out-Null
        foreach ($sub in $deliveryDirectories) {
            New-Item -ItemType Directory -Path (Join-Path $target $sub) -Force | Out-Null
        }
        foreach ($copy in $copies) {
            Copy-Item -LiteralPath $copy.Source -Destination (Join-Path $target ('sources/' + $copy.Name))
        }
        Set-Content -LiteralPath (Join-Path $target '记录.md') -Value $record -Encoding utf8 -NoNewline
    } catch {
        throw "Initialization incomplete at $target. Inspect before retrying. $($_.Exception.Message)"
    }
} finally {
    if ($held) { $mutex.ReleaseMutex() }
    $mutex.Dispose()
}
[pscustomobject]@{ status='initialized'; path=$target; copied=$copies.Count; sources=$rows.Count; deliveryType=$type; nextStage='03' } | ConvertTo-Json -Compress
