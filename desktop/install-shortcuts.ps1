# Crea accesos directos a Sonora en el Escritorio y en el menú Inicio
$exe = Resolve-Path "$PSScriptRoot\..\dist\Sonora\Sonora.exe" -ErrorAction Stop
$shell = New-Object -ComObject WScript.Shell
$targets = @(
    [Environment]::GetFolderPath('Desktop'),
    (Join-Path ([Environment]::GetFolderPath('Programs')) '')
)
foreach ($dir in $targets) {
    $lnk = $shell.CreateShortcut((Join-Path $dir 'Sonora.lnk'))
    $lnk.TargetPath = $exe.Path
    $lnk.WorkingDirectory = Split-Path $exe.Path
    $lnk.IconLocation = "$($exe.Path),0"
    $lnk.Description = 'Sonora - YouTube a MP3'
    $lnk.Save()
    Write-Host "Acceso directo creado en $dir"
}
