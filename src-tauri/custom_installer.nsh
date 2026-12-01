!include "nsDialogs.nsh"
!include "LogicLib.nsh"

; --- PostgreSQL / pgAdmin Dialog Variables ---
Var PgDialog
Var H_PgRadioYes
Var H_PgRadioNo
Var H_PgBtnDownload
Var V_PgInstalled

; --- Environment Config Dialog Variables ---
Var EnvDialog
Var H_DbHost
Var H_DbPort
Var H_DbName
Var H_DbUser
Var H_DbPass
Var H_BackendPort
Var H_WsPort
Var H_FlushThreshold

Var V_DbHost
Var V_DbPort
Var V_DbName
Var V_DbUser
Var V_DbPass
Var V_BackendPort
Var V_WsPort
Var V_FlushThreshold

; --- Register Custom Pages (Order in which they appear) ---
Page custom ShowPgCheckPage LeavePgCheckPage
Page custom ShowEnvConfigPage LeaveEnvConfigPage

; -------------------------------------------------------------
; 1. PostgreSQL & pgAdmin Check Page
; -------------------------------------------------------------
Function ShowPgCheckPage
  ${If} ${Silent}
    Abort
  ${EndIf}

  ; Defer stopping running instances until pre-install/uninstall hooks (avoid taskkill inside .onInit)

  !insertmacro MUI_HEADER_TEXT "Database Prerequisites" "PostgreSQL & pgAdmin Installation Check"

  nsDialogs::Create 1018
  Pop $PgDialog

  ${If} $PgDialog == error
    Abort
  ${EndIf}

  ; Description label
  ${NSD_CreateLabel} 10u 10u 280u 22u "Gauge Management System requires PostgreSQL (database) and pgAdmin (admin tool) to function properly.$\r$\n$\r$\nDo you already have PostgreSQL and pgAdmin installed on this machine?"
  Pop $0

  ; Radio: Yes
  ${NSD_CreateRadioButton} 15u 38u 260u 12u "Yes, I have PostgreSQL and pgAdmin installed."
  Pop $H_PgRadioYes

  ; Radio: No
  ${NSD_CreateRadioButton} 15u 56u 260u 12u "No, I do NOT have PostgreSQL / pgAdmin installed."
  Pop $H_PgRadioNo

  ; Set default state (remember selection or default to Yes)
  ${If} $V_PgInstalled == "0"
    SendMessage $H_PgRadioNo ${BM_SETCHECK} ${BST_CHECKED} 0
  ${Else}
    SendMessage $H_PgRadioYes ${BM_SETCHECK} ${BST_CHECKED} 0
    StrCpy $V_PgInstalled "1"
  ${EndIf}

  ; Info label for download button
  ${NSD_CreateLabel} 15u 78u 260u 16u "If you need to install them now, click below to open the download page:"
  Pop $0

  ; Download Button
  ${NSD_CreateButton} 15u 96u 180u 14u "Open pgAdmin / PostgreSQL Download"
  Pop $H_PgBtnDownload
  ${NSD_OnClick} $H_PgBtnDownload OnClickDownloadPgAdmin

  nsDialogs::Show
FunctionEnd

Function OnClickDownloadPgAdmin
  ; Opens official download pages in user's default browser
  ExecShell "open" "https://www.postgresql.org/download/windows/"
  ExecShell "open" "https://www.pgadmin.org/download/"
FunctionEnd

Function LeavePgCheckPage
  ${NSD_GetState} $H_PgRadioNo $0
  ${If} $0 == ${BST_CHECKED}
    StrCpy $V_PgInstalled "0"
    ; Prompt the user before continuing if they don't have it
    MessageBox MB_YESNO|MB_ICONQUESTION "You indicated that PostgreSQL / pgAdmin is NOT installed.$\r$\n$\r$\nWould you like to open the official download page in your browser now?" IDNO skip_download
      ExecShell "open" "https://www.postgresql.org/download/windows/"
      ExecShell "open" "https://www.pgadmin.org/download/"
    skip_download:
  ${Else}
    StrCpy $V_PgInstalled "1"
  ${EndIf}
