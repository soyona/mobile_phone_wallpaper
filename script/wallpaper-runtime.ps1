[CmdletBinding(PositionalBinding=$false)]
param(
    [Parameter(Position=0)]
    [ValidateSet('install', 'check', 'export', 'export-set', 'render-static', 'check-color', 'compose', 'compose-set', 'live', 'review', 'verify-number', 'finalize')]
    [string]$Action = 'check',
    [ValidateSet('static','live')][string]$RuntimeKind,
    [Parameter(ValueFromRemainingArguments)][string[]]$Forward
)

if (!$RuntimeKind) {
    $RuntimeKind = if ($Action -eq 'live' -or ($Action -in 'finalize','verify-number','review' -and $Forward -contains '--live')) { 'live' } else { 'static' }
}
if ($RuntimeKind -eq 'static' -and $Action -in 'finalize','verify-number','review' -and $Forward -contains '--live') {
    throw "Action $Action with --live belongs to the live workflow."
}
& (Join-Path $PSScriptRoot "$RuntimeKind/runtime.ps1") $Action @Forward
exit $LASTEXITCODE
