$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot

Write-Host "1. Building React frontend (desktop/dist)..."
Push-Location "$Root\desktop"
npm run build
Pop-Location

Write-Host "2. Generating Windows application icon..."
python "$Root\packaging\windows\generate_icon.py"

Write-Host "3. Bundling EduPredict desktop executable via PyInstaller..."
python -m PyInstaller --noconfirm --clean `
    --workpath "$Root\build_pyinstaller" `
    --distpath "$Root\dist_app" `
    "$Root\packaging\pyinstaller\EduPredict.spec"

# Copy icon inside _internal so Start Menu shortcut can reference it cleanly if needed
Copy-Item "$Root\packaging\windows\edupredict.ico" "$Root\dist_app\EduPredict\_internal\edupredict.ico" -Force

$Iscc = @(
    "C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
    "C:\Program Files\Inno Setup 6\ISCC.exe",
    "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
) | Where-Object { Test-Path $_ } | Select-Object -First 1

if ($Iscc) {
    Write-Host "4. Compiling Windows Installer with Inno Setup ($Iscc)..."
    & $Iscc "$Root\packaging\windows\EduPredict.iss"
    Write-Host "Installer created in $Root\dist_installer\"
} else {
    Write-Warning "Inno Setup (ISCC.exe) not found; skipping installer compilation."
}