FunctionEnd

; -------------------------------------------------------------
; 2. Existing Environment Configuration Page
; -------------------------------------------------------------
Function ShowEnvConfigPage
  ; Ensure defaults are populated even in silent mode or before page is shown
  ${If} $V_DbHost == ""
    StrCpy $V_DbHost "localhost"
  ${EndIf}
  ${If} $V_DbPort == ""
    StrCpy $V_DbPort "5432"
  ${EndIf}
  ${If} $V_DbName == ""
    StrCpy $V_DbName "gauge_calibration"
  ${EndIf}
  ${If} $V_DbUser == ""
    StrCpy $V_DbUser "postgres"
  ${EndIf}
  ${If} $V_DbPass == ""
    StrCpy $V_DbPass "root123"
  ${EndIf}
  ${If} $V_BackendPort == ""
    StrCpy $V_BackendPort "5655"
  ${EndIf}
  ${If} $V_WsPort == ""
    StrCpy $V_WsPort "5676"
  ${EndIf}
  ${If} $V_FlushThreshold == ""
    StrCpy $V_FlushThreshold "500"
  ${EndIf}

  ${If} ${Silent}
    Abort
  ${EndIf}

  !insertmacro MUI_HEADER_TEXT "Environment Configuration" "Specify backend database and server settings for STH-WEB."

  nsDialogs::Create 1018
  Pop $EnvDialog

  ${If} $EnvDialog == error
    Abort
  ${EndIf}

  ; Database Host
  ${NSD_CreateLabel} 10u 6u 80u 12u "Database Host:"
  Pop $0
  ${NSD_CreateText} 95u 4u 180u 12u "localhost"
  Pop $H_DbHost

  ; Database Port
  ${NSD_CreateLabel} 10u 22u 80u 12u "Database Port:"
  Pop $0
  ${NSD_CreateText} 95u 20u 180u 12u "5432"
  Pop $H_DbPort

  ; Database Name
  ${NSD_CreateLabel} 10u 38u 80u 12u "Database Name:"
  Pop $0
  ${NSD_CreateText} 95u 36u 180u 12u "gauge_calibration"
  Pop $H_DbName

  ; Database User
  ${NSD_CreateLabel} 10u 54u 80u 12u "Database User:"
  Pop $0
  ${NSD_CreateText} 95u 52u 180u 12u "postgres"
  Pop $H_DbUser

  ; Database Password
  ${NSD_CreateLabel} 10u 70u 80u 12u "Database Password:"
  Pop $0
  ${NSD_CreatePassword} 95u 68u 180u 12u "root123"
  Pop $H_DbPass

  ; Backend Port
  ${NSD_CreateLabel} 10u 86u 80u 12u "Backend Port:"
  Pop $0
  ${NSD_CreateText} 95u 84u 180u 12u "5655"
  Pop $H_BackendPort

  ; WebSocket Port
  ${NSD_CreateLabel} 10u 102u 80u 12u "WebSocket Port:"
  Pop $0
  ${NSD_CreateText} 95u 100u 180u 12u "5676"
  Pop $H_WsPort

  ; Flush Threshold
  ${NSD_CreateLabel} 10u 118u 80u 12u "DB Flush Threshold:"
  Pop $0
  ${NSD_CreateText} 95u 116u 180u 12u "500"
  Pop $H_FlushThreshold

  nsDialogs::Show
FunctionEnd

Function LeaveEnvConfigPage
  ${NSD_GetText} $H_DbHost $V_DbHost
  ${NSD_GetText} $H_DbPort $V_DbPort
  ${NSD_GetText} $H_DbName $V_DbName
  ${NSD_GetText} $H_DbUser $V_DbUser
  ${NSD_GetText} $H_DbPass $V_DbPass
  ${NSD_GetText} $H_BackendPort $V_BackendPort
  ${NSD_GetText} $H_WsPort $V_WsPort
  ${NSD_GetText} $H_FlushThreshold $V_FlushThreshold
FunctionEnd

