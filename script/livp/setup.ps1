# Run from PowerShell 7 with the project Python runtime installed.
$ErrorActionPreference = 'Stop'
$root = Resolve-Path "$PSScriptRoot/../.."
$runtime = Join-Path $root '.runtime/livp'
$python = Join-Path $root '.runtime/python/python.exe'
if (!(Test-Path $python)) { throw 'Run script/wallpaper-runtime.ps1 install first.' }
New-Item -ItemType Directory -Force $runtime | Out-Null
foreach ($spec in @('pillow-heif/1.1.1','imageio-ffmpeg/0.6.0')) {
    $pkg = Invoke-RestMethod "https://pypi.org/pypi/$spec/json"
    $whl = $pkg.urls | Where-Object filename -Match '(cp312-cp312|py3-none)-win_amd64.whl$' | Select-Object -First 1
    if (!$whl) { throw "No Windows wheel for $spec" }
    $file = Join-Path $runtime $whl.filename
    if (!(Test-Path $file) -or (Get-FileHash $file).Hash -ne $whl.digests.sha256) {
        Invoke-WebRequest $whl.url -OutFile $file
    }
    if ((Get-FileHash $file).Hash -ne $whl.digests.sha256) { throw "Checksum mismatch for $spec" }
    [IO.Compression.ZipFile]::ExtractToDirectory($file,$runtime,$true)
}
Copy-Item "$runtime/pillow_heif-1.1.1.data/platlib/*.dll" $runtime -Force
& $python -c "import sys;sys.path.insert(0,sys.argv[1]);import _pillow_heif,imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())" $runtime
if ($LASTEXITCODE) { throw 'Media runtime check failed' }
