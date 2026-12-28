[Setup]
AppId=BasketbolRejiOdasiCommunity
AppName=Basketbol Reji Odası
AppVersion={#BuildVersion}
AppPublisher=Mustafa Can Uyanık
AppPublisherURL=https://github.com/mustafacanuyanik/Basketbol-Reji-Odasi
DefaultDirName={localappdata}\Programs\BasketbolRejiOdasi
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
DisableProgramGroupPage=yes
WizardStyle=modern
SetupIconFile=payload\basketbol.ico
UninstallDisplayIcon={app}\basketbol.ico
OutputDir=dist
OutputBaseFilename=Setup
Compression=lzma2/fast
SolidCompression=yes
LZMANumBlockThreads=4
VersionInfoVersion={#BuildVersion}.0
VersionInfoDescription=Basketbol Reji Odası
[Languages]
Name: "tr"; MessagesFile: "compiler:Languages\Turkish.isl"
[Tasks]
Name: desktopicon; Description: "Masaüstü kısayolu oluştur"
[Files]
Source: "payload\runtime\*"; DestDir: "{app}\runtime"; Excludes: "\Lib\site-packages\bin\*,__pycache__\*,*.pyc"; Flags: ignoreversion recursesubdirs
Source: "payload\*.py"; DestDir: "{app}"; Flags: ignoreversion
Source: "payload\Basketbol.pyw"; DestDir: "{app}"; Flags: ignoreversion
Source: "payload\basketbol.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "payload\*.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "payload\ffmpeg.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "payload\ffprobe.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "payload\Gizli-Test.mp4"; DestDir: "{app}"; Flags: ignoreversion
Source: "payload\outputs\yolo11s.pt"; DestDir: "{app}\outputs"; Flags: ignoreversion
[Icons]
Name: "{userprograms}\Basketbol Reji Odası"; Filename: "{app}\runtime\pythonw.exe"; Parameters: "-B ""{app}\Basketbol.pyw"""; WorkingDir: "{app}"; IconFilename: "{app}\basketbol.ico"; AppUserModelID: "Basketbol.RejiOdasi.Desktop"
Name: "{userdesktop}\Basketbol Reji Odası (GitHub)"; Filename: "{app}\runtime\pythonw.exe"; Parameters: "-B ""{app}\Basketbol.pyw"""; WorkingDir: "{app}"; IconFilename: "{app}\basketbol.ico"; Tasks: desktopicon; AppUserModelID: "Basketbol.RejiOdasi.Desktop"
[Run]
Filename: "{app}\runtime\pythonw.exe"; Parameters: "-B ""{app}\Basketbol.pyw"""; WorkingDir: "{app}"; Description: "Basketbol Reji Odası uygulamasını aç"; Flags: postinstall nowait skipifsilent
