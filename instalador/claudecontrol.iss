; Instalador do Claude Control. O workflow compila com: iscc /DVersao=1.0.2 instalador\claudecontrol.iss
; Dá para escolher: instalar normal (menu Iniciar, atalho e desinstalador) ou portátil (só copia para uma pasta,
; com as configurações junto). Sem pedir administrador: o atualizador do app consegue trocar o exe sozinho.
; Pela linha de comando: /PORTATIL=1 escolhe o portátil (útil com /VERYSILENT /DIR=...).

#ifndef Versao
  #define Versao "0.0.0"
#endif

[Setup]
AppId={{6F1E2B7A-4C3D-4E8F-9A1B-C0DE5C1A0D01}
AppName=Claude Control
AppVersion={#Versao}
AppPublisher=martimpcctrl
AppPublisherURL=https://github.com/martimpcctrl/ClaudeControl
DefaultDirName={autopf}\ClaudeControl
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=ClaudeControl-Instalador
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\ClaudeControl.exe
; Página de aceitar os termos (inclui o aviso de que não é oficial) e, no fim, a política de privacidade.
LicenseFile=..\claudecontrol\legal\termos-de-uso.txt
InfoAfterFile=..\claudecontrol\legal\privacidade.txt
Uninstallable=not EhPortatil
CreateUninstallRegKey=not EhPortatil

[Languages]
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "atalho"; Description: "Criar atalho na área de trabalho"; Flags: unchecked

[Files]
Source: "..\dist\ClaudeControl.exe"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{userprograms}\Claude Control"; Filename: "{app}\ClaudeControl.exe"; Check: not EhPortatil
Name: "{userdesktop}\Claude Control"; Filename: "{app}\ClaudeControl.exe"; Tasks: atalho; Check: not EhPortatil

[Run]
Filename: "{app}\ClaudeControl.exe"; Description: "Abrir o Claude Control agora"; Flags: nowait postinstall skipifsilent

[Code]
var
  PaginaModo: TInputOptionWizardPage;

function EhPortatil: Boolean;
begin
  Result := (PaginaModo <> nil) and PaginaModo.Values[1];
end;

procedure InitializeWizard;
begin
  PaginaModo := CreateInputOptionPage(wpWelcome,
    'Tipo de instalação', 'Como você quer usar o Claude Control?',
    'Escolha uma opção e aperte Avançar.', True, False);
  PaginaModo.Add('Instalar normal: atalho no menu Iniciar e desinstalador');
  PaginaModo.Add('Portátil: só copia para uma pasta (pode ser um pendrive), com as configurações junto');
  PaginaModo.Values[0] := True;
  if ExpandConstant('{param:PORTATIL|0}') = '1' then
    PaginaModo.Values[1] := True;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
begin
  Result := True;
  { Com /DIR= na linha de comando, vale a pasta que foi pedida. }
  if (CurPageID = PaginaModo.ID) and (ExpandConstant('{param:DIR|}') = '') then
  begin
    if EhPortatil then
      WizardForm.DirEdit.Text := ExpandConstant('{userdesktop}\ClaudeControl')
    else
      WizardForm.DirEdit.Text := ExpandConstant('{autopf}\ClaudeControl');
  end;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  Result := (PageID = wpSelectTasks) and EhPortatil;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if (CurStep = ssPostInstall) and EhPortatil then
    SaveStringToFile(ExpandConstant('{app}\portatil.txt'),
      'Este arquivo deixa o Claude Control no modo portátil: as configurações ficam na pasta dados.', False);
end;
