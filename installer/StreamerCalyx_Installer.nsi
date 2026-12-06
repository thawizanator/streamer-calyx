; Streamer Calyx NSIS Modern Installer Script
; Target: StreamerCalyx_Setup.exe
; Architecture: Per-User ($LOCALAPPDATA\Programs\StreamerCalyx), No-UAC

Unicode True
SetCompressor zlib

!define PRODUCT_NAME "Streamer Calyx"
!define PRODUCT_VERSION "4.0.0-beta.2"
!define PRODUCT_FILE_VERSION "4.0.0.2"
!define PRODUCT_PUBLISHER "ThaWizanator"
!define PRODUCT_WEB_SITE "https://github.com/thawizanator/streamer-calyx"
!define PRODUCT_DIR_REGKEY "Software\Microsoft\Windows\CurrentVersion\App Paths\StreamerCalyx.exe"
!define PRODUCT_UNINST_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\Streamer Calyx"
!define PRODUCT_UNINST_ROOT_KEY "HKCU"
!define PRODUCT_EXE "StreamerCalyx.exe"
!define LEGACY_EXE "HotKeyOverlayAlert.exe"
!ifndef OUT_FILE
    !define OUT_FILE "..\dist\StreamerCalyx_Setup.exe"
!endif

; Request user-level execution (per-user installation, no admin elevation required)
RequestExecutionLevel user

; Modern UI 2
!include "MUI2.nsh"
!include "FileFunc.nsh"
!include "LogicLib.nsh"
!include "StrFunc.nsh"
${StrStr}
${UnStrStr}

; Interface Settings
!define MUI_ABORTWARNING
!define MUI_ICON "..\icon.ico"
!define MUI_UNICON "..\icon.ico"

; Welcome page
!insertmacro MUI_PAGE_WELCOME

; Directory page
!insertmacro MUI_PAGE_DIRECTORY

; Instfiles page (verify app is closed before overwriting files)
!define MUI_PAGE_CUSTOMFUNCTION_PRE PreInstFilesCheck
!insertmacro MUI_PAGE_INSTFILES

; Finish page
!define MUI_FINISHPAGE_RUN "$INSTDIR\${PRODUCT_EXE}"
!define MUI_FINISHPAGE_RUN_TEXT "Launch Streamer Calyx now"
!insertmacro MUI_PAGE_FINISH

; Uninstaller pages
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

; Language
!insertmacro MUI_LANGUAGE "English"

Name "${PRODUCT_NAME} ${PRODUCT_VERSION}"
OutFile "${OUT_FILE}"
InstallDir "$LOCALAPPDATA\Programs\StreamerCalyx"
InstallDirRegKey HKCU "${PRODUCT_DIR_REGKEY}" ""
ShowInstDetails show
ShowUnInstDetails show

; PE VersionInfo metadata for StreamerCalyx_Setup.exe & uninstall.exe (reduces AV heuristic false positives)
VIProductVersion "${PRODUCT_FILE_VERSION}"
VIFileVersion "${PRODUCT_FILE_VERSION}"
VIAddVersionKey /LANG=${LANG_ENGLISH} "ProductName" "${PRODUCT_NAME}"
VIAddVersionKey /LANG=${LANG_ENGLISH} "CompanyName" "${PRODUCT_PUBLISHER}"
VIAddVersionKey /LANG=${LANG_ENGLISH} "LegalCopyright" "Copyright (c) 2026 ${PRODUCT_PUBLISHER}. All rights reserved."
VIAddVersionKey /LANG=${LANG_ENGLISH} "FileDescription" "${PRODUCT_NAME} Installer"
VIAddVersionKey /LANG=${LANG_ENGLISH} "FileVersion" "${PRODUCT_FILE_VERSION}"
VIAddVersionKey /LANG=${LANG_ENGLISH} "ProductVersion" "${PRODUCT_VERSION}"
VIAddVersionKey /LANG=${LANG_ENGLISH} "OriginalFilename" "StreamerCalyx_Setup.exe"

; Sign generated uninstall.exe before embedding when UNINST_SIGN_CMD is supplied by build_release.py
!ifdef UNINST_SIGN_CMD
!uninstfinalize '${UNINST_SIGN_CMD}'
!endif

