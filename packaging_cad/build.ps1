$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
Set-Location $root

python -m PyInstaller --noconfirm --onefile --windowed `
    --name CADView `
    --add-data "freecad_macro\build_from_json.py;freecad_macro" `
    --exclude-module torch `
    --exclude-module torchaudio `
    --exclude-module torchvision `
    --exclude-module numpy `
    --exclude-module scipy `
    --exclude-module PIL `
    --exclude-module matplotlib `
    --exclude-module pandas `
    --exclude-module faster_whisper `
    --exclude-module ctranslate2 `
    --exclude-module demucs `
    --exclude-module IPython `
    --exclude-module pytest `
    main.py

if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

$exe = Get-Item (Join-Path $root 'dist\CADView.exe')
Write-Output ("Built: {0} ({1:N0} bytes)" -f $exe.FullName, $exe.Length)
