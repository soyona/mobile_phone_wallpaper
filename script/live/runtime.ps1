param(
    [ValidateSet('install','check','live','review','verify-number','finalize','register-publish')]
    [string]$Action = 'check'
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$scriptRoot = Split-Path -Parent $PSScriptRoot
$project = Split-Path -Parent $scriptRoot
$runtime = Join-Path $project '.runtime/live'
$lockPath = Join-Path $PSScriptRoot 'runtime.json'
$lockName = $lockPath
$probe = Join-Path $scriptRoot 'wallpaper-runtime-check.py'
$installation = Join-Path $runtime 'python'
$python = Join-Path $installation 'python.exe'
if ($Action -eq 'register-publish') {
    & $python -I -B -X utf8 (Join-Path $PSScriptRoot 'register_publish.py') @args
    exit $LASTEXITCODE
}
$lock = Get-Content -LiteralPath $lockPath -Raw | ConvertFrom-Json
$archive = Join-Path $runtime 'python-win-x64.tar.gz'
$checksum = "$archive.sha256"
$pinnedSource = Join-Path $HOME '.cache/codex-runtimes/codex-primary-runtime/dependencies/python'
$installSource = if ($Action -eq 'install' -and $args.Count -gt 0) { $args[0] } else { $pinnedSource }
. (Join-Path $scriptRoot 'runtime-install.ps1')
Restore-Runtime

if ($Action -eq 'install') {
    if (!(Test-Runtime $python @('--verify-files'))) { throw "Live runtime check failed: $script:probeOutput" }
    Write-Output "Runtime OK: $script:probeOutput | live Python"
    exit 0
}
$entry = switch ($Action) {
    'check' { Join-Path $PSScriptRoot 'check.py' }
    'live' { Join-Path $scriptRoot 'motion/live.py' }
    'finalize' { Join-Path $PSScriptRoot 'finalize.py' }
    'verify-number' { Join-Path $PSScriptRoot 'verify_number.py' }
    'review' { Join-Path $scriptRoot 'review.py' }
}
if ($Action -eq 'check') { $args = @() }
if ($Action -eq 'review' -and $args -notcontains '--live') { $args += '--live' }
if ($Action -in 'verify-number','finalize') { $args = @($args | Where-Object { $_ -cne '--live' }) }
$compact = $Action -eq 'live' -and ($args -contains '--summary' -or $args[0] -eq 'promo-batch')
if ($Action -in 'live','review' -and !$compact) { Write-Output "Runtime: $script:probeOutput" }
& $python -E -s -B -X utf8 $entry @args
exit $LASTEXITCODE
