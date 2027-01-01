param(
    [ValidateSet('install','check','export','export-set','render-static','check-color','compose','compose-set','review','verify-number','finalize','record-publication')]
    [string]$Action = 'check'
)

$ErrorActionPreference = 'Stop'
if ($Action -eq 'record-publication') {
    $python = Join-Path $PSScriptRoot '../../.runtime/python/python.exe'
    & $python -I -B -X utf8 (Join-Path $PSScriptRoot 'record_publication.py') @args
    exit $LASTEXITCODE
}
if ($Action -in 'review','verify-number','finalize' -and $args -contains '--live') {
    throw 'Use script/live/runtime.ps1 for live work.'
}
$PSNativeCommandUseErrorActionPreference = $false
$scriptRoot = Split-Path -Parent $PSScriptRoot
$project = Split-Path -Parent $scriptRoot
$runtime = Join-Path $project '.runtime'
$lockPath = Join-Path $PSScriptRoot 'runtime.json'
$lockName = $lockPath
$probe = Join-Path $scriptRoot 'wallpaper-runtime-check.py'
$installation = Join-Path $runtime 'python'
$python = Join-Path $installation 'python.exe'
$lock = Get-Content -LiteralPath $lockPath -Raw | ConvertFrom-Json
$archive = Join-Path $runtime 'python-win-x64.tar.gz'
$checksum = "$archive.sha256"
$pinnedSource = Join-Path $HOME '.cache/codex-runtimes/codex-primary-runtime/dependencies/python'
$installSource = if ($Action -eq 'install' -and $args.Count -gt 0) { $args[0] } else { $pinnedSource }
. (Join-Path $scriptRoot 'runtime-install.ps1')
Restore-Runtime

if ($Action -in 'install','check') {
    $options = @()
    if ($Action -eq 'install') { $options += '--verify-files' }
    if (!(Test-Runtime $python $options)) { throw "Wallpaper runtime check failed: $script:probeOutput" }
    & $python -I -B -X utf8 (Join-Path $PSScriptRoot 'check.py')
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
    Write-Output "Runtime OK: $script:probeOutput | 4K + XHS lock screen"
    exit 0
}

$entry = switch ($Action) {
    'export-set' { Join-Path $scriptRoot 'static-batch.py' }
    'compose-set' { Join-Path $scriptRoot 'static-batch.py' }
    'finalize' { Join-Path $PSScriptRoot 'finalize.py' }
    'verify-number' { Join-Path $PSScriptRoot 'verify_number.py' }
    'review' { Join-Path $scriptRoot 'review.py' }
    'check-color' { Join-Path $scriptRoot 'check-color.py' }
    'render-static' { Join-Path $scriptRoot 'render-static.py' }
    'export' { Join-Path $scriptRoot 'export-wallpaper.py' }
    'compose' { Join-Path $project 'library/devices/Generic/Studio-01/source/compose-publication.py' }
}
if ($Action -in 'export-set','compose-set') {
    # Keep the JSON argument intact and stream each completed job during long batches.
    if ($PSVersionTable.PSVersion -ge [version]'7.3') {
        $PSNativeCommandArgumentPassing = 'Standard'
    }
    & $python -u -E -s -B -X utf8 $entry $Action.ToLowerInvariant() @args
    exit $LASTEXITCODE
} elseif ($Action -notin 'verify-number','finalize') {
    Write-Output "Runtime: $script:probeOutput"
}
& $python -E -s -B -X utf8 $entry @args
exit $LASTEXITCODE
