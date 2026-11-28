[Setup]
AppName=LA PAUTA BOOSTER
AppVersion=1.0
DefaultDirName={autopf}\LA PAUTA BOOSTER
DefaultGroupName=LA PAUTA BOOSTER
OutputDir=installer
OutputBaseFilename=Instalar_LA_PAUTA_BOOSTER
Compression=lzma
SolidCompression=yes
PrivilegesRequired=admin

[Tasks]
Name: "desktopicon"; Description: "Crear icono en el escritorio"

[Files]
Source: "dist\LA_PAUTA_BOOSTER.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{commondesktop}\LA PAUTA BOOSTER"; Filename: "{app}\LA_PAUTA_BOOSTER.exe"; Tasks: desktopicon
Name: "{group}\LA PAUTA BOOSTER"; Filename: "{app}\LA_PAUTA_BOOSTER.exe"

[Run]
Filename: "{app}\LA_PAUTA_BOOSTER.exe"; Description: "Abrir LA PAUTA BOOSTER"; Flags: nowait postinstall skipifsilent
