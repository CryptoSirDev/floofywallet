[Setup]
AppId=CryptoSirDev.FloofyWallet
AppName=FloofyWallet
AppVersion=1.0.0
AppPublisher=CryptoSirDev
AppPublisherURL=https://github.com/CryptoSirDev/floofywallet
DefaultDirName={localappdata}\Programs\FloofyWallet
DisableDirPage=yes
UsePreviousAppDir=no
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
DefaultGroupName=FloofyWallet
OutputDir=release
OutputBaseFilename=FloofyWallet-1.0.0-Setup
SetupIconFile=floofywallet\assets\Floofy_Icon.ico
UninstallDisplayIcon={app}\FloofyWallet.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
LicenseFile=LICENSE
InfoBeforeFile=INSTALLER-NOTICE.txt
CloseApplications=yes
RestartApplications=no

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "dist\FloofyWallet\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\FloofyWallet"; Filename: "{app}\FloofyWallet.exe"; WorkingDir: "{app}"
Name: "{userdesktop}\FloofyWallet"; Filename: "{app}\FloofyWallet.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\FloofyWallet.exe"; Description: "Launch FloofyWallet"; Flags: nowait postinstall skipifsilent unchecked
