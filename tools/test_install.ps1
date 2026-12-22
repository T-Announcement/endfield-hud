# Only run on the disposable Windows runner for this workflow.
$ErrorActionPreference = "Stop"
if ($env:GITHUB_ACTIONS -ne 'true' -or !$env:RUNNER_TEMP) {
    throw 'Run this on a clean GitHub Actions runner only.'
}
$version = python -c "from app import __version__; print(__version__)"
$dest = Join-Path $env:RUNNER_TEMP "HUD Clean 测试 $([Guid]::NewGuid())"
$setup = (Resolve-Path "dist\EndfieldHUD-Setup-$version.exe").Path
$install = Start-Process -FilePath $setup -WindowStyle Hidden -Wait -PassThru -ArgumentList @(
    '/VERYSILENT','/NORESTART','/SUPPRESSMSGBOXES','/NOICONS','/MERGETASKS=!desktopicon',('/DIR="' + $dest + '"'))
if ($install.ExitCode) {throw "Installer exit code $($install.ExitCode)"}
$exe = "$dest\EndfieldHUD.exe"
if ((Get-FileHash $exe).Hash -ne (Get-FileHash 'dist\EndfieldHUD\EndfieldHUD.exe').Hash) {
    throw 'Wrong installed executable'
}
Get-ChildItem -File -Recurse 'dist\EndfieldHUD' | ForEach-Object {
    $relative = [IO.Path]::GetRelativePath((Resolve-Path 'dist\EndfieldHUD').Path, $_.FullName)
    $installed = Join-Path $dest $relative
    if ((Get-FileHash -LiteralPath $installed).Hash -ne (Get-FileHash -LiteralPath $_.FullName).Hash) {
        throw "Installed file mismatch $relative"
    }
}
New-Item -ItemType Directory -Force "$dest\data" | Out-Null
'{"weather":{"enabled":false}}' | Set-Content "$dest\data\config.json" -Encoding utf8
$uninst = Start-Process -FilePath "$dest\unins000.exe" -WindowStyle Hidden -Wait -PassThru -ArgumentList '/VERYSILENT /SUPPRESSMSGBOXES /NORESTART'
if ($uninst.ExitCode -or (Test-Path $exe) -or !(Test-Path "$dest\data\config.json")) {
    throw 'Uninstallation or user data retention failed'
}
