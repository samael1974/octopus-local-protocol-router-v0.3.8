; Inno Setup script per Octopus Local Protocol Router
; Scarica Inno Setup da: https://jrsoftware.org/isinfo.php
;
; USO:
;   1. Esegui prima: pyinstaller pyinstaller.spec --noconfirm
;   2. Apri questo file in Inno Setup Compiler e clicca Build
;   3. Il risultato è: installer_output/OctopusRouter_Setup.exe
;
; NOTA: modifica le variabili nella sezione [Setup] con i tuoi dati.

#define MyAppName "Octopus Local Protocol Router"
#define MyAppVersion "0.3.0"
#define MyAppPublisher "ULSS 9 Scaligera"
#define MyAppURL "https://github.com/samael1974/octopus-local-protocol-router"
#define MyAppExeName "OctopusRouter.exe"
#define MySourceDir "dist\OctopusRouter"

[Setup]
AppId={{F3A4B2C1-D5E6-7890-ABCD-EF1234567890}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisherURL={#MyAppURL}
AppSupportURL={#MyAppURL}
AppUpdatesURL={#MyAppURL}
DefaultDirName={autopf}\OctopusRouter
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
LicenseFile=LICENSE
OutputDir=installer_output
OutputBaseFilename=OctopusRouter_Setup
; Icona del setup .exe (crea un .ico e indicalo qui):
; SetupIconFile=docs\icon.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
; Richiede Windows 10+
MinVersion=10.0
PrivilegesRequiredOverridesAllowed=dialog

[Languages]
Name: "italian"; MessagesFile: "compiler:Languages\Italian.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
; Tutti i file del build PyInstaller
Source: "{#MySourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\{cm:UninstallProgram,{#MyAppName}}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "{cm:LaunchProgram,{#StringChange(MyAppName, '&', '&&')}}"; Flags: nowait postinstall skipifsilent

[UninstallDelete]
; Elimina anche il database e i log alla disinstallazione (opzionale — commentare se si vuole mantenere i dati)
; Type: filesandordirs; Name: "{app}\data"
; Type: filesandordirs; Name: "{app}\logs"

[Messages]
; Personalizzazione messaggi in italiano
WelcomeLabel1=Benvenuto nel programma di installazione di Octopus Local Protocol Router
WelcomeLabel2=Questo programma installerà {#MyAppName} versione {#MyAppVersion} sul computer.%n%nSi consiglia di chiudere tutte le applicazioni prima di continuare.
