#define MyAppName "ParaDeMula Downloader"
#define MyAppVersion "2.0.0"
#define MyAppPublisher "Robert H Silva Lab"
#define MyAppURL "https://github.com/roberth-silva-lab/parademula-downloader"
#define MyAppExeName "ParaDeMula Downloader.exe"
#define MyBuildDir "..\dist\ParaDeMula Downloader"
#define MyIconFile "..\docs\images\logo\logo.ico"

[Setup]
AppId={{D93CB2E7-6DA7-4E4C-A2A5-8E6C6C1D77A1}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
LicenseFile=
PrivilegesRequired=lowest
OutputDir=..\release
OutputBaseFilename=ParaDeMulaDownloader-Setup-{#MyAppVersion}
SetupIconFile={#MyIconFile}
Compression=lzma
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\{#MyAppExeName}
CloseApplications=yes
RestartApplications=no
UsedUserAreasWarning=no

[Languages]
Name: "brazilianportuguese"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "Criar atalho na area de trabalho"; GroupDescription: "Atalhos adicionais:"; Flags: unchecked

[Files]
Source: "{#MyBuildDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Dirs]
Name: "{app}\downloads"; Permissions: users-modify
Name: "{app}\downloads\audios"; Permissions: users-modify
Name: "{app}\downloads\videos"; Permissions: users-modify
Name: "{app}\downloads\convertidos_mp3"; Permissions: users-modify

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Abrir {#MyAppName}"; Flags: nowait postinstall skipifsilent
