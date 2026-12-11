@echo off
cd /d "%~dp0"
if exist .venv\Scripts\python.exe (
 .venv\Scripts\python.exe diagnostico.py
) else (
 py -3 diagnostico.py
)
pause
