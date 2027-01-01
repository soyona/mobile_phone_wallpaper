param([Parameter(Mandatory)][ValidatePattern('^(?-i:[A-Z][0-9]{4}|[SL][0-9]{4}[a-z])$')][string]$Number)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing
$config = Get-Content (Join-Path $PSScriptRoot '../library/brand/work-number.json') -Raw | ConvertFrom-Json
$font = [Drawing.Font]::new($config.font, [single]$config.size, [Drawing.FontStyle]::Regular, [Drawing.GraphicsUnit]::Pixel)
if ($font.Name -ne $config.font) { throw "Missing font: $($config.font)" }
$bitmap = [Drawing.Bitmap]::new(256,80)
$graphics = [Drawing.Graphics]::FromImage($bitmap)
$graphics.TextRenderingHint = 'AntiAliasGridFit'
$format = [Drawing.StringFormat]::GenericTypographic
$x = 240.0
for ($i=$Number.Length-1; $i -ge 0; $i--) {
    $char = [string]$Number[$i]
    $x -= $graphics.MeasureString($char,$font,1000,$format).Width
    $graphics.DrawString($char,$font,[Drawing.Brushes]::White,[single]$x,[single]10,$format)
    $x -= $config.tracking
}
$stream = [IO.MemoryStream]::new()
$bitmap.Save($stream,[Drawing.Imaging.ImageFormat]::Png)
[Convert]::ToBase64String($stream.ToArray())