!macro DEFINE_RUNNING_APP_CHECK UN_PREFIX STRSTR_CMD
Function ${UN_PREFIX}CheckAndCloseRunningApp
    recheck_running:
    StrCpy $R0 ""

    nsExec::ExecToStack '"$SYSDIR\tasklist.exe" /FI "IMAGENAME eq ${PRODUCT_EXE}" /NH'
    Pop $0
    Pop $1
    ${If} $0 == 0
        ${${STRSTR_CMD}} $2 $1 "${PRODUCT_EXE}"
        ${If} $2 != ""
            StrCpy $R0 "${PRODUCT_EXE}"
        ${EndIf}
    ${EndIf}

    ${If} $R0 == ""
        nsExec::ExecToStack '"$SYSDIR\tasklist.exe" /FI "IMAGENAME eq ${LEGACY_EXE}" /NH'
        Pop $0
        Pop $1
        ${If} $0 == 0
            ${${STRSTR_CMD}} $2 $1 "${LEGACY_EXE}"
            ${If} $2 != ""
                StrCpy $R0 "${LEGACY_EXE}"
            ${EndIf}
        ${EndIf}
    ${EndIf}

    ${If} $R0 == ""
        Return
    ${EndIf}

    MessageBox MB_YESNOCANCEL|MB_ICONEXCLAMATION "${PRODUCT_NAME} is currently running ($R0).$\r$\n$\r$\nPlease close ${PRODUCT_NAME} before continuing so all files can be updated cleanly.$\r$\n$\r$\n• Click 'Yes' to automatically close ${PRODUCT_NAME} and continue.$\r$\n• Click 'No' if you have closed it manually to re-check.$\r$\n• Click 'Cancel' to exit." /SD IDYES IDYES auto_close_app IDNO recheck_running
    Abort

    auto_close_app:
    nsExec::Exec '"$SYSDIR\taskkill.exe" /IM "${PRODUCT_EXE}"'
    Pop $0
    nsExec::Exec '"$SYSDIR\taskkill.exe" /IM "${LEGACY_EXE}"'
    Pop $0
    Sleep 1200

    ; Force-close if tray/background process did not exit on WM_CLOSE
    nsExec::ExecToStack '"$SYSDIR\tasklist.exe" /FI "IMAGENAME eq ${PRODUCT_EXE}" /NH'
    Pop $0
    Pop $1
    ${${STRSTR_CMD}} $2 $1 "${PRODUCT_EXE}"
    ${If} $2 != ""
        nsExec::Exec '"$SYSDIR\taskkill.exe" /F /T /IM "${PRODUCT_EXE}"'
        Pop $0
        Sleep 600
    ${EndIf}

    nsExec::ExecToStack '"$SYSDIR\tasklist.exe" /FI "IMAGENAME eq ${LEGACY_EXE}" /NH'
    Pop $0
    Pop $1
    ${${STRSTR_CMD}} $2 $1 "${LEGACY_EXE}"
    ${If} $2 != ""
        nsExec::Exec '"$SYSDIR\taskkill.exe" /F /T /IM "${LEGACY_EXE}"'
        Pop $0
        Sleep 600
    ${EndIf}

    ; Clean stale instance lock files so next launch starts smoothly
    Delete "$APPDATA\StreamerCalyx\app.lock"
    Delete "$APPDATA\ThaWizanator_Overlay\app.lock"
    Goto recheck_running
FunctionEnd
!macroend

!insertmacro DEFINE_RUNNING_APP_CHECK "" "StrStr"
!insertmacro DEFINE_RUNNING_APP_CHECK "un." "UnStrStr"

Function .onInit
    Call CheckAndCloseRunningApp
FunctionEnd

Function PreInstFilesCheck
    Call CheckAndCloseRunningApp
FunctionEnd

Function un.onInit
    Call un.CheckAndCloseRunningApp
FunctionEnd

