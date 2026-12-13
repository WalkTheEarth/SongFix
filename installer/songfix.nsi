; SongFix installer. Build it with tools/build_installer.sh, which runs makensis from this folder.
;
; A per-user install: no admin rights, no UAC prompt.

Unicode true

!define APPNAME "SongFix"
!define COMPANY "WalkTheEarth"
!define VERSION "0.1.0"
!define APPEXE "SongFix.exe"
!define REGUNINST "Software\Microsoft\Windows\CurrentVersion\Uninstall\SongFix"

Name "${APPNAME} ${VERSION}"
BrandingText "${APPNAME} ${VERSION}"
OutFile "..\dist\SongFix-Setup-${VERSION}.exe"
InstallDir "$LOCALAPPDATA\Programs\SongFix"
InstallDirRegKey HKCU "Software\SongFix" "InstallDir"
RequestExecutionLevel user
SetCompressor /SOLID lzma

!include "MUI2.nsh"

!define MUI_ICON "songfix.ico"
!define MUI_UNICON "songfix.ico"
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\${APPEXE}"
!define MUI_FINISHPAGE_RUN_TEXT "Start SongFix now"

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Function .onInit
  SetShellVarContext current
FunctionEnd

Function un.onInit
  SetShellVarContext current
FunctionEnd

VIProductVersion "0.1.0.0"
VIAddVersionKey "ProductName" "${APPNAME}"
VIAddVersionKey "CompanyName" "${COMPANY}"
VIAddVersionKey "FileDescription" "${APPNAME} ${VERSION} installer"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "ProductVersion" "${VERSION}"

; ---------------------------------------------------------------- menu entries
!macro AddMenu EXT
  WriteRegStr HKCU "Software\Classes\SystemFileAssociations\${EXT}\shell\SongFix" "" "Fix with SongFix"
  WriteRegStr HKCU "Software\Classes\SystemFileAssociations\${EXT}\shell\SongFix" "MUIVerb" "Fix with SongFix"
  WriteRegStr HKCU "Software\Classes\SystemFileAssociations\${EXT}\shell\SongFix" "Icon" "$INSTDIR\${APPEXE},0"
  WriteRegStr HKCU "Software\Classes\SystemFileAssociations\${EXT}\shell\SongFix\command" "" '"$INSTDIR\${APPEXE}" "%1"'
!macroend

!macro RemoveMenu EXT
  DeleteRegKey HKCU "Software\Classes\SystemFileAssociations\${EXT}\shell\SongFix"
!macroend

; ---------------------------------------------------------------- sections
Section "SongFix (required)" SecMain
  SectionIn RO

  ; Close a running copy so the files can be replaced.
  nsExec::Exec 'taskkill /IM "${APPEXE}" /F'
  Sleep 300

  SetOutPath "$INSTDIR"
  File /r "..\dist\SongFix\*.*"
  File "songfix.ico"

  WriteUninstaller "$INSTDIR\uninstall.exe"

  CreateDirectory "$SMPROGRAMS\SongFix"
  CreateShortcut "$SMPROGRAMS\SongFix\SongFix.lnk" "$INSTDIR\${APPEXE}" "" "$INSTDIR\${APPEXE}" 0
  CreateShortcut "$SMPROGRAMS\SongFix\Uninstall SongFix.lnk" "$INSTDIR\uninstall.exe"

  WriteRegStr HKCU "Software\SongFix" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "${REGUNINST}" "DisplayName" "${APPNAME}"
  WriteRegStr HKCU "${REGUNINST}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${REGUNINST}" "Publisher" "${COMPANY}"
  WriteRegStr HKCU "${REGUNINST}" "DisplayIcon" "$INSTDIR\${APPEXE}"
  WriteRegStr HKCU "${REGUNINST}" "UninstallString" '"$INSTDIR\uninstall.exe"'
  WriteRegStr HKCU "${REGUNINST}" "InstallLocation" "$INSTDIR"
  WriteRegDWORD HKCU "${REGUNINST}" "NoModify" 1
  WriteRegDWORD HKCU "${REGUNINST}" "NoRepair" 1
SectionEnd

Section "Right-click menu: Fix with SongFix" SecMenu
  !insertmacro AddMenu ".mp3"
  !insertmacro AddMenu ".m4a"
  !insertmacro AddMenu ".m4b"
  !insertmacro AddMenu ".aac"
  !insertmacro AddMenu ".flac"
  !insertmacro AddMenu ".alac"
  !insertmacro AddMenu ".ogg"
  !insertmacro AddMenu ".opus"
  !insertmacro AddMenu ".wav"
  !insertmacro AddMenu ".aiff"
  !insertmacro AddMenu ".aif"
  !insertmacro AddMenu ".wma"
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SecMain} "The app, its icon and the built-in ffmpeg it needs to read tempo and key."
  !insertmacro MUI_DESCRIPTION_TEXT ${SecMenu} "Adds SongFix to the Explorer right-click menu of audio files. Settings and the rename log stay in %APPDATA%\SongFix."
!insertmacro MUI_FUNCTION_DESCRIPTION_END

; ---------------------------------------------------------------- uninstall
Section "Uninstall"
  nsExec::Exec 'taskkill /IM "${APPEXE}" /F'
  Sleep 300

  !insertmacro RemoveMenu ".mp3"
  !insertmacro RemoveMenu ".m4a"
  !insertmacro RemoveMenu ".m4b"
  !insertmacro RemoveMenu ".aac"
  !insertmacro RemoveMenu ".flac"
  !insertmacro RemoveMenu ".alac"
  !insertmacro RemoveMenu ".ogg"
  !insertmacro RemoveMenu ".opus"
  !insertmacro RemoveMenu ".wav"
  !insertmacro RemoveMenu ".aiff"
  !insertmacro RemoveMenu ".aif"
  !insertmacro RemoveMenu ".wma"

  Delete "$SMPROGRAMS\SongFix\SongFix.lnk"
  Delete "$SMPROGRAMS\SongFix\Uninstall SongFix.lnk"
  RMDir "$SMPROGRAMS\SongFix"

  DeleteRegKey HKCU "${REGUNINST}"
  DeleteRegKey HKCU "Software\SongFix"

  RMDir /r "$INSTDIR"

  ; Settings and the rename log are kept on purpose: %APPDATA%\SongFix
SectionEnd
