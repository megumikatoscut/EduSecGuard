param(
    [string]$PythonExe = "$(Join-Path $PSScriptRoot '..\.venv39\Scripts\python.exe')",
    [string]$AppName = "SCUTAcademicPlatform"
)

$ErrorActionPreference = "Stop"

$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$distDir = Join-Path $root "dist"
$buildDir = Join-Path $root "build"
$assetsDir = Join-Path $root "build_assets"
$iconPath = Join-Path $assetsDir "app_icon.ico"
$entryFile = Join-Path $root "ui_login.py"

function Resolve-ProjectFile([string]$Pattern) {
    $match = Get-ChildItem -Path $root -File | Where-Object { $_.Name -like $Pattern } | Select-Object -First 1
    if (-not $match) {
        throw "Project file not found for pattern: $Pattern"
    }
    return $match.FullName
}

if (-not (Test-Path $PythonExe)) {
    throw "Python executable not found: $PythonExe"
}

& $PythonExe (Join-Path $root "scripts\generate_app_icon.py")

$logoJpg = Resolve-ProjectFile "*logo2.jpg"
$logoPng = Resolve-ProjectFile "*logo.png"

$addDataArgs = @(
    "--add-data", "${logoJpg};.",
    "--add-data", "${logoPng};.",
    "--add-data", "$root\init_security_tables.sql;."
)

& $PythonExe -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --windowed `
    --name $AppName `
    --icon $iconPath `
    --collect-submodules argon2 `
    --collect-submodules cryptography `
    @addDataArgs `
    $entryFile

Write-Host ""
Write-Host "Build completed:"
Write-Host (Join-Path $distDir "$AppName.exe")
