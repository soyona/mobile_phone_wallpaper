param(
    [ValidateSet('check', 'upscale')]
    [string]$Action = 'check',
    [string]$InputPath,
    [string]$OutputPath,
    [string]$ConfigPath = (Join-Path $PSScriptRoot '../.runtime/upscayl.local.json')
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$project = Split-Path -Parent $PSScriptRoot
$python = Join-Path $project '.runtime/python/python.exe'
$scratch = $null
$pending = $null

function Invoke-Engine([string]$Source, [string]$Target, [int]$TimeoutSeconds) {
    $start = [Diagnostics.ProcessStartInfo]::new()
    $start.FileName = $config.engine
    $start.WorkingDirectory = Split-Path -Parent $config.engine
    $start.UseShellExecute = $false
    $start.CreateNoWindow = $true
    $start.RedirectStandardOutput = $true
    $start.RedirectStandardError = $true
    foreach ($argument in @('-i', $Source, '-o', $Target, '-m', $config.models, '-n', $config.model, '-s', '4', '-f', 'png')) {
        $start.ArgumentList.Add($argument)
    }
    $process = [Diagnostics.Process]::Start($start)
    try {
        $stdout = $process.StandardOutput.ReadToEndAsync()
        $stderr = $process.StandardError.ReadToEndAsync()
        if (!$process.WaitForExit($TimeoutSeconds * 1000)) {
            if (!$process.HasExited) {
                try { $process.Kill($true) }
                catch [InvalidOperationException] { if (!$process.HasExited) { throw } }
            }
            $process.WaitForExit()
            throw "Upscayl exceeded its ${TimeoutSeconds}s timeout."
        }
        if ($process.ExitCode -ne 0) {
            $details = (($stderr.GetAwaiter().GetResult() + "`n" + $stdout.GetAwaiter().GetResult()) -split '\r?\n' |
                Where-Object { $_.Trim() } | Select-Object -Last 5) -join ' | '
            throw "Upscayl exited with code $($process.ExitCode). $details"
        }
    } finally {
        $process.Dispose()
    }
}

function Confirm-Png([string]$Source, [string]$Target) {
    $probe = @'
import sys
from PIL import Image

with Image.open(sys.argv[1]) as source, Image.open(sys.argv[2]) as output:
    expected = (source.width * 4, source.height * 4)
    if output.format != "PNG" or output.size != expected:
        raise ValueError(f"Expected PNG {expected}, got {output.format} {output.size}")
    output.load()
'@
    & $python -I -B -X utf8 -c $probe $Source $Target
    if ($LASTEXITCODE -ne 0) { throw 'Upscayl output could not be verified.' }
}

try {
    if (!(Test-Path -LiteralPath $ConfigPath -PathType Leaf)) { throw "Missing local configuration: $ConfigPath" }
    $config = Get-Content -LiteralPath $ConfigPath -Raw -Encoding utf8 | ConvertFrom-Json
    if (![IO.Path]::IsPathFullyQualified([string]$config.engine) -or
        !(Test-Path -LiteralPath $config.engine -PathType Leaf)) { throw 'Configure an absolute path to the Upscayl engine.' }
    if (![IO.Path]::IsPathFullyQualified([string]$config.models) -or
        !(Test-Path -LiteralPath $config.models -PathType Container)) { throw 'Configure an absolute path to the model directory.' }
    if ($config.model -notmatch '^[a-zA-Z0-9][a-zA-Z0-9_-]*-4x$' -or
        [string]::IsNullOrWhiteSpace($config.version)) { throw 'Configure the Upscayl version and a 4x model name.' }
    foreach ($extension in 'param', 'bin') {
        $modelFile = Join-Path $config.models "$($config.model).$extension"
        if (!(Test-Path -LiteralPath $modelFile -PathType Leaf)) { throw "Missing model file: $modelFile" }
    }
    if (!(Test-Path -LiteralPath $python -PathType Leaf)) { throw 'The project Python runtime is required to verify PNG output.' }

    if ($Action -eq 'upscale') {
        if (!$InputPath -or !$OutputPath) { throw 'Specify an input image and an output PNG path.' }
        $source = Get-Item -LiteralPath $InputPath
        $target = & $python -B -X utf8 (Join-Path $PSScriptRoot 'workspace.py') $source.FullName $OutputPath
        if ($LASTEXITCODE -ne 0) { throw 'Invalid candidate path.' }
        if ($source.PSIsContainer -or [IO.Path]::GetExtension($target) -ne '.png') {
            throw 'Specify an input file and an output path ending in .png.'
        }
        if (Test-Path -LiteralPath $target) { throw "Output already exists: $target" }
    }

    $scratchRoot = [IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetTempPath())
    $scratch = Join-Path $scratchRoot "upscayl-$([Guid]::NewGuid().ToString('N'))"
    New-Item -ItemType Directory -Path $scratch | Out-Null
    $sample = Join-Path $scratch 'input.png'
    $sampleOutput = Join-Path $scratch 'output.png'
    & $python -I -B -X utf8 -c 'import sys; from PIL import Image; Image.new("RGB", (64, 64), (31, 79, 131)).save(sys.argv[1])' $sample
    if ($LASTEXITCODE -ne 0) { throw 'Could not create the Upscayl test image.' }
    Invoke-Engine $sample $sampleOutput 60
    Confirm-Png $sample $sampleOutput
    $settings = "Upscayl $($config.version) | $($config.model) | 4x"
    if ($Action -eq 'check') {
        Write-Output "Upscayl OK: $settings | PNG 64x64 -> 256x256"
    } else {
        $parent = Split-Path -Parent $target
        New-Item -ItemType Directory -Path $parent -Force | Out-Null
        $pending = Join-Path $parent ".upscayl-$([Guid]::NewGuid().ToString('N')).png"
        Invoke-Engine $source.FullName $pending 600
        Confirm-Png $source.FullName $pending
        [IO.File]::Move($pending, $target)
        Write-Output "$settings | $target"
    }
} catch {
    Write-Warning "Upscayl candidate unavailable. Continue with the Lanczos candidate. $($_.Exception.Message)"
    exit 2
} finally {
    if ($pending -and (Test-Path -LiteralPath $pending -PathType Leaf)) {
        Remove-Item -LiteralPath $pending -Force
    }
    if ($scratch -and (Test-Path -LiteralPath $scratch -PathType Container)) {
        # The directory is generated above; verify its resolved parent before cleanup.
        $resolved = (Resolve-Path -LiteralPath $scratch).Path
        if ([IO.Path]::GetDirectoryName($resolved) -eq $scratchRoot) {
            Remove-Item -LiteralPath $resolved -Recurse -Force
        }
    }
}
