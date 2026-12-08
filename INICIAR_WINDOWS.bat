@echo off
cd /d "%~dp0"
where node >nul 2>nul
if errorlevel 1 (
 echo Instale Node.js LTS y vuelva a ejecutar este archivo.
 pause
 exit /b 1
)
if not exist .venv\Scripts\python.exe py -3 -m venv .venv
if errorlevel 1 goto fallo
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto fallo
call npm install
if errorlevel 1 goto fallo
call npm run compilar
if errorlevel 1 goto fallo
start "CertiCadena" cmd /c "timeout /t 6 >nul & start http://127.0.0.1:5000"
.venv\Scripts\python.exe iniciar.py
pause
exit /b
:fallo
echo Revise el error anterior y los requisitos del archivo LEEME.md.
pause
exit /b 1
