# Install the optional Endfield sensor bridge.
# MUST be run elevated (right-click -> Run as administrator, or use 安装传感器服务.bat).
$ErrorActionPreference = "Stop"

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host "请以管理员身份运行本脚本（右键 -> 以管理员身份运行）。" -ForegroundColor Red
    exit 1
}

$root = Split-Path -Parent $PSScriptRoot
$source = Join-Path $PSScriptRoot "sensorbridge\publish"
$exe = Join-Path $source "sensorbridge.exe"
if (-not (Test-Path $exe)) {
    Write-Host "找不到 $exe，请先在 tools\sensorbridge 里执行 dotnet publish。" -ForegroundColor Red
    exit 1
}

$dest = Join-Path $env:LOCALAPPDATA "EndfieldHUD\sensor"
$out = Join-Path $env:LOCALAPPDATA "EndfieldHUD\sensors.json"
New-Item -ItemType Directory -Force -Path $dest | Out-Null
New-Item -ItemType Directory -Force -Path (Split-Path $out -Parent) | Out-Null

# Stop the old task/process before replacing the binary.
Unregister-ScheduledTask -TaskName "EndfieldHUD-Sensor" -Confirm:$false -ErrorAction SilentlyContinue
Get-Process sensorbridge -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 400
Copy-Item (Join-Path $source "*") $dest -Recurse -Force

# Launch through wscript so the console bridge never flashes a window.
$exeDest = Join-Path $dest "sensorbridge.exe"
$vbsPath = Join-Path $dest "run_hidden.vbs"
$vbs = @"
Set sh = CreateObject("WScript.Shell")
cmd = Chr(34) & "$exeDest" & Chr(34) & " --output " & Chr(34) & "$out" & Chr(34)
sh.Run cmd, 0, False
"@
Set-Content -LiteralPath $vbsPath -Value $vbs -Encoding ASCII

$user = "$env:USERDOMAIN\$env:USERNAME"
$action = New-ScheduledTaskAction -Execute "wscript.exe" `
    -Argument "`"$vbsPath`"" -WorkingDirectory $dest
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$taskPrincipal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Days 3650) -Hidden
Register-ScheduledTask -TaskName "EndfieldHUD-Sensor" -Action $action -Trigger $trigger `
    -Principal $taskPrincipal -Settings $settings -Force | Out-Null
Start-ScheduledTask -TaskName "EndfieldHUD-Sensor"

Write-Host "已安装登录任务 EndfieldHUD-Sensor（最高权限，隐藏运行）。" -ForegroundColor Green
Start-Sleep -Seconds 15
if (Test-Path $out) {
    $data = Get-Content $out -Raw | ConvertFrom-Json
    Write-Host ("sensor file: {0}" -f $out) -ForegroundColor Green
    Write-Host ("CPU: temp={0}, power={1}, clock={2}" -f $data.cpu.temp, $data.cpu.power, $data.cpu.clock)
    Write-Host ("GPU: temp={0}, usage={1}, vram={2}/{3} MB" -f $data.gpu.temp, $data.gpu.usage, $data.gpu.vram_used_mb, $data.gpu.vram_total_mb)
    if ($null -eq $data.cpu.temp) {
        Write-Host "注意：CPU 温度仍为空。请确认任务以最高权限运行；必要时重启一次。" -ForegroundColor Yellow
    } else {
        Write-Host "CPU 传感器已就绪，正在关闭旧的 MSI Afterburner / RTSS..." -ForegroundColor Green
        Get-Process MSIAfterburner,RTSS -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
        Write-Host "旧监控软件已关闭；HUD 现在应显示 SENSOR BRIDGE OK。" -ForegroundColor Green
    }
} else {
    Write-Host "任务已创建，但 6 秒内未生成 $out；请查看任务计划程序中的 EndfieldHUD-Sensor。" -ForegroundColor Yellow
}
