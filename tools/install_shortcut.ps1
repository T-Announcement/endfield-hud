# Recreate the desktop shortcut and Start Menu entry for the Endfield HUD.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
# Use the real Anaconda interpreter, not the venv launcher: the venv python.exe is a
# shim that puts children in a job which makes Chrome fail to start.
$pythonw = "D:\anaconda\pythonw.exe"
if (-not (Test-Path $pythonw)) { $pythonw = Join-Path $root ".venv\Scripts\pythonw.exe" }
$icon = Join-Path $root "assets\endfield.ico"
if (-not (Test-Path $pythonw)) { throw "pythonw not found: $pythonw" }
if (-not (Test-Path $icon)) { throw "icon not found: $icon" }

$ws = New-Object -ComObject WScript.Shell
$targets = @(
    (Join-Path ([Environment]::GetFolderPath("Desktop")) "终末地监控 HUD.lnk"),
    (Join-Path ([Environment]::GetFolderPath("StartMenu")) "Programs\终末地监控 HUD.lnk")
)
foreach ($path in $targets) {
    $lnk = $ws.CreateShortcut($path)
    $lnk.TargetPath = $pythonw
    $lnk.Arguments = '"' + (Join-Path $root "launch.pyw") + '"'
    $lnk.WorkingDirectory = $root
    $lnk.IconLocation = $icon
    $lnk.Description = "ENDFIELD // SYSTEM MONITOR — 副屏系统监控 HUD"
    $lnk.Save()
    Write-Output "shortcut: $path"
}
