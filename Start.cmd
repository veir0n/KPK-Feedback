@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto run
echo Python 3.12 and internet are needed for the first setup.
choice /M "Create local .venv and install packages from requirements.txt"
if errorlevel 2 exit /b 1
py -3.12 -m venv .venv || goto fail
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
:run
".venv\Scripts\python.exe" -u start_local.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo Check Python 3.12, requirements.txt and the port. See README.md.
pause
exit /b 1
