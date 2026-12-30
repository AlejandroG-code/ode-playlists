; Inno Setup script for Ode — builds a standalone Windows installer (OdeSetup.exe)
; Requires dist\Ode.exe (built by build_windows_exe.bat or build_windows_installer.bat)

#define MyAppName "Ode"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Ode"
#define MyAppExeName "Ode.exe"

[Setup]
AppId={{8F9B3C2A-6D4E-4A91-B2C5-0DE100000001}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=OdeSetup
SetupIconFile=..\assets\ode.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
Compression=lzma2/ultra64
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "..\dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\assets\ode.ico"; DestDir: "{app}\assets"; Flags: ignoreversion
Source: "..\assets\ode.png"; DestDir: "{app}\assets"; Flags: ignoreversion

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\assets\ode.ico"
Name: "{group}\{#MyAppName} (Isla Flotante)"; Filename: "{app}\{#MyAppExeName}"; Parameters: "--island"; IconFilename: "{app}\assets\ode.ico"
Name: "{group}\Desinstalar {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\assets\ode.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Abrir {#MyAppName} ahora"; Flags: nowait postinstall skipifsilent
