#define RepoRoot AddBackslash(SourcePath) + "..\.."
#define StageDir RepoRoot + "\build\windows\stage"

[Setup]
AppId={{90B4CA22-97B6-4E4B-B76B-9CE7E54AE38A}
AppName=AI Agent
AppVersion=1.0.1
AppPublisher=AI Agent
DefaultDirName={localappdata}\Programs\AI Agent
DefaultGroupName=AI Agent
UninstallDisplayName=AI Agent
UninstallDisplayIcon={app}\config\jarvis.ico
OutputDir={#RepoRoot}\dist
OutputBaseFilename=AIAgentSetup
SetupIconFile={#RepoRoot}\config\jarvis.ico
PrivilegesRequired=lowest
ArchitecturesAllowed=x64
ArchitecturesInstallIn64BitMode=x64
MinVersion=10.0
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern
Uninstallable=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; GroupDescription: "Additional shortcuts:"; Flags: unchecked

[Files]
Source: "{#StageDir}\*"; DestDir: "{app}"; Excludes: "__pycache__\*,*.pyc,*.pyo,*.log,*.db"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\AI Agent"; Filename: "{app}\runtime\pythonw.exe"; Parameters: """{app}\launch_jarvis.py"""; WorkingDir: "{app}"; IconFilename: "{app}\config\jarvis.ico"
Name: "{autodesktop}\AI Agent"; Filename: "{app}\runtime\pythonw.exe"; Parameters: """{app}\launch_jarvis.py"""; WorkingDir: "{app}"; IconFilename: "{app}\config\jarvis.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\runtime\pythonw.exe"; Parameters: """{app}\launch_jarvis.py"""; WorkingDir: "{app}"; Description: "Launch AI Agent"; Flags: postinstall nowait skipifsilent
