param(
    [switch]$SkipInstaller
)

$ErrorActionPreference = "Stop"

$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root ".venv\Scripts\python.exe"

if (-not (Test-Path -LiteralPath $python)) {
    throw "Virtual environment not found: $python"
}

$constants = Join-Path $root "app\core\constants.py"
$versionMatch = Select-String -Path $constants -Pattern '^APP_VERSION = "(.+)"$' | Select-Object -First 1
if (-not $versionMatch) {
    throw "Could not read APP_VERSION from $constants"
}
$version = $versionMatch.Matches[0].Groups[1].Value
$versionParts = @($version.Split("."))
while ($versionParts.Count -lt 4) {
    $versionParts += "0"
}
$version4 = ($versionParts[0..3] -join ".")

& $python -m pip install --upgrade pyinstaller
if (-not $?) { throw "Failed to install PyInstaller." }

& $python (Join-Path $root "scripts\make_icon.py")
if (-not $?) { throw "Failed to generate the application icon." }

Push-Location $root
try {
    & $python -m PyInstaller --noconfirm --clean (Join-Path $root "konverta.spec")
    if (-not $?) { throw "PyInstaller build failed." }

    Copy-Item -LiteralPath (Join-Path $root "THIRD_PARTY_NOTICES.md") -Destination (Join-Path $root "dist\Konverta\THIRD_PARTY_NOTICES.md") -Force
    Copy-Item -LiteralPath (Join-Path $root "LICENSE") -Destination (Join-Path $root "dist\Konverta\LICENSE") -Force

    & $python -m PyInstaller --noconfirm --clean (Join-Path $root "smoke.spec")
    if (-not $?) { throw "Smoke test build failed." }

    & (Join-Path $root "dist\KonvertaSmokeTest\KonvertaSmokeTest.exe")
    if (-not $?) { throw "Bundled smoke test failed." }

    if (-not $SkipInstaller) {
        $iscc = @(
            "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
            "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
            "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe"
        ) | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1

        if (-not $iscc) {
            throw "Inno Setup 6 not found. Install it with: winget install --id JRSoftware.InnoSetup -e"
        }

        & $iscc "/DMyAppVersion=$version" "/DMyAppVersion4=$version4" (Join-Path $root "installer\konverta.iss")
        if (-not $?) { throw "Installer build failed." }
    }
}
finally {
    Pop-Location
}

Write-Host "App build complete: $(Join-Path $root 'dist\Konverta\Konverta.exe')"
if (-not $SkipInstaller) {
    Write-Host "Installer complete: $(Join-Path $root "dist\Konverta-Setup-$version.exe")"
}
