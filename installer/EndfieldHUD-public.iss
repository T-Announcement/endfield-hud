#define MyAppName "ENDFIELD HUD"
#define MyAppVersion "1.2.7"
#define MyAppExe "EndfieldHUD.exe"
#define MyAppPublisher "T-Announcement"
#define MyAppURL "https://github.com/T-Announcement/endfield-hud"

[Setup]
AppId={{E7C6D2A0-5F8B-4F7E-9D3A-4B7C1A2D8E61}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}/issues
AppUpdatesURL={#MyAppURL}/releases
DefaultDirName={localappdata}\Programs\EndfieldHUD
DefaultGroupName=ENDFIELD HUD
DisableProgramGroupPage=yes
DisableDirPage=yes
UsePreviousAppDir=no
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist-public
OutputBaseFilename=EndfieldHUD-Setup-{#MyAppVersion}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
SetupLogging=yes
CloseApplications=yes
RestartApplications=no
UninstallDisplayName={#MyAppName}
UninstallDisplayIcon={app}\{#MyAppExe}
VersionInfoVersion=1.2.7.0
VersionInfoDescription=ENDFIELD HUD Setup
SetupIconFile=..\assets\endfield.ico

[Languages]
Name: "chinesesimp"; MessagesFile: "ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务："; Flags: checkedonce

[Files]
Source: "..\dist-public\EndfieldHUD\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "data\*,data\**"

[Dirs]
Name: "{app}\data"

[Icons]
Name: "{autoprograms}\ENDFIELD HUD"; Filename: "{app}\{#MyAppExe}"; WorkingDir: "{app}"
Name: "{autodesktop}\ENDFIELD HUD"; Filename: "{app}\{#MyAppExe}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\tools\install_sensor_task.ps1"""; StatusMsg: "正在安装硬件传感器服务，请稍候..."; Flags: runhidden waituntilterminated
Filename: "{app}\{#MyAppExe}"; Description: "启动 ENDFIELD HUD"; Flags: postinstall nowait skipifsilent runasoriginaluser

[UninstallRun]
Filename: "{sys}\WindowsPowerShell\v1.0\powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -Command ""Unregister-ScheduledTask -TaskName 'EndfieldHUD-Sensor' -Confirm:$false -ErrorAction SilentlyContinue; Get-Process sensorbridge -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue"""; Flags: runhidden waituntilterminated; RunOnceId: "RemoveSensorBridge"

[Code]
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  ResultCode: Integer;
begin
  // Close a running HUD so files can be replaced. Data is preserved.
  Exec('cmd.exe', '/c taskkill /IM EndfieldHUD.exe /F >nul 2>&1', '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
  Result := '';
end;
