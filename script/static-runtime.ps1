param(
    [ValidateSet('install','check','export','export-set','render-static','check-color','compose','compose-set','review','verify-number','finalize')]
    [string]$Action = 'check'
)
& (Join-Path $PSScriptRoot 'static/runtime.ps1') $Action @args
exit $LASTEXITCODE
