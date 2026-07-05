@echo off
echo.
echo ================================================
echo   SisContab - Constructor de instalador
echo   Sistema Contable v1.0
echo ================================================
echo.

REM Verificar Python
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python no encontrado.
    echo Instale Python 3.10-3.13 desde: https://python.org
    echo IMPORTANTE: marque "Add Python to PATH" al instalar.
    echo.
    pause
    exit /b 1
)

echo [OK] Python encontrado:
python --version
echo.

REM Instalar dependencias
echo [1/4] Instalando dependencias...
pip install customtkinter pillow pyinstaller --quiet --upgrade
if errorlevel 1 (
    echo [ERROR] Fallo instalando dependencias.
    pause
    exit /b 1
)
echo [OK] Dependencias instaladas.
echo.

REM Limpiar builds anteriores
echo [2/4] Limpiando archivos anteriores...
if exist "dist\SisContab" rmdir /s /q "dist\SisContab"
if exist "build"           rmdir /s /q "build"
echo [OK] Limpieza completa.
echo.

REM Construir .exe con PyInstaller
echo [3/4] Construyendo ejecutable (puede tardar 3-6 minutos)...
echo.
python -m PyInstaller siscontab.spec --clean --noconfirm
echo.

if not exist "dist\SisContab\SisContab.exe" (
    echo [ERROR] No se pudo generar el ejecutable.
    echo Revise los mensajes de error arriba.
    pause
    exit /b 1
)
echo [OK] Ejecutable generado en dist\SisContab\
echo.

REM Crear instalador con NSIS (si esta instalado)
echo [4/4] Verificando NSIS para crear instalador...

REM Copiar las variables de Windows a variables propias ANTES de cualquier
REM bloque if. Usar %ProgramFiles(x86)% dentro de un bloque if(...) hace que
REM cmd.exe interprete mal los parentesis y cierra la ventana sin avisar.
set "PF86=%ProgramFiles(x86)%"
set "PF64=%ProgramFiles%"
set "LAD=%LocalAppData%"

set "MAKENSIS="

where makensis >nul 2>&1
if not errorlevel 1 set "MAKENSIS=makensis"

if not defined MAKENSIS if exist "%PF86%\NSIS\makensis.exe" set "MAKENSIS=%PF86%\NSIS\makensis.exe"
if not defined MAKENSIS if exist "%PF64%\NSIS\makensis.exe" set "MAKENSIS=%PF64%\NSIS\makensis.exe"
if not defined MAKENSIS if exist "%LAD%\Programs\NSIS\makensis.exe" set "MAKENSIS=%LAD%\Programs\NSIS\makensis.exe"

if defined MAKENSIS goto :nsis_listo

echo.
echo ================================================
echo  NSIS no encontrado automaticamente.
echo  El ejecutable portable esta listo en:
echo  dist\SisContab\SisContab.exe
echo.
echo  Si ya tiene NSIS instalado, escriba abajo la ruta
echo  completa a makensis.exe y presione Enter.
echo  Ejemplo de ruta tipica:
echo  C:\Program Files x86\NSIS\makensis.exe
echo  Si no la tiene a mano, solo presione Enter.
echo.
set /p "MAKENSIS_MANUAL=Ruta a makensis.exe: "
if defined MAKENSIS_MANUAL if exist "%MAKENSIS_MANUAL%" set "MAKENSIS=%MAKENSIS_MANUAL%"

if defined MAKENSIS goto :nsis_listo

echo.
echo  No se encontro makensis.exe.
echo  1. Instale NSIS desde: https://nsis.sf.net
echo  2. Vuelva a ejecutar este script
echo ================================================
echo.
pause
exit /b 0

:nsis_listo
echo [OK] NSIS encontrado en: %MAKENSIS%
echo      Generando instalador...
"%MAKENSIS%" INSTALAR_SisContab.nsi
if errorlevel 1 (
    echo [ERROR] Fallo al crear el instalador NSIS.
    pause
    exit /b 1
)

echo.
echo ================================================
echo   INSTALADOR CREADO EXITOSAMENTE
echo.
echo   Archivo: SisContab_Instalador.exe
echo.
echo   Al ejecutarlo en cualquier PC:
echo   - Instala en Archivos de programa
echo   - Crea acceso directo en Escritorio
echo   - Aparece en Menu Inicio
echo   - Aparece en Agregar/quitar programas
echo   - Tiene su propio icono
echo ================================================
echo.
pause
