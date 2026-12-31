; The Windows installer: one file, for one person, with no administrator prompt. Made by package\build-windows.ps1.
; Needs Inno Setup 6.5.2 or newer: older versions can't make a single file over 2 GB. The limit is now about 4 GB.
#if Ver < EncodeVer(6,5,2)
  #error Inno Setup 6.5.2 or newer is needed
#endif
#ifndef AppVersion
  #error Build this with package\build-windows.ps1
#endif
#define App "Family School Hub"
#define Model "Qwen3.5-4B-Q4_K_M.gguf"

[Setup]
AppId={{6E0B4B5C-6E0C-4C0B-9C2E-5B1B6A6D7F10}
AppName={#App}
AppVersion={#AppVersion}
AppPublisher=Jordan Rash
DefaultDirName={localappdata}\Programs\{#App}
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
DisableDirPage=yes
DisableProgramGroupPage=yes
DisableReadyPage=yes
CloseApplications=force
RestartApplications=no
SourceDir=..
OutputDir=release
OutputBaseFilename={#App} Setup
SetupIconFile=package\icon.ico
UninstallDisplayIcon={app}\{#App}.exe
WizardStyle=modern
SolidCompression=no
; SIGNING: add SignTool= here once there is a certificate.

[Files]
Source: "build\dist\{#App}\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "vendor\{#Model}"; DestDir: "{app}\_internal\vendor"; Flags: nocompression ignoreversion

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\{#App}"; Filename: "{app}\{#App}.exe"
Name: "{autodesktop}\{#App}"; Filename: "{app}\{#App}.exe"

[Run]
Filename: "{app}\{#App}.exe"; Description: "Open {#App}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\{#App}.exe"; Parameters: "--stop"; Flags: runhidden; RunOnceId: "Stop"

[UninstallDelete]
Type: files; Name: "{userstartup}\{#App}.vbs"

[Messages]
ConfirmUninstall=Remove %1 from this computer?%n%nThis keeps your settings and passwords. To delete those too, choose No, open the app, and use Settings, then "Remove this app and its data".

[Code]
function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  { An older copy may be running in the background. }
  if FileExists(ExpandConstant('{app}\{#App}.exe')) then
    Exec(ExpandConstant('{app}\{#App}.exe'), '--stop', '', SW_HIDE, ewWaitUntilTerminated, Code);
  Result := '';
end;
