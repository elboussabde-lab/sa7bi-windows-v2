[Setup]
AppName=sa7bi
AppVersion=2.0.0
DefaultDirName={autopf}\sa7bi
DefaultGroupName=sa7bi
OutputDir=release
OutputBaseFilename=sa7bi-Setup
Compression=lzma
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64
UninstallDisplayIcon={app}\sa7bi.exe

[Files]
Source: "release\sa7bi.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\sa7bi"; Filename: "{app}\sa7bi.exe"
Name: "{autodesktop}\sa7bi"; Filename: "{app}\sa7bi.exe"

[Run]
Filename: "{app}\sa7bi.exe"; Description: "تشغيل sa7bi"; Flags: nowait postinstall skipifsilent
