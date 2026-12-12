[Setup]
AppId=VideoTranslator
AppName=Video Translator
AppVersion=0.1.0-beta
AppPublisher=opnopmetropolis
DefaultDirName={localappdata}\Programs\VideoTranslator
DefaultGroupName=Video Translator
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist-installer
OutputBaseFilename=VideoTranslator-Setup-x64
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\VideoTranslator.exe
LicenseFile=..\LICENSE

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked
Name: "nvidia"; Description: "Enable NVIDIA GPU acceleration (downloads missing libraries)"; Flags: unchecked

[Files]
Source: "..\dist\VideoTranslator\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Video Translator"; Filename: "{app}\VideoTranslator.exe"
Name: "{userdesktop}\Video Translator"; Filename: "{app}\VideoTranslator.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\VideoTranslator.exe"; Description: "Launch Video Translator"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
Type: filesandordirs; Name: "{app}\gpu"

[Code]
procedure CurStepChanged(CurStep: TSetupStep);
var
  ResultCode: Integer;
begin
  if (CurStep = ssPostInstall) and WizardIsTaskSelected('nvidia') then
  begin
    if not Exec(
      ExpandConstant('{app}\translate.exe'),
      '--install-gpu',
      ExpandConstant('{app}'),
      SW_SHOWNORMAL,
      ewWaitUntilTerminated,
      ResultCode
    ) then
      SuppressibleMsgBox('GPU setup could not start. CPU processing remains available.', mbError, MB_OK, IDOK)
    else if ResultCode <> 0 then
      SuppressibleMsgBox('GPU setup did not complete successfully. CPU processing remains available.', mbInformation, MB_OK, IDOK);
  end;
end;
