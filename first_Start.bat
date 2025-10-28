@echo off
REM -----------------------------------------------------------------------------
REM Script de Primera Instalación para el Proyecto Totem CITT
REM -----------------------------------------------------------------------------
REM Este script realiza las siguientes acciones:
REM 1. Verifica si Python está instalado.
REM 2. Crea un entorno virtual llamado 'venv' si no existe.
REM 3. Activa el entorno virtual.
REM 4. Instala todas las dependencias desde requirements.txt.
REM 5. Inicializa la base de datos con el comando de Flask.
REM -----------------------------------------------------------------------------

SET TITLE=Instalador Totem CITT
TITLE %TITLE%

ECHO ==========================================================
ECHO    Configuracion Inicial del Proyecto Totem CITT
ECHO ==========================================================
ECHO.

REM --- PASO 1: Verificar si Python está instalado ---
ECHO Verificando la instalacion de Python...
python --version >NUL 2>NUL
IF %ERRORLEVEL% NEQ 0 (
ECHO ERROR: Python no esta instalado o no esta en el PATH.
ECHO Por favor, instala Python 3 y asegurate de marcar "Add Python to PATH" durante la instalacion.
PAUSE
EXIT /B 1
)
ECHO Python encontrado.
ECHO.

REM --- PASO 2: Crear el entorno virtual si no existe ---
IF EXIST venv (
ECHO El entorno virtual 'venv' ya existe. Omitiendo creacion.
) ELSE (
ECHO Creando entorno virtual 'venv'...
python -m venv venv
IF %ERRORLEVEL% NEQ 0 (
ECHO ERROR: No se pudo crear el entorno virtual.
PAUSE
EXIT /B 1
)
ECHO Entorno virtual creado exitosamente.
)
ECHO.

REM --- PASO 3: Activar el entorno virtual ---
ECHO Activando entorno virtual...
CALL .\venv\Scripts\activate
IF %ERRORLEVEL% NEQ 0 (
ECHO ERROR: No se pudo activar el entorno virtual.
PAUSE
EXIT /B 1
)
ECHO.

REM --- PASO 4: Instalar dependencias desde requirements.txt ---
ECHO Instalando dependencias desde requirements.txt...
pip install -r requirements.txt
IF %ERRORLEVEL% NEQ 0 (
ECHO ERROR: Hubo un problema al instalar las dependencias.
ECHO Asegurate de que el archivo 'requirements.txt' este en la misma carpeta.
PAUSE
EXIT /B 1
)
ECHO Dependencias instaladas correctamente.
ECHO.

REM --- PASO 5: Inicializar la base de datos ---
ECHO Inicializando la base de datos...
flask db_init
IF %ERRORLEVEL% NEQ 0 (
ECHO ERROR: No se pudo inicializar la base de datos.
PAUSE
EXIT /B 1
)
ECHO Base de datos inicializada con exito.
ECHO.

ECHO ==========================================================
ECHO      INSTALACION COMPLETADA
ECHO ==========================================================
ECHO.
ECHO Todo esta listo. Ahora puedes ejecutar 'start_totem.cmd'
ECHO para iniciar la aplicacion.
ECHO.
PAUSE