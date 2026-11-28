# Stop the HUD server and its dedicated browser window (other Chrome windows are untouched).
$ErrorActionPreference = "SilentlyContinue"
$root = Split-Path -Parent $PSScriptRoot
$pidFile = Join-Path $root "work\hud.pid"
$configPath = Join-Path $root "config.json"

$port = 8765
$profileRaw = "%LOCALAPPDATA%\EndfieldHUD\browser"
if (Test-Path $configPath) {
    try {
        $cfg = Get-Content $configPath -Raw -Encoding UTF8 | ConvertFrom-Json
        $port = [int]$cfg.port
        $profileRaw = [string]$cfg.display.browser_profile
    } catch { }
}
$profile = [Environment]::ExpandEnvironmentVariables($profileRaw)
if (-not [System.IO.Path]::IsPathRooted($profile)) { $profile = Join-Path $root $profile }

function Stop-Tree([int]$processId) {
    if ($processId -gt 0) {
        # The base-Python launcher has no shim; do not use /T so an auto-started
        # MSI Afterburner / RTSS (a legitimate child) survives a HUD stop.
        Stop-Process -Id $processId -Force -ErrorAction SilentlyContinue
    }
}

$stopped = $false
if (Test-Path $pidFile) {
    $hudPid = (Get-Content $pidFile -Raw).Trim()
    if ($hudPid -match '^\d+$') {
        $info = Get-CimInstance Win32_Process -Filter "ProcessId=$hudPid"
        $isHud = $info -and ($info.Name -match '^pythonw?\.exe$') -and ($info.CommandLine -match 'app\.server|launch\.pyw|endfield-hud')
        if ($isHud) {
            Stop-Tree ([int]$hudPid)
            Write-Output "stopped HUD process pid=$hudPid"
            $stopped = $true
        }
    }
    Remove-Item $pidFile -Force
}

if (-not $stopped) {
    $owner = (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue |
              Select-Object -First 1 -ExpandProperty OwningProcess)
    if ($owner) {
        $info = Get-CimInstance Win32_Process -Filter "ProcessId=$owner"
        if ($info -and $info.Name -match '^pythonw?\.exe$' -and $info.CommandLine -match 'app\.server|launch\.pyw|endfield-hud') {
            Stop-Tree ([int]$owner)
            Write-Output "stopped HUD listener pid=$owner on port $port"
            $stopped = $true
        }
    }
}

# The app runs in its own profile; only close Chromium processes using that profile.
$escaped = [regex]::Escape($profile)
Get-CimInstance Win32_Process -Filter "Name='chrome.exe' OR Name='msedge.exe'" | ForEach-Object {
    if ($_.CommandLine -and $_.CommandLine -match $escaped) {
        Stop-Process -Id $_.ProcessId -Force
    }
}

if (-not $stopped) { Write-Output "No running HUD server found." }
Write-Output "HUD stopped."