; -------------------------------------------------------------
; 3. Override SetContext (Runs in .onInit and un.onInit)
; -------------------------------------------------------------
!macroundef SetContext

!macro SetContext
  !if "${INSTALLMODE}" == "currentUser"
    SetShellVarContext current
  !else if "${INSTALLMODE}" == "perMachine"
    SetShellVarContext all
  !endif

  ${If} ${RunningX64}
    !if "${ARCH}" == "x64"
      SetRegView 64
    !else if "${ARCH}" == "arm64"
      SetRegView 64
    !else
      SetRegView 32
    !endif
  ${EndIf}

  ; Initialize default environment variables in .onInit
  StrCpy $V_DbHost "localhost"
  StrCpy $V_DbPort "5432"
  StrCpy $V_DbName "gauge_calibration"
  StrCpy $V_DbUser "postgres"
  StrCpy $V_DbPass "root123"
  StrCpy $V_BackendPort "5655"
  StrCpy $V_WsPort "5676"
  StrCpy $V_FlushThreshold "500"

  ; Running processes are stopped later in CheckIfAppIsRunning / NSIS_HOOK_PREINSTALL (not inside .onInit SetContext)

  ; Ensure UninstallString is valid if uninstall.exe exists, or remove orphaned registry key if missing
  ${If} ${FileExists} "$LOCALAPPDATA\Guage management software\uninstall.exe"
    WriteRegStr HKCU "Software\sthweb\Guage management software" "" "$LOCALAPPDATA\Guage management software"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Guage management software" "UninstallString" "$\"$LOCALAPPDATA\Guage management software\uninstall.exe$\""
  ${Else}
    DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\Guage management software"
    DeleteRegKey HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Guage management software"
    DeleteRegKey HKCU "Software\sthweb\Guage management software"
    Delete "$LOCALAPPDATA\Guage management software\app.exe"
    Delete "$LOCALAPPDATA\Guage management software\sth-backend.exe"
  ${EndIf}
!macroend

; -------------------------------------------------------------
; 4. Override CheckIfAppIsRunning (Replaces RestartManager)
; -------------------------------------------------------------
!macroundef CheckIfAppIsRunning

!macro CheckIfAppIsRunning executablePath productName
  DetailPrint "Ensuring application processes are terminated..."
  nsExec::Exec 'taskkill /F /T /IM "app.exe"'
  nsExec::Exec 'taskkill /F /T /IM "Guage management software.exe"'
  nsExec::Exec 'taskkill /F /T /IM "sth-backend.exe"'
  nsExec::Exec 'taskkill /F /T /IM "sth-backend-x86_64-pc-windows-msvc.exe"'
  nsExec::Exec 'taskkill /F /T /IM "minio.exe"'
  Sleep 300
!macroend

; -------------------------------------------------------------
; 5. Pre-Install Hook
; -------------------------------------------------------------
!macro NSIS_HOOK_PREINSTALL
  DetailPrint "Preparing system for installation: terminating any active GMS instances..."
  nsExec::Exec 'taskkill /F /T /IM "app.exe"'
  nsExec::Exec 'taskkill /F /T /IM "Guage management software.exe"'
  nsExec::Exec 'taskkill /F /T /IM "sth-backend.exe"'
  nsExec::Exec 'taskkill /F /T /IM "sth-backend-x86_64-pc-windows-msvc.exe"'
  nsExec::Exec 'taskkill /F /T /IM "minio.exe"'
  Sleep 300
!macroend

