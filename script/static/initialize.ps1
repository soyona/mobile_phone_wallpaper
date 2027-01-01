[CmdletBinding()]
param(
    [Parameter(Mandatory, ParameterSetName='File')][string]$ManifestPath,
    [Parameter(Mandatory, ParameterSetName='Inline')][string]$ManifestJson,
    [string]$SetsRoot
)
& (Join-Path (Split-Path -Parent $PSScriptRoot) 'initialize-set.ps1') -WorkflowType static @PSBoundParameters
