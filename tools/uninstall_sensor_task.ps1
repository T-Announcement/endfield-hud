# Remove the Endfield sensor bridge task and its copied binaries.
# Run elevated.
$ErrorActionPreference = "SilentlyContinue"
Unregister-ScheduledTask -TaskName "EndfieldHUD-Sensor" -Confirm:$false
Get-Process sensorbridge | Stop-Process -Force
Remove-Item (Join-Path $env:ProgramData "EndfieldHUD\sensor") -Recurse -Force
Remove-Item (Join-Path $env:ProgramData "EndfieldHUD\sensors.json") -Force
Remove-Item (Join-Path $env:LOCALAPPDATA "EndfieldHUD\sensor") -Recurse -Force
Remove-Item (Join-Path $env:LOCALAPPDATA "EndfieldHUD\sensors.json") -Force
Write-Host "EndfieldHUD-Sensor removed." -ForegroundColor Green
