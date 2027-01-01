[CmdletBinding()]
param(
    [Parameter(Mandatory, ParameterSetName='File')][string]$ManifestPath,
    [Parameter(Mandatory, ParameterSetName='Inline')][string]$ManifestJson,
    [string]$SetsRoot
)
& (Join-Path $PSScriptRoot 'static/initialize.ps1') @PSBoundParameters
