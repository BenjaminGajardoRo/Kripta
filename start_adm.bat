@echo off
REM -----------------------------------------------------------------------------
REM Script para iniciar la aplicación del Tótem CITT en modo quiosco.
REM -----------------------------------------------------------------------------
REM Este script realiza las siguientes acciones:
REM 1. Activa el entorno virtual de Python.
REM 2. Inicia el servidor de Flask en segundo plano.
REM 3. Espera a que el servidor esté listo.
REM 4. Intenta abrir Google Chrome en una nueva ventana de modo quiosco.
REM 5. Si Chrome no se encuentra, intenta abrir Firefox en modo quiosco.
REM -----------------------------------------------------------------------------

SET TITLE=Totem CITT Launcher
TITLE %TITLE%

ECHO =================================================
ECHO Iniciando aplicacion del Totem CITT...
ECHO =================================================

REM --- PASO 1: Activar el entorno virtual ---
ECHO.
ECHO Activando entorno virtual...
CALL .\venv\Scripts\activate
IF %ERRORLEVEL% NEQ 0 (
ECHO ERROR: No se pudo activar el entorno virtual. Asegurate de que la carpeta 'venv' existe.
PAUSE
EXIT /B 1
)

REM --- PASO 2: Iniciar el servidor Flask en segundo plano ---
ECHO.
ECHO Iniciando servidor Flask en segundo plano...
START "Flask Server" /B flask run
IF %ERRORLEVEL% NEQ 0 (
ECHO ERROR: No se pudo iniciar el servidor Flask.
PAUSE
EXIT /B 1
)

REM --- PASO 3: Esperar a que el servidor se inicie ---
ECHO.
ECHO Esperando 5 segundos para que el servidor se inicie...
TIMEOUT /T 5 /NOBREAK > NUL

REM --- PASO 4: Abrir el navegador en modo quiosco ---
ECHO.
ECHO Abriendo el navegador en modo quiosco...

REM Define la URL de la aplicacion
SET APP_URL=http://127.0.0.1:5000/admin

REM Busca la ruta de Google Chrome
SET CHROME_PATH_1="%ProgramFiles%\Google\Chrome\Application\chrome.exe"
SET CHROME_PATH_2="%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
SET CHROME_PATH_3="%LocalAppData%\Google\Chrome\Application\chrome.exe"

REM Busca la ruta de Mozilla Firefox
SET FIREFOX_PATH_1="%ProgramFiles%\Mozilla Firefox\firefox.exe"
SET FIREFOX_PATH_2="%ProgramFiles(x86)%\Mozilla Firefox\firefox.exe"

REM Intenta abrir Chrome primero, si no, intenta con Firefox
IF EXIST %CHROME_PATH_1% (
START "Kiosk Mode" %CHROME_PATH_1% --kiosk --new-window %APP_URL%
) ELSE IF EXIST %CHROME_PATH_2% (
START "Kiosk Mode" %CHROME_PATH_2% --kiosk --new-window %APP_URL%
) ELSE IF EXIST %CHROME_PATH_3% (
START "Kiosk Mode" %CHROME_PATH_3% --kiosk --new-window %APP_URL%
) ELSE IF EXIST %FIREFOX_PATH_1% (
START "Kiosk Mode" %FIREFOX_PATH_1% -kiosk %APP_URL%
) ELSE IF EXIST %FIREFOX_PATH_2% (
START "Kiosk Mode" %FIREFOX_PATH_2% -kiosk %APP_URL%
) ELSE (
ECHO.
ECHO ERROR: No se encontro Google Chrome ni Mozilla Firefox.
ECHO Por favor, instala uno de estos navegadores o ajusta la ruta en este script.
PAUSE
EXIT /B 1
)

ECHO.
ECHO =================================================
ECHO El totem ha sido iniciado correctamente.
ECHO La ventana del servidor Flask esta en segundo plano.
ECHO Cierra esta ventana si es necesario.
ECHO =================================================

EXIT