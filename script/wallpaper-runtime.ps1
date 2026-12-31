param(
    [ValidateSet('install', 'check', 'export', 'export-set', 'render-static', 'check-color', 'compose', 'compose-set', 'live', 'review', 'verify-number', 'finalize')]
    [string]$Action = 'check'
)

$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$project = Split-Path -Parent $PSScriptRoot
$runtime = Join-Path $project '.runtime'
$installation = Join-Path $runtime 'python'
$python = Join-Path $installation 'python.exe'
$lock = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'wallpaper-runtime.json') -Raw | ConvertFrom-Json
$probe = Join-Path $PSScriptRoot 'wallpaper-runtime-check.py'
$archive = Join-Path $runtime 'python-win-x64.tar.gz'
$checksum = "$archive.sha256"
$pinnedSource = Join-Path $HOME '.cache/codex-runtimes/codex-primary-runtime/dependencies/python'
$installSource = if ($Action -eq 'install' -and $args.Count -gt 0) { $args[0] } else { $pinnedSource }

function Test-Runtime([string]$Executable, [string[]]$Options = @()) {
    if (!(Test-Path -LiteralPath $Executable -PathType Leaf)) { return $false }
    try {
        $script:probeOutput = & $Executable -I -B -X utf8 $probe @Options 2>&1
        return $LASTEXITCODE -eq 0
    } catch {
        $script:probeOutput = $_
        return $false
    }
}

function Copy-LockedRuntime([string]$Source, [string]$Destination) {
    if (!(Test-Path -LiteralPath (Join-Path $Source 'python.exe') -PathType Leaf)) {
        throw "Pinned Python source unavailable: $Source. Restore the offline archive or run install with the path to the locked Python directory."
    }
    $Source = (Resolve-Path -LiteralPath $Source).Path
    if (!(Test-Runtime (Join-Path $Source 'python.exe') @('--verify-files'))) {
        throw "Python source does not match wallpaper-runtime.json: $script:probeOutput"
    }
    foreach ($name in @($lock.pythonFiles.PSObject.Properties.Name) + @('python3.dll', 'vcruntime140.dll', 'vcruntime140_1.dll', 'LICENSE.txt')) {
        Copy-Item -LiteralPath (Join-Path $Source $name) -Destination $Destination
    }
    foreach ($directory in 'DLLs', 'Lib') {
        & robocopy.exe (Join-Path $Source $directory) (Join-Path $Destination $directory) /E /XD site-packages __pycache__ /XF '*.pyc' /NJH /NJS /NDL /NFL /NC /NS /NP /R:1 /W:1 | Out-Null
        if ($LASTEXITCODE -ge 8) { throw "Failed to copy Python $directory (robocopy exit $LASTEXITCODE)." }
    }
    $site = Join-Path $Destination 'Lib/site-packages'
    New-Item -ItemType Directory -Path $site | Out-Null
    foreach ($package in $lock.packages.PSObject.Properties) {
        $directories = @($package.Value.directories) + "$($package.Name)-$($package.Value.version).dist-info"
        foreach ($directory in $directories) {
            Copy-Item -LiteralPath (Join-Path $Source "Lib/site-packages/$directory") -Destination $site -Recurse
        }
    }
}

function Restore-Runtime {
    if (Test-Runtime $python) { return }
    New-Item -ItemType Directory -Path $runtime -Force | Out-Null
    # Serialize repairs so parallel stage commands never see a partial installation.
    $key = [Convert]::ToHexString([Security.Cryptography.SHA256]::HashData([Text.Encoding]::UTF8.GetBytes($runtime.ToUpperInvariant())))
    $mutex = [Threading.Mutex]::new($false, "WallpaperRuntime-$key")
    $held = $false
    try {
        try { $held = $mutex.WaitOne([TimeSpan]::FromSeconds(60)) }
        catch [Threading.AbandonedMutexException] { $held = $true }
        if (!$held) { throw 'Timed out waiting for the wallpaper runtime to finish installing.' }
        if (Test-Runtime $python) { return }

        $id = [Guid]::NewGuid().ToString('N')
        $staging = Join-Path $runtime "staging-$id"
        New-Item -ItemType Directory -Path $staging | Out-Null
        $hasBackup = (Test-Path -LiteralPath $archive -PathType Leaf) -and
                     (Test-Path -LiteralPath $checksum -PathType Leaf) -and
                     ((Get-FileHash -LiteralPath $archive).Hash -eq (Get-Content -LiteralPath $checksum -Raw).Trim())
        if ($hasBackup) {
            & tar.exe -xzf $archive -C $staging
            if ($LASTEXITCODE -ne 0) { throw "Failed to extract the offline archive: $archive" }
        } else {
            Copy-LockedRuntime $installSource $staging
        }
        if (!(Test-Runtime (Join-Path $staging 'python.exe') @('--verify-files'))) {
            throw "Staged wallpaper runtime failed validation: $script:probeOutput"
        }
        if (!$hasBackup) {
            $pendingArchive = "$archive.$id.pending"
            & tar.exe -czf $pendingArchive -C $staging .
            if ($LASTEXITCODE -ne 0) { throw 'Failed to create the offline wallpaper runtime archive.' }
            $digest = (Get-FileHash -LiteralPath $pendingArchive).Hash
            Move-Item -LiteralPath $pendingArchive -Destination $archive -Force
            Set-Content -LiteralPath $checksum -Value $digest -Encoding ascii
        }
        if (Test-Path -LiteralPath $installation) {
            Move-Item -LiteralPath $installation -Destination (Join-Path $runtime "quarantine-$id")
        }
        Move-Item -LiteralPath $staging -Destination $installation
    } finally {
        if ($held) { $mutex.ReleaseMutex() }
        $mutex.Dispose()
    }
}

Restore-Runtime
if ($Action -in 'install', 'check') {
    $options = if ($Action -eq 'install') { @('--verify-files', '--smoke') } else { @('--smoke') }
    if (!(Test-Runtime $python $options)) { throw "Wallpaper runtime check failed: $script:probeOutput" }
    Write-Output "Runtime OK: $script:probeOutput | 4K + XHS lock screen"
    exit 0
}

$entry = if ($Action -in 'export-set', 'compose-set') {
    & $python -E -s -B -X utf8 (Join-Path $PSScriptRoot 'static-batch.py') $Action.ToLowerInvariant() @args
    exit $LASTEXITCODE
} elseif ($Action -eq 'finalize') {
    Join-Path $PSScriptRoot 'finalize.py'
} elseif ($Action -eq 'verify-number') {
    Join-Path $PSScriptRoot 'verify-work-number.py'
} elseif ($Action -eq 'review') {
    Join-Path $PSScriptRoot 'review.py'
} elseif ($Action -eq 'live') {
    Join-Path $PSScriptRoot 'motion/live.py'
} elseif ($Action -eq 'check-color') {
    Join-Path $PSScriptRoot 'check-color.py'
} elseif ($Action -eq 'render-static') {
    Join-Path $PSScriptRoot 'render-static.py'
} elseif ($Action -eq 'export') {
    Join-Path $PSScriptRoot 'export-wallpaper.py'
} else {
    Join-Path $project 'library/devices/Generic/Studio-01/source/compose-publication.py'
}
if ($Action -notin 'verify-number', 'finalize') { Write-Output "Runtime: $script:probeOutput" }
& $python -E -s -B -X utf8 $entry @args
exit $LASTEXITCODE