; -------------------------------------------------------------
; 6. Pre-Uninstall Hook (Ensures proper folder target & deletes files)
; -------------------------------------------------------------
!macro NSIS_HOOK_PREUNINSTALL
  DetailPrint "Terminating any active GMS instances before uninstallation..."
  nsExec::Exec 'taskkill /F /T /IM "app.exe"'
  nsExec::Exec 'taskkill /F /T /IM "Guage management software.exe"'
  nsExec::Exec 'taskkill /F /T /IM "sth-backend.exe"'
  nsExec::Exec 'taskkill /F /T /IM "sth-backend-x86_64-pc-windows-msvc.exe"'
  nsExec::Exec 'taskkill /F /T /IM "minio.exe"'
  Sleep 300

  ; Always guarantee $INSTDIR points to the real install directory
  StrCpy $INSTDIR "$LOCALAPPDATA\Guage management software"
  DetailPrint "Target uninstall location: $INSTDIR"

  ; Directly clean up application binaries and license files so reinstall starts on License Page
  Delete "$INSTDIR\app.exe"
  Delete "$INSTDIR\sth-backend.exe"
  Delete "$INSTDIR\.env"
  Delete "$INSTDIR\license.json"
  Delete "$INSTDIR\License\license.json"
  RMDir /r "$INSTDIR\_up_"
  RMDir /r "$INSTDIR\License"
!macroend

; -------------------------------------------------------------
; 7. Post-install Hook (.env generator)
; -------------------------------------------------------------
!macro NSIS_HOOK_POSTINSTALL
  ; Clean any stale license files on fresh install so the software starts on the License Activation page
  Delete "$INSTDIR\license.json"
  Delete "$INSTDIR\License\license.json"

  DetailPrint "Writing custom .env configuration file..."
  FileOpen $0 "$INSTDIR\.env" w
  FileWrite $0 "# Generated by STH-WEB Setup Installer$\r$\n"
  FileWrite $0 "DB_HOST=$V_DbHost$\r$\n"
  FileWrite $0 "DB_PORT=$V_DbPort$\r$\n"
  FileWrite $0 "DB_NAME=$V_DbName$\r$\n"
  FileWrite $0 "DB_USER=$V_DbUser$\r$\n"
  FileWrite $0 "DB_PASSWORD=$V_DbPass$\r$\n"
  FileWrite $0 "DATABASE_URL=postgresql+psycopg2://$V_DbUser:$V_DbPass@$V_DbHost:$V_DbPort/$V_DbName$\r$\n"
  FileWrite $0 "DB_FLUSH_THRESHOLD=$V_FlushThreshold$\r$\n"
  FileWrite $0 "HOST=127.0.0.1$\r$\n"
  FileWrite $0 "PORT=$V_BackendPort$\r$\n"
  FileWrite $0 "BACKEND_PORT=$V_BackendPort$\r$\n"
  FileWrite $0 "WS_PORT=$V_WsPort$\r$\n"
  FileWrite $0 "VITE_BACKEND_HOST=$V_DbHost$\r$\n"
  FileWrite $0 "VITE_BACKEND_PORT=$V_BackendPort$\r$\n"
  FileWrite $0 "VITE_API_BASE_URL=http://$V_DbHost:$V_BackendPort$\r$\n"
  FileWrite $0 "VITE_WS_URL=ws://$V_DbHost:$V_WsPort$\r$\n"
  FileWrite $0 "MINIO_ENDPOINT=127.0.0.1:9000$\r$\n"
  FileWrite $0 "MINIO_ACCESS_KEY=minioadmin$\r$\n"
  FileWrite $0 "MINIO_SECRET_KEY=minioadmin$\r$\n"
  FileWrite $0 "MINIO_BUCKET=reports$\r$\n"
  FileWrite $0 "MINIO_SECURE=false$\r$\n"
  FileWrite $0 "REPORT_STORAGE=minio$\r$\n"
  FileWrite $0 "STORAGE_MODE=minio$\r$\n"
  FileClose $0
  DetailPrint "Custom .env configuration written successfully to $INSTDIR\.env!"
!macroend

; -------------------------------------------------------------
; 8. Post-uninstall Hook (Complete cleanup)
; -------------------------------------------------------------
!macro NSIS_HOOK_POSTUNINSTALL
  DetailPrint "Performing complete cleanup of installation directory and registry..."
  RMDir /r "$LOCALAPPDATA\Guage management software"
  nsExec::Exec 'reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\Guage management software" /f'
  nsExec::Exec 'reg delete "HKCU\Software\sthweb\Guage management software" /f'
  nsExec::Exec 'reg delete "HKCU\Software\sthweb" /f'
!macroend
