# Genera la app de escritorio: dist\Sonora\Sonora.exe
# Úsalo también cuando YouTube cambie algo: actualiza yt-dlp y reconstruye.
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$py = "$root\backend\.venv\Scripts\python.exe"

Write-Host '1/4 Actualizando yt-dlp y herramientas de empaquetado...' -ForegroundColor Cyan
& $py -m pip install -q -U "yt-dlp[default]" pyinstaller pywebview pillow
if ($LASTEXITCODE) { throw 'pip falló' }

Write-Host '2/4 Compilando la interfaz (React)...' -ForegroundColor Cyan
Push-Location "$root\frontend"
npm run build
if ($LASTEXITCODE) { Pop-Location; throw 'npm run build falló' }
Pop-Location

Write-Host '3/4 Creando el icono...' -ForegroundColor Cyan
& $py "$root\desktop\make_icon.py"

Write-Host '4/4 Empaquetando Sonora.exe (tarda un par de minutos)...' -ForegroundColor Cyan
Push-Location "$root\backend"
& $py -m PyInstaller desktop.py `
    --name Sonora `
    --noconfirm --clean --windowed `
    --icon "$root\desktop\sonora.ico" `
    --add-data "$root\frontend\dist;frontend_dist" `
    --collect-all yt_dlp_ejs `
    --collect-submodules uvicorn `
    --collect-submodules app `
    --distpath "$root\dist" `
    --workpath "$root\build" `
    --specpath "$root\build"
$code = $LASTEXITCODE
Pop-Location
if ($code) { throw 'PyInstaller falló' }

Write-Host "`nListo: $root\dist\Sonora\Sonora.exe" -ForegroundColor Green
Write-Host 'Para crear los accesos directos ejecuta: .\desktop\install-shortcuts.ps1'
