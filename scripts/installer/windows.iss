; Per-user Windows installer for AI Profile Hub, compiled by scripts/package_installers.py with ISCC.
; It installs to %LOCALAPPDATA%\Programs without administrator rights, adds Start menu and desktop
; shortcuts, and registers an uninstaller. Profile data (%LOCALAPPDATA%\AIProfileHub) is never touched.

#ifndef AppVersion
  #error Pass /DAppVersion, /DSourceExe, /DIconFile, /DLicenseFile, /DNoticesFile, /DOutputDir and /DOutputBaseName.
#endif

[Setup]
AppId={{6F1D2C1E-6B1A-4F0E-9C7B-3A2E8D4B5C61}
AppName=AI Profile Hub
AppVersion={#AppVersion}
AppVerName=AI Profile Hub {#AppVersion}
AppPublisher=AI Profile Hub
AppPublisherURL=https://github.com/dennidalpos/ai-profile-hub
AppSupportURL=https://github.com/dennidalpos/ai-profile-hub/issues
DefaultDirName={autopf}\AI Profile Hub
DefaultGroupName=AI Profile Hub
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
OutputDir={#OutputDir}
OutputBaseFilename={#OutputBaseName}
SetupIconFile={#IconFile}
UninstallDisplayIcon={app}\ai-profile-hub.exe
UninstallDisplayName=AI Profile Hub
LicenseFile={#LicenseFile}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "italian"; MessagesFile: "compiler:Languages\Italian.isl"

[Tasks]
; Checked by default: the desktop shortcut is part of the standard installation.
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#SourceExe}"; DestDir: "{app}"; DestName: "ai-profile-hub.exe"; Flags: ignoreversion
Source: "{#LicenseFile}"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
Source: "{#NoticesFile}"; DestDir: "{app}"; DestName: "THIRD_PARTY_NOTICES.md"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\AI Profile Hub"; Filename: "{app}\ai-profile-hub.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\AI Profile Hub"; Filename: "{app}\ai-profile-hub.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
; Started through Explorer: a direct child of Setup inherits its RedirectionGuard, passes it on to the clients
; it opens, and Codex then cannot follow the "latest" junction of its browser plugin.
Filename: "{win}\explorer.exe"; Parameters: """{app}\ai-profile-hub.exe"""; Description: "{cm:LaunchProgram,AI Profile Hub}"; Flags: nowait postinstall skipifsilent

[Code]
// Hub can register itself for claude:// and codex:// links. Remove a registration only while it still
// starts this installation, so a portable copy registered later keeps its own handler.
procedure RemoveLinkHandler(ProgId, Flag: String);
var
  Command: String;
  ResultCode: Integer;
begin
  if RegQueryStringValue(HKCU, 'Software\Classes\' + ProgId + '\shell\open\command', '', Command) and
     (Pos(Lowercase(ExpandConstant('{app}\ai-profile-hub.exe')), Lowercase(Command)) > 0) then
    Exec(ExpandConstant('{app}\ai-profile-hub.exe'), Flag, '', SW_HIDE, ewWaitUntilTerminated, ResultCode);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usUninstall then
  begin
    RemoveLinkHandler('AIProfileHub.ClaudeLink', '--unregister-claude-links');
    RemoveLinkHandler('AIProfileHub.CodexLink', '--unregister-codex-links');
  end;
end;
