[Setup]
AppId=AutoStudioEditPreview.Sandbox
AppName=Auto Studio Edit Preview
AppVersion=2.5.66
DefaultDirName={localappdata}\Programs\AutoStudioEditPreview
DefaultGroupName=Auto Studio Edit Preview
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
OutputDir=dist
OutputBaseFilename=AutoStudio-Edit-2.5.66-Setup-x64
SetupIconFile=autostudio.ico
UninstallDisplayIcon={app}\AutoStudio.exe
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern

[Files]
Source: "dist\AutoStudio\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\Auto Studio Edit Preview"; Filename: "{app}\AutoStudio.exe"
