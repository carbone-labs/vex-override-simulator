; Synapse kurulum dosyası (Inno Setup 6). Derleme: ISCC /DDIST=<PyInstaller çıktısı> /O<hedef klasör> synapse.iss
; Yönetici izni istemez. Projeler Belgeler\Synapse klasöründedir; kaldırma oraya dokunmaz.
#define Surum "1.0.0"

[Setup]
AppId={{7D0B2C5E-5B1F-4F0B-9B63-2A6A3E0C51D7}
AppName=Synapse
AppVersion={#Surum}
AppVerName=Synapse {#Surum}
AppComments=VEX V5 otonom simülatörü. VEX Robotics ile bağlantısı yoktur.
DefaultDirName={localappdata}\Programs\Synapse
DisableProgramGroupPage=yes
DisableDirPage=auto
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputBaseFilename=Synapse-Kurulum
SetupIconFile=simge.ico
UninstallDisplayIcon={app}\Synapse.exe
Compression=lzma2/normal
SolidCompression=yes
WizardStyle=modern
ChangesAssociations=yes
CloseApplications=yes
VersionInfoVersion={#Surum}

[Languages]
Name: "tr"; MessagesFile: "compiler:Languages\Turkish.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
tr.dosya=Synapse paylaşım dosyası
en.dosya=Synapse shared file

[Tasks]
Name: "masaustu"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "{#DIST}\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Synapse"; Filename: "{app}\Synapse.exe"
Name: "{autodesktop}\Synapse"; Filename: "{app}\Synapse.exe"; Tasks: masaustu

[Registry]
Root: HKA; Subkey: "Software\Classes\.synapse"; ValueType: string; ValueData: "Synapse.Paylasim"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\Synapse.Paylasim"; ValueType: string; ValueData: "{cm:dosya}"; Flags: uninsdeletekey
Root: HKA; Subkey: "Software\Classes\Synapse.Paylasim\DefaultIcon"; ValueType: string; ValueData: "{app}\Synapse.exe,0"
Root: HKA; Subkey: "Software\Classes\Synapse.Paylasim\shell\open\command"; ValueType: string; ValueData: """{app}\Synapse.exe"" ""%1"""

[Run]
Filename: "{app}\Synapse.exe"; Description: "{cm:LaunchProgram,Synapse}"; Flags: nowait postinstall skipifsilent
