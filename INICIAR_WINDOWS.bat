@echo off
setlocal
cd /d "%~dp0"
echo Iniciando CertiCadena...
where node >nul 2>nul
if errorlevel 1 (
 echo Falta Node.js. Instale Node.js 22 LTS y vuelva a abrir este archivo.
 goto fallo
)
set "PYTHON_CMD="
where py >nul 2>nul
if not errorlevel 1 (
 py -3.12 -c "import sys; sys.exit(0 if sys.version_info >= (3,12) else 1)" >nul 2>nul
 if not errorlevel 1 set "PYTHON_CMD=py -3.12"
)
if not defined PYTHON_CMD (
 python -c "import sys; sys.exit(0 if (3,12) <= sys.version_info[:2] < (3,15) else 1)" >nul 2>nul
 if not errorlevel 1 set "PYTHON_CMD=python"
)
if not defined PYTHON_CMD (
 echo Falta Python compatible. Instale Python 3.12 y active Add Python to PATH.
 goto fallo
)
if not exist .venv\Scripts\python.exe (
 %PYTHON_CMD% -m venv .venv
 if errorlevel 1 goto fallo
)
.venv\Scripts\python.exe scripts\verificar_dependencias.py
if errorlevel 1 (
 echo Instalando bibliotecas de Python. La primera vez requiere Internet...
 .venv\Scripts\python.exe -m pip install -r requirements.txt
 if errorlevel 1 goto fallo
)
if not exist node_modules\ganache\dist\node\cli.js (
 echo Instalando la cadena de practica. Espere unos minutos...
 call npm ci --no-audit --no-fund
 if errorlevel 1 goto fallo
)
if not exist contratos\compilado.json (
 call npm run compilar
 if errorlevel 1 goto fallo
)
echo El navegador se abrira cuando el servidor este listo.
echo Mantenga esta ventana abierta mientras usa el programa.
.venv\Scripts\python.exe iniciar.py
if errorlevel 1 goto fallo
exit /b 0
:fallo
echo.
echo No se pudo iniciar. Conserve esta ventana y revise el mensaje anterior.
echo Puede ejecutar DIAGNOSTICO_WINDOWS.bat para ver los requisitos.
pause
exit /b 1
