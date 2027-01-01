param(
    [ValidateSet('install','check','live','review','verify-number','finalize')]
    [string]$Action = 'check'
)
& (Join-Path $PSScriptRoot 'live/runtime.ps1') $Action @args
exit $LASTEXITCODE
