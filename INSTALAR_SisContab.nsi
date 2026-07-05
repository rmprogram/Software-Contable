; =====================================================
;  SisContab - Instalador profesional Windows (NSIS)
;  Ejecutar con: makensis INSTALAR_SisContab.nsi
; =====================================================

Unicode True

!define APP_NAME      "SisContab"
!define APP_VERSION   "1.0.0"
!define APP_PUBLISHER "SisContab - Sistema Contable"
!define APP_URL       "https://siscontab.app"
!define EXE_NAME      "SisContab.exe"
!define INSTALL_DIR   "$PROGRAMFILES64\SisContab"
!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\SisContab"

; Nombre y archivo de salida
Name           "${APP_NAME} ${APP_VERSION}"
OutFile        "SisContab_Instalador.exe"
InstallDir     "${INSTALL_DIR}"
InstallDirRegKey HKLM "${UNINSTALL_KEY}" "InstallLocation"
RequestExecutionLevel admin
BrandingText   "${APP_PUBLISHER}"

; Paginas del instalador
!include "MUI2.nsh"
!define MUI_ICON   "assets\siscontab.ico"
!define MUI_UNICON "assets\siscontab.ico"
!define MUI_ABORTWARNING

!define MUI_WELCOMEPAGE_TITLE    "Bienvenido al instalador de SisContab"
!define MUI_WELCOMEPAGE_TEXT     "Este asistente instalara SisContab ${APP_VERSION} en su equipo.$\r$\n$\r$\nSisContab es un sistema contable completo con modulos de ventas, compras, inventario, contabilidad y reportes.$\r$\n$\r$\nHaga clic en Siguiente para continuar."
!define MUI_FINISHPAGE_RUN       "$INSTDIR\${EXE_NAME}"
!define MUI_FINISHPAGE_RUN_TEXT  "Iniciar SisContab ahora"

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Spanish"

; -----------------------------------------------------------------------
; Verifica que SisContab no siga abierto (ni como proceso colgado) antes
; de copiar archivos. Si el programa está corriendo, Windows bloquea sus
; DLL internas (p.ej. VCRUNTIME140.dll dentro de _internal) y la copia
; falla con "Error abriendo archivo para escritura". El truco: intentar
; renombrar el propio .exe -- Windows lo permite solo si NADA lo tiene
; abierto, así que si falla, sabemos que sigue en ejecución.
; -----------------------------------------------------------------------
!macro VERIFICAR_NO_EN_USO
  verificar_de_nuevo:
  IfFileExists "$INSTDIR\${EXE_NAME}" 0 no_esta_instalado
    ClearErrors
    Rename "$INSTDIR\${EXE_NAME}" "$INSTDIR\${EXE_NAME}.chklock"
    IfErrors 0 desbloqueado
      MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION \
        "SisContab parece estar abierto (o quedó un proceso colgado).$\r$\n$\r$\n\
Cierre el programa por completo y, si no está seguro, revise el\
 Administrador de Tareas de Windows por cualquier proceso$\r$\n\
'SisContab.exe' y finalícelo.$\r$\n$\r$\nLuego presione Reintentar." \
        IDRETRY verificar_de_nuevo
      Abort
    desbloqueado:
      Rename "$INSTDIR\${EXE_NAME}.chklock" "$INSTDIR\${EXE_NAME}"
  no_esta_instalado:
!macroend

Function .onInit
  !insertmacro VERIFICAR_NO_EN_USO
FunctionEnd

; Seccion principal de instalacion
Section "SisContab (requerido)" SEC_MAIN
  SectionIn RO

  ; Se repite aquí (además de .onInit) por si el usuario cambió la carpeta
  ; de instalación en la pantalla anterior, o abrió el programa mientras
  ; el instalador estaba esperando en pantalla.
  !insertmacro VERIFICAR_NO_EN_USO

  SetOutPath "$INSTDIR"

  ; Copiar todos los archivos del ejecutable
  File /r "dist\SisContab\*.*"

  ; Crear carpeta de datos
  CreateDirectory "$INSTDIR\db"
  CreateDirectory "$INSTDIR\respaldos"

  ; Acceso directo en el Escritorio
  CreateShortcut \
    "$DESKTOP\SisContab.lnk" \
    "$INSTDIR\${EXE_NAME}" \
    "" \
    "$INSTDIR\${EXE_NAME}" \
    0 SW_SHOWNORMAL "" \
    "Sistema Contable SisContab"

  ; Acceso directo en Menu Inicio
  CreateDirectory "$SMPROGRAMS\SisContab"
  CreateShortcut \
    "$SMPROGRAMS\SisContab\SisContab.lnk" \
    "$INSTDIR\${EXE_NAME}" \
    "" \
    "$INSTDIR\${EXE_NAME}" \
    0 SW_SHOWNORMAL "" \
    "Sistema Contable SisContab"
  CreateShortcut \
    "$SMPROGRAMS\SisContab\Desinstalar SisContab.lnk" \
    "$INSTDIR\Uninstall.exe"

  ; Registro de Windows - Agregar o quitar programas
  WriteRegStr   HKLM "${UNINSTALL_KEY}" "DisplayName"      "${APP_NAME}"
  WriteRegStr   HKLM "${UNINSTALL_KEY}" "DisplayVersion"   "${APP_VERSION}"
  WriteRegStr   HKLM "${UNINSTALL_KEY}" "Publisher"        "${APP_PUBLISHER}"
  WriteRegStr   HKLM "${UNINSTALL_KEY}" "InstallLocation"  "$INSTDIR"
  WriteRegStr   HKLM "${UNINSTALL_KEY}" "UninstallString"  "$INSTDIR\Uninstall.exe"
  WriteRegStr   HKLM "${UNINSTALL_KEY}" "DisplayIcon"      "$INSTDIR\${EXE_NAME}"
  WriteRegStr   HKLM "${UNINSTALL_KEY}" "URLInfoAbout"     "${APP_URL}"
  WriteRegDWORD HKLM "${UNINSTALL_KEY}" "NoModify"         1
  WriteRegDWORD HKLM "${UNINSTALL_KEY}" "NoRepair"         1
  WriteRegDWORD HKLM "${UNINSTALL_KEY}" "EstimatedSize"    65000

  ; Crear desinstalador
  WriteUninstaller "$INSTDIR\Uninstall.exe"

SectionEnd

; Seccion de desinstalacion
Section "Uninstall"

  !insertmacro VERIFICAR_NO_EN_USO

  MessageBox MB_YESNO|MB_ICONQUESTION \
    "Desea conservar la base de datos y respaldos?$\r$\n(Seleccione SI para no perder sus datos contables)" \
    IDYES keep_data

  RMDir /r "$INSTDIR\db"
  RMDir /r "$INSTDIR\respaldos"

  keep_data:
  RMDir /r "$INSTDIR\_internal"
  Delete   "$INSTDIR\${EXE_NAME}"
  Delete   "$INSTDIR\Uninstall.exe"
  RMDir    "$INSTDIR"

  Delete "$DESKTOP\SisContab.lnk"
  Delete "$SMPROGRAMS\SisContab\SisContab.lnk"
  Delete "$SMPROGRAMS\SisContab\Desinstalar SisContab.lnk"
  RMDir  "$SMPROGRAMS\SisContab"

  DeleteRegKey HKLM "${UNINSTALL_KEY}"

SectionEnd
