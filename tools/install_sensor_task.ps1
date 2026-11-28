# Install the Endfield sensor bridge as a SYSTEM scheduled task.
$ErrorActionPreference = "Stop"

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host "Run this script as Administrator." -ForegroundColor Red
    exit 1
}

$source = Join-Path $PSScriptRoot "sensorbridge\publish"
$exe = Join-Path $source "sensorbridge.exe"
if (-not (Test-Path $exe)) {
    Write-Host "sensorbridge.exe not found: $exe" -ForegroundColor Red
    exit 1
}

$base = Join-Path $env:ProgramData "EndfieldHUD"
$dest = Join-Path $base "sensor"
$out = Join-Path $base "sensors.json"
New-Item -ItemType Directory -Force -Path $dest | Out-Null
New-Item -ItemType Directory -Force -Path $base | Out-Null

# SYSTEM writes; all interactive users may read the snapshot.
icacls $base /inheritance:r /grant "*S-1-5-18:(OI)(CI)F" "*S-1-5-32-544:(OI)(CI)F" "*S-1-5-32-545:(OI)(CI)R" | Out-Null
icacls $dest /grant "*S-1-5-18:(OI)(CI)F" "*S-1-5-32-544:(OI)(CI)F" "*S-1-5-32-545:(OI)(CI)R" | Out-Null

Unregister-ScheduledTask -TaskName "EndfieldHUD-Sensor" -Confirm:$false -ErrorAction SilentlyContinue
Get-Process sensorbridge -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 400
Copy-Item (Join-Path $source "*") $dest -Recurse -Force

$exeDest = Join-Path $dest "sensorbridge.exe"
$vbsPath = Join-Path $dest "run_hidden.vbs"
$vbsLines = @(
    'Set sh = CreateObject("WScript.Shell")',
    ('cmd = Chr(34) & "' + $exeDest + '" & Chr(34) & " --output " & Chr(34) & "' + $out + '" & Chr(34)'),
    'sh.Run cmd, 0, False'
)
Set-Content -LiteralPath $vbsPath -Value $vbsLines -Encoding ASCII

$action = New-ScheduledTaskAction -Execute "wscript.exe" -Argument ('"' + $vbsPath + '"') -WorkingDirectory $dest
$trigger = New-ScheduledTaskTrigger -AtStartup
$taskPrincipal = New-ScheduledTaskPrincipal -UserId "SYSTEM" -LogonType ServiceAccount -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Days 3650) -Hidden
Register-ScheduledTask -TaskName "EndfieldHUD-Sensor" -Action $action -Trigger $trigger -Principal $taskPrincipal -Settings $settings -Force | Out-Null
Start-ScheduledTask -TaskName "EndfieldHUD-Sensor"

Write-Host "Installed EndfieldHUD-Sensor (SYSTEM, highest, hidden)." -ForegroundColor Green
Start-Sleep -Seconds 15

if (-not (Test-Path $out)) {
    Write-Host "Task was created, but sensors.json was not generated in 15 seconds." -ForegroundColor Yellow
    exit 0
}

$data = Get-Content $out -Raw | ConvertFrom-Json
Write-Host ("sensor file: {0}" -f $out) -ForegroundColor Green
Write-Host ("CPU: temp={0}, power={1}, clock={2}" -f $data.cpu.temp, $data.cpu.power, $data.cpu.clock)
Write-Host ("GPU: temp={0}, usage={1}, vram={2}/{3} MB" -f $data.gpu.temp, $data.gpu.usage, $data.gpu.vram_used_mb, $data.gpu.vram_total_mb)
if ($null -eq $data.cpu.temp) {
    Write-Host "CPU temperature is still empty; the hardware or Windows kernel policy may block the sensor driver." -ForegroundColor Yellow
} else {
    Write-Host "CPU sensor is ready. HUD should show SENSOR BRIDGE OK." -ForegroundColor Green
}