Section "MainSection" SEC01
    SetShellVarContext current
    SetOutPath "$INSTDIR"
    SetOverwrite on

    ; Migrate any legacy runtime JSONs written into _internal before removing them from install dir
    CreateDirectory "$APPDATA\StreamerCalyx"
    ${If} ${FileExists} "$INSTDIR\_internal\config.json"
        ${IfNot} ${FileExists} "$APPDATA\StreamerCalyx\config.json"
            CopyFiles /SILENT "$INSTDIR\_internal\config.json" "$APPDATA\StreamerCalyx\config.json"
        ${EndIf}
        Delete "$INSTDIR\_internal\config.json"
    ${EndIf}
    ${If} ${FileExists} "$INSTDIR\_internal\director_permissions.json"
        ${IfNot} ${FileExists} "$APPDATA\StreamerCalyx\director_permissions.json"
            CopyFiles /SILENT "$INSTDIR\_internal\director_permissions.json" "$APPDATA\StreamerCalyx\director_permissions.json"
        ${EndIf}
        Delete "$INSTDIR\_internal\director_permissions.json"
    ${EndIf}
    ${If} ${FileExists} "$INSTDIR\_internal\soundboard_config.json"
        ${IfNot} ${FileExists} "$APPDATA\StreamerCalyx\soundboard_config.json"
            CopyFiles /SILENT "$INSTDIR\_internal\soundboard_config.json" "$APPDATA\StreamerCalyx\soundboard_config.json"
        ${EndIf}
        Delete "$INSTDIR\_internal\soundboard_config.json"
    ${EndIf}

    ; Copy all unpacked application files from dist\StreamerCalyx_app
    File /r "..\dist\StreamerCalyx_app\*.*"
    File "..\icon.ico"
    File "..\icon.png"

    ; Create Shortcuts
    CreateDirectory "$SMPROGRAMS\${PRODUCT_NAME}"
    CreateShortcut "$SMPROGRAMS\${PRODUCT_NAME}\${PRODUCT_NAME}.lnk" "$INSTDIR\${PRODUCT_EXE}" "" "$INSTDIR\icon.ico" 0
    CreateShortcut "$SMPROGRAMS\${PRODUCT_NAME}\Uninstall ${PRODUCT_NAME}.lnk" "$INSTDIR\uninstall.exe" "" "$INSTDIR\uninstall.exe" 0
    CreateShortcut "$DESKTOP\${PRODUCT_NAME}.lnk" "$INSTDIR\${PRODUCT_EXE}" "" "$INSTDIR\icon.ico" 0

    ; Write Uninstaller
    WriteUninstaller "$INSTDIR\uninstall.exe"

    ; Registry Keys for Windows App Paths
    WriteRegStr HKCU "${PRODUCT_DIR_REGKEY}" "" "$INSTDIR\${PRODUCT_EXE}"

    ; Registry Keys for Add/Remove Programs
    WriteRegStr ${PRODUCT_UNINST_ROOT_KEY} "${PRODUCT_UNINST_KEY}" "DisplayName" "${PRODUCT_NAME}"
    WriteRegStr ${PRODUCT_UNINST_ROOT_KEY} "${PRODUCT_UNINST_KEY}" "UninstallString" "$INSTDIR\uninstall.exe"
    WriteRegStr ${PRODUCT_UNINST_ROOT_KEY} "${PRODUCT_UNINST_KEY}" "DisplayIcon" "$INSTDIR\${PRODUCT_EXE},0"
    WriteRegStr ${PRODUCT_UNINST_ROOT_KEY} "${PRODUCT_UNINST_KEY}" "DisplayVersion" "${PRODUCT_VERSION}"
    WriteRegStr ${PRODUCT_UNINST_ROOT_KEY} "${PRODUCT_UNINST_KEY}" "URLInfoAbout" "${PRODUCT_WEB_SITE}"
    WriteRegStr ${PRODUCT_UNINST_ROOT_KEY} "${PRODUCT_UNINST_KEY}" "Publisher" "${PRODUCT_PUBLISHER}"
    WriteRegStr ${PRODUCT_UNINST_ROOT_KEY} "${PRODUCT_UNINST_KEY}" "InstallLocation" "$INSTDIR"

    ; Compute estimated installed size in KB
    ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
    IntFmt $0 "0x%08X" $0
    WriteRegDWORD ${PRODUCT_UNINST_ROOT_KEY} "${PRODUCT_UNINST_KEY}" "EstimatedSize" "$0"
SectionEnd

Section Uninstall
    SetShellVarContext current
    Delete "$DESKTOP\${PRODUCT_NAME}.lnk"
    Delete "$SMPROGRAMS\${PRODUCT_NAME}\${PRODUCT_NAME}.lnk"
    Delete "$SMPROGRAMS\${PRODUCT_NAME}\Uninstall ${PRODUCT_NAME}.lnk"
    RMDir "$SMPROGRAMS\${PRODUCT_NAME}"

    RMDir /r "$INSTDIR"

    DeleteRegKey ${PRODUCT_UNINST_ROOT_KEY} "${PRODUCT_UNINST_KEY}"
    DeleteRegKey HKCU "${PRODUCT_DIR_REGKEY}"
    DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "StreamerCalyx"

    MessageBox MB_YESNO|MB_ICONQUESTION "Would you also like to remove all Streamer Calyx settings, logs, plugins, and cached data from your user profile ($\"$APPDATA\StreamerCalyx$\")?$\r$\n$\r$\nChoose 'No' if you plan to reinstall and keep your configuration." IDNO skip_appdata_cleanup
    RMDir /r "$APPDATA\StreamerCalyx"
    RMDir /r "$APPDATA\ThaWizanator_Overlay"
    skip_appdata_cleanup:

    SetAutoClose true
SectionEnd
