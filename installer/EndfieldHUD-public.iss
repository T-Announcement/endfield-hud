#ifndef MyAppVersion
#define MyAppVersion "2.0.0"
#endif
#define MyAppURL "https://github.com/T-Announcement/endfield-hud"
[Setup]
AppId={{E7C6D2A0-5F8B-4F7E-9D3A-4B7C1A2D8E61}
AppName=ENDFIELD HUD
AppVersion={#MyAppVersion}
AppPublisher=T-Announcement
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}/issues
AppUpdatesURL={#MyAppURL}/releases/latest
DefaultDirName={localappdata}\Programs\EndfieldHUD
DefaultGroupName=ENDFIELD HUD
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
MinVersion=10.0
ArchitecturesAllowed=x64os
ArchitecturesInstallIn64BitMode=x64os
OutputDir=..\dist
OutputBaseFilename=EndfieldHUD-Setup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
AppMutex=Local\EndfieldHUD.v2
CloseApplications=no
RestartApplications=no
UninstallDisplayName=ENDFIELD HUD {#MyAppVersion}
UninstallDisplayIcon={app}\EndfieldHUD.exe
VersionInfoVersion={#MyAppVersion}.0
VersionInfoDescription=ENDFIELD HUD Setup
SetupIconFile=..\assets\endfield.ico

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "chinesesimp"; MessagesFile: "ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: checkedonce

[Files]
Source: "..\dist\EndfieldHUD\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs; Excludes: "data\*"

[Icons]
Name: "{autoprograms}\ENDFIELD HUD"; Filename: "{app}\EndfieldHUD.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\ENDFIELD HUD"; Filename: "{app}\EndfieldHUD.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\EndfieldHUD.exe"; Description: "{cm:LaunchProgram,ENDFIELD HUD}"; Flags: postinstall nowait skipifsilent
